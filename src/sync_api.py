"""REST API tahap awal BGAP POS untuk klien Android.

Jalankan hanya di jaringan tepercaya di belakang HTTPS/reverse proxy. Token API
wajib diatur melalui BGAP_SYNC_API_TOKEN; jangan expose port Flask langsung ke internet.
"""
import os
from functools import wraps
from flask import Flask, request, jsonify
from src.database import db
from src.phone_store_service import start_stock_opname, add_stock_opname_count, create_warranty_claim


def create_app(database=None, token=None):
    database = database or db
    api_token = token or os.environ.get('BGAP_SYNC_API_TOKEN', '')
    app = Flask(__name__)
    app.config['JSON_AS_ASCII'] = False

    def auth(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            supplied = request.headers.get('Authorization', '')
            if not api_token or supplied != 'Bearer ' + api_token:
                return jsonify({'ok': False, 'error': 'unauthorized'}), 401
            device = request.headers.get('X-BGAP-Device', '').strip()
            if not device:
                return jsonify({'ok': False, 'error': 'X-BGAP-Device wajib diisi'}), 400
            known = database.fetchone("SELECT id FROM sync_device WHERE device_uuid=%s", (device,))
            if known:
                database.execute("UPDATE sync_device SET device_name=%s,platform=%s,last_seen=CURRENT_TIMESTAMP,active='Y' WHERE id=%s",
                    (request.headers.get('X-BGAP-Device-Name','Android'), request.headers.get('X-BGAP-Platform','Android'), known['id']))
            else:
                database.execute("INSERT INTO sync_device (device_uuid,device_name,platform,last_seen,active) VALUES (%s,%s,%s,CURRENT_TIMESTAMP,'Y')",
                    (device, request.headers.get('X-BGAP-Device-Name','Android'), request.headers.get('X-BGAP-Platform','Android')))
            return fn(*args, **kwargs)
        return wrapped

    @app.get('/api/v1/health')
    def health():
        return jsonify({'ok': True, 'service': 'BGAP POS Sync API', 'api_version': 1})

    @app.get('/api/v1/catalog/items')
    @auth
    def catalog_items():
        q = request.args.get('q', '').strip()
        rows = database.fetchall("""SELECT id,kode,nama,brand,model,ram,rom,warna,stok,harga_jual
            FROM barang WHERE (%s='' OR kode LIKE %s OR nama LIKE %s OR brand LIKE %s OR model LIKE %s)
            ORDER BY nama LIMIT 250""", (q, '%'+q+'%', '%'+q+'%', '%'+q+'%', '%'+q+'%'))
        return jsonify({'ok': True, 'items': rows})

    @app.get('/api/v1/units/lookup')
    @auth
    def unit_lookup():
        code = request.args.get('code', '').strip()
        if not code:
            return jsonify({'ok': False, 'error': 'parameter code wajib diisi'}), 400
        row = database.fetchone("""SELECT i.imei,i.imei2,i.serial_number,i.status,i.unit_cost,
            i.garansi_mulai,i.garansi_sampai,i.lokasi,b.kode,b.nama,b.brand,b.model
            FROM imei i JOIN barang b ON b.id=i.barang_id
            WHERE i.imei=%s OR i.imei2=%s OR i.serial_number=%s LIMIT 1""", (code,code,code))
        if not row: return jsonify({'ok':False,'error':'unit tidak ditemukan'}),404
        # Harga modal sengaja tidak dikirim melalui endpoint umum Android.
        row.pop('unit_cost', None)
        return jsonify({'ok':True,'unit':row})

    @app.get('/api/v1/sync/events')
    @auth
    def sync_events():
        after_id = max(0, int(request.args.get('after_id', 0)))
        limit = min(500, max(1, int(request.args.get('limit', 100))))
        rows = database.fetchall("SELECT id,entity,entity_id,operation,payload,created_at FROM sync_outbox WHERE id>%s ORDER BY id LIMIT %s", (after_id,limit))
        import json
        for row in rows:
            try: row['payload'] = json.loads(row.get('payload') or '{}')
            except Exception: row['payload'] = {}
        return jsonify({'ok':True,'events':rows,'next_after_id':rows[-1]['id'] if rows else after_id})

    @app.post('/api/v1/sync/ack')
    @auth
    def sync_ack():
        body=request.get_json(silent=True) or {}
        event_id=body.get('event_id')
        if not isinstance(event_id,int) or event_id<=0:
            return jsonify({'ok':False,'error':'event_id harus integer positif'}),400
        # Outbox global tidak ditandai synced oleh satu perangkat; acknowledgement
        # per-device belum menjadi skema final. Catat aktivitas device saja.
        return jsonify({'ok':True,'accepted':True,'event_id':event_id,'note':'ACK per-device akan disimpan pada skema sync v2.'})

    @app.post('/api/v1/mobile/stock-opname')
    @auth
    def mobile_stock_opname():
        body=request.get_json(silent=True) or {}
        try:
            opname_id=body.get('opname_id')
            if not opname_id:
                opname_id=start_stock_opname(body.get('no_opname','MOB-'+request.headers.get('X-BGAP-Device','')[:24]),body.get('catatan'),database=database,operator=request.headers.get('X-BGAP-Device'))
            add_stock_opname_count(int(opname_id),int(body['barang_id']),int(body['stok_fisik']),body.get('imei'),body.get('catatan'),database=database)
            return jsonify({'ok':True,'opname_id':opname_id}),201
        except Exception as exc:
            return jsonify({'ok':False,'error':str(exc)}),400

    @app.post('/api/v1/mobile/warranty-claims')
    @auth
    def mobile_warranty_claim():
        body=request.get_json(silent=True) or {}
        try:
            claim_id=create_warranty_claim(body['no_klaim'],body['imei'],body['keluhan'],body.get('jenis','toko'),database=database,operator=request.headers.get('X-BGAP-Device'))
            return jsonify({'ok':True,'claim_id':claim_id}),201
        except Exception as exc:
            return jsonify({'ok':False,'error':str(exc)}),400

    from src.sync_api_v2 import register_v2_routes
    register_v2_routes(app, database)
    return app


if __name__ == '__main__':
    if not os.environ.get('BGAP_SYNC_API_TOKEN'):
        raise SystemExit('Atur BGAP_SYNC_API_TOKEN sebelum menjalankan API.')
    app=create_app()
    app.run(host=os.environ.get('BGAP_SYNC_HOST','127.0.0.1'),port=int(os.environ.get('BGAP_SYNC_PORT','8765')),debug=False)
