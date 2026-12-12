"""BGAP POS API v2: device authentication, atomic mobile operations and sync ledger.

Production deployment MUST terminate TLS at a trusted reverse proxy. This module
uses the existing BGAP database adapter and is intentionally conservative about
fields accepted from mobile clients.
"""
import hashlib
import json
import os
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta
from functools import wraps

from flask import request, jsonify, g


def register_v2_routes(app, database):
    from src.security import verify_password, hash_password, needs_rehash

    pk = "INTEGER PRIMARY KEY AUTOINCREMENT" if getattr(database, "engine", "sqlite") == "sqlite" else "BIGINT AUTO_INCREMENT PRIMARY KEY"
    for ddl in [
        f"CREATE TABLE IF NOT EXISTS api_device_token (id {pk}, device_uuid VARCHAR(100) NOT NULL, user_id INTEGER NOT NULL, token_hash VARCHAR(64) NOT NULL UNIQUE, created_at DATETIME DEFAULT CURRENT_TIMESTAMP, last_seen DATETIME, expires_at DATETIME, revoked INTEGER DEFAULT 0)",
        f"CREATE TABLE IF NOT EXISTS api_idempotency (id {pk}, device_uuid VARCHAR(100) NOT NULL, idem_key VARCHAR(100) NOT NULL, response_json TEXT NOT NULL, created_at DATETIME DEFAULT CURRENT_TIMESTAMP, UNIQUE(device_uuid, idem_key))",
        f"CREATE TABLE IF NOT EXISTS api_device_ack (id {pk}, device_uuid VARCHAR(100) NOT NULL, event_id BIGINT NOT NULL, ack_at DATETIME DEFAULT CURRENT_TIMESTAMP, UNIQUE(device_uuid, event_id))",
        f"CREATE TABLE IF NOT EXISTS api_audit_log (id {pk}, device_uuid VARCHAR(100), user_id INTEGER, method VARCHAR(10), path VARCHAR(255), status_code INTEGER, detail TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP)",
    ]:
        database.execute(ddl)

    rate = defaultdict(deque)
    limit = int(os.environ.get("BGAP_API_RATE_LIMIT", "120"))
    window = 60

    def rate_ok():
        now = time.time()
        key = request.remote_addr or "unknown"
        q = rate[key]
        while q and now - q[0] > window:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
        return True

    def audit(status, detail=""):
        try:
            database.execute("INSERT INTO api_audit_log (device_uuid,user_id,method,path,status_code,detail) VALUES (%s,%s,%s,%s,%s,%s)",
                (getattr(g, "device_uuid", None), getattr(g, "user_id", None), request.method, request.path, int(status), str(detail)[:500]))
        except Exception:
            pass

    def require_role(*roles):
        if getattr(g, "user_role", "") not in roles:
            return jsonify(ok=False, error="Akun tidak memiliki hak akses untuk operasi ini."), 403
        return None

    def guarded(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not rate_ok():
                audit(429, "rate limit")
                return jsonify(ok=False, error="Terlalu banyak permintaan; coba lagi sebentar."), 429
            auth = request.headers.get("Authorization", "")
            token = auth[7:].strip() if auth.startswith("Bearer ") else ""
            device = request.headers.get("X-BGAP-Device", "").strip()
            if not token or not device:
                audit(401, "missing token/device")
                return jsonify(ok=False, error="Autentikasi perangkat diperlukan."), 401
            digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
            row = database.fetchone("SELECT t.user_id,t.device_uuid,k.level,k.aktif FROM api_device_token t JOIN kasir k ON k.id=t.user_id WHERE t.token_hash=%s AND t.revoked=0 AND t.expires_at>CURRENT_TIMESTAMP", (digest,))
            if not row or row["device_uuid"] != device or (row.get("aktif") or "Y") != "Y":
                audit(401, "invalid device token")
                return jsonify(ok=False, error="Token perangkat tidak valid."), 401
            g.device_uuid, g.user_id, g.user_role = device, int(row["user_id"]), str(row.get("level") or "kasir").lower()
            database.execute("UPDATE api_device_token SET last_seen=CURRENT_TIMESTAMP WHERE token_hash=%s", (digest,))
            response = fn(*args, **kwargs)
            status = response[1] if isinstance(response, tuple) else 200
            audit(status, "")
            return response
        return wrapper

    def payload(max_bytes=256_000):
        if request.content_length and request.content_length > max_bytes:
            return None, (jsonify(ok=False, error="Payload terlalu besar."), 413)
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return None, (jsonify(ok=False, error="Payload JSON object wajib diisi."), 400)
        return body, None

    def idem_cached(key):
        if not key or len(key) > 100:
            return None
        row = database.fetchone("SELECT response_json FROM api_idempotency WHERE device_uuid=%s AND idem_key=%s", (g.device_uuid, key))
        if row:
            try: return jsonify(json.loads(row["response_json"]))
            except Exception: return jsonify(ok=False, error="Catatan idempotensi rusak."), 500
        return None

    def idem_save(key, response_obj):
        if key:
            database.execute("INSERT INTO api_idempotency (device_uuid,idem_key,response_json) VALUES (%s,%s,%s)",
                (g.device_uuid, key, json.dumps(response_obj, ensure_ascii=False)))

    def emit_sync_event(entity, entity_id, operation, payload_data):
        database.execute(
            "INSERT INTO sync_outbox (entity,entity_id,operation,payload,status) VALUES (%s,%s,%s,%s,'pending')",
            (str(entity), str(entity_id), str(operation), json.dumps(payload_data, ensure_ascii=False))
        )

    @app.post('/api/v2/auth/login')
    def v2_login():
        if not rate_ok(): return jsonify(ok=False, error="Terlalu banyak percobaan login."), 429
        body, error = payload(16_000)
        if error: return error
        username, password = str(body.get("username", "")).strip(), str(body.get("password", ""))
        device = request.headers.get("X-BGAP-Device", "").strip()
        if not username or not password or not device or len(device) > 100:
            return jsonify(ok=False, error="Username, password, dan identitas perangkat wajib diisi."), 400
        user = database.fetchone("SELECT id,username,password,nama,level,aktif FROM kasir WHERE username=%s", (username,))
        if not user or (user.get("aktif") or "Y") != "Y" or not verify_password(password, user.get("password")):
            return jsonify(ok=False, error="Username atau password salah."), 401
        if needs_rehash(user.get("password")):
            database.execute("UPDATE kasir SET password=%s WHERE id=%s", (hash_password(password), user["id"]))
        raw = secrets.token_urlsafe(40)
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        expires = (datetime.utcnow() + timedelta(days=30)).strftime("%Y-%m-%d %H:%M:%S")
        database.execute("UPDATE api_device_token SET revoked=1 WHERE device_uuid=%s", (device,))
        known_device=database.fetchone("SELECT id FROM sync_device WHERE device_uuid=%s",(device,))
        if known_device:
            database.execute("UPDATE sync_device SET device_name=%s,platform='Android',last_seen=CURRENT_TIMESTAMP,active='Y' WHERE id=%s",(request.headers.get('X-BGAP-Device-Name','BGAP Android'),known_device['id']))
        else:
            database.execute("INSERT INTO sync_device (device_uuid,device_name,platform,last_seen,active) VALUES (%s,%s,'Android',CURRENT_TIMESTAMP,'Y')",(device,request.headers.get('X-BGAP-Device-Name','BGAP Android')))
        database.execute("INSERT INTO api_device_token (device_uuid,user_id,token_hash,last_seen,expires_at,revoked) VALUES (%s,%s,%s,CURRENT_TIMESTAMP,%s,0)", (device,int(user['id']),digest,expires))
        try:
            database.execute("INSERT INTO api_audit_log (device_uuid,user_id,method,path,status_code,detail) VALUES (%s,%s,'POST','/api/v2/auth/login',200,%s)", (device,int(user['id']),"login sukses"))
        except Exception: pass
        return jsonify(ok=True, token=raw, user={"id":user['id'],"username":user['username'],"nama":user['nama'],"role":user['level']}), 200

    @app.post('/api/v2/auth/logout')
    @guarded
    def v2_logout():
        database.execute("UPDATE api_device_token SET revoked=1 WHERE device_uuid=%s", (g.device_uuid,))
        return jsonify(ok=True)

    @app.get('/api/v2/dashboard')
    @guarded
    def v2_dashboard():
        stock = database.fetchone("SELECT COUNT(*) AS item_count, COALESCE(SUM(stok),0) AS stock_qty FROM barang") or {}
        sales = database.fetchone("SELECT COUNT(*) AS sales_count, COALESCE(SUM(grand_total),0) AS sales_total FROM penjualan WHERE DATE(tanggal)=DATE(CURRENT_TIMESTAMP)") or {}
        return jsonify(ok=True, items=stock, today=sales)

    @app.get('/api/v2/items')
    @guarded
    def v2_items():
        q = request.args.get('q','').strip()
        rows = database.fetchall("SELECT id,kode,barcode,nama,kategori,satuan,harga_beli,harga_jual,stok,stok_minimal,is_serial FROM barang WHERE (%s='' OR kode LIKE %s OR barcode LIKE %s OR nama LIKE %s) ORDER BY nama LIMIT 300", (q,'%'+q+'%','%'+q+'%','%'+q+'%'))
        return jsonify(ok=True, items=rows)

    @app.post('/api/v2/items')
    @guarded
    def v2_item_create():
        denied=require_role('admin','gudang')
        if denied:return denied
        body, error = payload()
        if error: return error
        required = ["kode", "nama"]
        if any(not str(body.get(k," ")).strip() for k in required): return jsonify(ok=False,error="Kode dan nama barang wajib diisi."),400
        key=request.headers.get('Idempotency-Key','').strip()
        if not key:return jsonify(ok=False,error="Header Idempotency-Key wajib diisi."),400
        cached=idem_cached(key)
        if cached:return cached
        allowed = {k:body.get(k) for k in ("kode","barcode","nama","kategori","satuan","harga_beli","harga_jual","stok","stok_minimal","is_serial") if k in body}
        try:
            with database.transaction():
                cols = list(allowed)
                database.execute("INSERT INTO barang ("+",".join(cols)+") VALUES ("+",".join(["%s"]*len(cols))+")", tuple(allowed[c] for c in cols), commit=False)
                new_id = database.lastrowid
                result={"ok":True,"id":new_id}
                idem_save(key,result)
            return jsonify(result),201
        except Exception as exc: return jsonify(ok=False,error="Gagal menyimpan barang: "+str(exc)[:160]),400

    @app.put('/api/v2/items/<int:item_id>')
    @guarded
    def v2_item_update(item_id):
        denied=require_role('admin','gudang')
        if denied:return denied
        body,error=payload()
        if error:return error
        allowed={k:body[k] for k in ("barcode","nama","kategori","satuan","harga_beli","harga_jual","stok_minimal","is_serial") if k in body}
        if not allowed:return jsonify(ok=False,error="Tidak ada kolom yang dapat diperbarui."),400
        try:
            with database.transaction():
                cols=list(allowed)
                database.execute("UPDATE barang SET "+",".join(c+"=%s" for c in cols)+",updated_at=CURRENT_TIMESTAMP WHERE id=%s",tuple(allowed[c] for c in cols)+(item_id,),commit=False)
                if database.rowcount == 0: raise ValueError("Barang tidak ditemukan")
            return jsonify(ok=True,id=item_id)
        except Exception as exc:return jsonify(ok=False,error=str(exc)[:180]),400

    @app.delete('/api/v2/items/<int:item_id>')
    @guarded
    def v2_item_delete(item_id):
        denied=require_role('admin','gudang')
        if denied:return denied
        try:
            with database.transaction():
                used = database.fetchone("SELECT COUNT(*) AS n FROM penjualan_detail WHERE barang_id=%s", (item_id,))
                bought = database.fetchone("SELECT COUNT(*) AS n FROM pembelian_detail WHERE barang_id=%s", (item_id,))
                if int((used or {}).get('n',0)) or int((bought or {}).get('n',0)):
                    raise ValueError("Barang sudah memiliki riwayat transaksi; nonaktifkan dari Desktop, jangan dihapus.")
                database.execute("DELETE FROM barang WHERE id=%s", (item_id,), commit=False)
                if database.rowcount == 0: raise ValueError("Barang tidak ditemukan.")
            return jsonify(ok=True)
        except Exception as exc: return jsonify(ok=False,error=str(exc)[:180]),400

    @app.get('/api/v2/units/lookup')
    @guarded
    def v2_unit_lookup():
        code=request.args.get('code','').strip()
        if not code:return jsonify(ok=False,error="Kode/IMEI wajib diisi."),400
        row=database.fetchone("SELECT i.imei,i.imei2,i.serial_number,i.status,i.garansi_mulai,i.garansi_sampai,i.lokasi,b.kode,b.nama,b.brand,b.model,b.harga_jual FROM imei i JOIN barang b ON b.id=i.barang_id WHERE i.imei=%s OR i.imei2=%s OR i.serial_number=%s LIMIT 1",(code,code,code))
        return (jsonify(ok=True,unit=row) if row else (jsonify(ok=False,error="Unit tidak ditemukan."),404))

    @app.get('/api/v2/customers')
    @guarded
    def v2_customers():
        q=request.args.get('q','').strip()
        rows=database.fetchall("SELECT id,kode,nama,alamat,telepon,saldo_piutang FROM pelanggan WHERE (%s='' OR kode LIKE %s OR nama LIKE %s OR telepon LIKE %s) ORDER BY nama LIMIT 300",(q,'%'+q+'%','%'+q+'%','%'+q+'%'))
        return jsonify(ok=True,customers=rows)

    @app.post('/api/v2/customers')
    @guarded
    def v2_customer_create():
        denied=require_role('admin','kasir')
        if denied:return denied
        body,error=payload()
        if error:return error
        if not str(body.get('kode','')).strip() or not str(body.get('nama','')).strip():return jsonify(ok=False,error="Kode dan nama pelanggan wajib diisi."),400
        key=request.headers.get('Idempotency-Key','').strip()
        if not key:return jsonify(ok=False,error="Header Idempotency-Key wajib diisi."),400
        cached=idem_cached(key)
        if cached:return cached
        try:
            with database.transaction():
                database.execute("INSERT INTO pelanggan (kode,nama,alamat,telepon) VALUES (%s,%s,%s,%s)",(body['kode'],body['nama'],body.get('alamat',''),body.get('telepon','')),commit=False)
                new_id=database.lastrowid
                result={"ok":True,"id":new_id}
                idem_save(key,result)
            return jsonify(result),201
        except Exception as exc:return jsonify(ok=False,error=str(exc)[:180]),400

    @app.put('/api/v2/customers/<int:customer_id>')
    @guarded
    def v2_customer_update(customer_id):
        denied=require_role('admin','kasir')
        if denied:return denied
        body,error=payload()
        if error:return error
        allowed={k:body[k] for k in ('nama','alamat','telepon') if k in body}
        if not allowed:return jsonify(ok=False,error="Tidak ada kolom yang dapat diperbarui."),400
        try:
            cols=list(allowed)
            database.execute("UPDATE pelanggan SET "+",".join(c+"=%s" for c in cols)+" WHERE id=%s",tuple(allowed[c] for c in cols)+(customer_id,))
            if database.rowcount==0:return jsonify(ok=False,error="Pelanggan tidak ditemukan."),404
            return jsonify(ok=True,id=customer_id)
        except Exception as exc:return jsonify(ok=False,error=str(exc)[:160]),400

    @app.delete('/api/v2/customers/<int:customer_id>')
    @guarded
    def v2_customer_delete(customer_id):
        denied=require_role('admin','kasir')
        if denied:return denied
        try:
            with database.transaction():
                used=database.fetchone("SELECT COUNT(*) AS n FROM penjualan WHERE pelanggan_id=%s",(customer_id,))
                if int((used or {}).get('n',0)):raise ValueError("Pelanggan memiliki riwayat penjualan; data tidak dihapus.")
                database.execute("DELETE FROM pelanggan WHERE id=%s",(customer_id,),commit=False)
                if database.rowcount==0:raise ValueError("Pelanggan tidak ditemukan.")
            return jsonify(ok=True)
        except Exception as exc:return jsonify(ok=False,error=str(exc)[:160]),400

    @app.get('/api/v2/cash')
    @guarded
    def v2_cash():
        rows=database.fetchall("SELECT id,kode,nama,saldo FROM kas ORDER BY nama")
        return jsonify(ok=True,accounts=rows)

    @app.post('/api/v2/cash/mutations')
    @guarded
    def v2_cash_mutation():
        denied=require_role('admin')
        if denied:return denied
        body,error=payload()
        if error:return error
        key=request.headers.get('Idempotency-Key','').strip()
        if not key:return jsonify(ok=False,error="Header Idempotency-Key wajib diisi."),400
        cached=idem_cached(key)
        if cached:return cached
        try:
            cash_id=int(body.get('kas_id',0)); amount=float(body.get('jumlah',0)); kind=str(body.get('tipe','')).lower()
            if cash_id<=0 or amount<=0 or kind not in ('masuk','keluar'):raise ValueError("Kas, jumlah positif, dan tipe masuk/keluar wajib diisi.")
            with database.transaction():
                account=database.fetchone("SELECT id,saldo FROM kas WHERE id=%s",(cash_id,))
                if not account:raise ValueError("Akun kas tidak ditemukan.")
                new_balance=float(account['saldo'])+(amount if kind=='masuk' else -amount)
                if new_balance < 0:raise ValueError("Saldo kas tidak mencukupi.")
                database.execute("UPDATE kas SET saldo=%s WHERE id=%s",(new_balance,cash_id),commit=False)
                database.execute("INSERT INTO kas_mutasi (kas_id,tipe,jumlah,referensi,keterangan,operator) VALUES (%s,%s,%s,%s,%s,%s)",(cash_id,kind,amount,body.get('referensi'),body.get('keterangan',''),str(g.user_id)),commit=False)
                result={"ok":True,"saldo":new_balance}
                idem_save(key,result)
            return jsonify(result),201
        except Exception as exc:return jsonify(ok=False,error=str(exc)[:180]),400

    @app.get('/api/v2/suppliers')
    @guarded
    def v2_suppliers():
        q=request.args.get('q','').strip()
        rows=database.fetchall("SELECT id,kode,nama,alamat,telepon,saldo_hutang FROM supplier WHERE (%s='' OR kode LIKE %s OR nama LIKE %s OR telepon LIKE %s) ORDER BY nama LIMIT 300",(q,'%'+q+'%','%'+q+'%','%'+q+'%'))
        return jsonify(ok=True,suppliers=rows)

    @app.post('/api/v2/purchases')
    @guarded
    def v2_purchases():
        denied=require_role('admin','gudang')
        if denied:return denied
        body,error=payload()
        if error:return error
        key=request.headers.get('Idempotency-Key','').strip()
        if not key:return jsonify(ok=False,error="Header Idempotency-Key wajib diisi."),400
        cached=idem_cached(key)
        if cached:return cached
        try:
            supplier_id=int(body.get('supplier_id',0)); lines=body.get('items')
            if supplier_id<=0 or not database.fetchone("SELECT id FROM supplier WHERE id=%s",(supplier_id,)):
                raise ValueError("Supplier tidak ditemukan.")
            if not isinstance(lines,list) or not lines or len(lines)>100:raise ValueError("Detail pembelian tidak valid.")
            normalized=[]; subtotal=0.0; seen_items=set()
            for line in lines:
                item_id=int(line.get('barang_id',0)); qty=int(line.get('qty',0)); price=float(line.get('harga',-1))
                if item_id in seen_items:raise ValueError("Barang yang sama tidak boleh diulang dalam satu transaksi pembelian.")
                seen_items.add(item_id)
                if item_id<=0 or qty<=0 or price<0:raise ValueError("Barang, qty, dan harga pembelian tidak valid.")
                item=database.fetchone("SELECT id,nama,stok,is_serial FROM barang WHERE id=%s",(item_id,))
                if not item:raise ValueError("Barang tidak ditemukan.")
                units=line.get('units') or []
                if (item.get('is_serial') or 'N')=='Y' and len(units)!=qty:raise ValueError("Setiap unit serial wajib memiliki IMEI/serial.")
                if units and len(units)!=qty:raise ValueError("Jumlah data serial harus sama dengan qty.")
                for unit in units:
                    imei=str(unit.get('imei') or '').strip()
                    if not imei:raise ValueError("IMEI 1 wajib diisi.")
                    if database.fetchone("SELECT id FROM imei WHERE imei=%s OR imei2=%s OR serial_number=%s",(imei,imei,imei)):raise ValueError("IMEI/serial sudah terdaftar: "+imei)
                normalized.append((item,qty,price,units));subtotal+=qty*price
            discount=float(body.get('diskon',0)); grand=max(0.0,subtotal-discount)
            paid=float(body.get('dibayar',0)); cash_id=int(body.get('kas_id',0) or 0)
            if discount<0 or discount>subtotal or paid<0 or paid>grand:raise ValueError("Diskon atau pembayaran tidak valid.")
            if paid>0 and (cash_id<=0 or not database.fetchone("SELECT id FROM kas WHERE id=%s",(cash_id,))):raise ValueError("Akun kas/bank wajib dipilih untuk pembayaran.")
            invoice=str(body.get('no_faktur') or ('MOB-B'+secrets.token_hex(5).upper()))
            with database.transaction():
                status='lunas' if paid>=grand else 'hutang'
                database.execute("INSERT INTO pembelian (no_faktur,supplier_id,total,diskon,grand_total,pembayaran,kas_id,status,operator) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",(invoice,supplier_id,subtotal,discount,grand,'cash' if paid>=grand else 'kredit',cash_id or None,status,str(g.user_id)),commit=False)
                purchase_id=database.lastrowid
                for item,qty,price,units in normalized:
                    database.execute("INSERT INTO pembelian_detail (pembelian_id,barang_id,qty,harga,subtotal) VALUES (%s,%s,%s,%s,%s)",(purchase_id,item['id'],qty,price,qty*price),commit=False)
                    old=int(item.get('stok') or 0)
                    database.execute("UPDATE barang SET stok=stok+%s,harga_beli=%s,updated_at=CURRENT_TIMESTAMP WHERE id=%s",(qty,price,item['id']),commit=False)
                    database.execute("INSERT INTO stok_history (barang_id,tipe,qty,stok_awal,stok_akhir,referensi,keterangan) VALUES (%s,'in',%s,%s,%s,%s,'Pembelian Android')",(item['id'],qty,old,old+qty,invoice),commit=False)
                    for unit in units:
                        imei=str(unit.get('imei')).strip()
                        database.execute("INSERT INTO imei (barang_id,imei,imei2,serial_number,status,pembelian_id,unit_cost,supplier_id) VALUES (%s,%s,%s,%s,'ready',%s,%s,%s)",(item['id'],imei,unit.get('imei2'),unit.get('serial_number'),purchase_id,price,supplier_id),commit=False)
                        unit_id=database.lastrowid
                        database.execute("INSERT INTO unit_cost_history (imei_id,modal,sumber,referensi,supplier_id,operator) VALUES (%s,%s,'mobile_purchase',%s,%s,%s)",(unit_id,price,invoice,supplier_id,str(g.user_id)),commit=False)
                if paid>0:
                    database.execute("UPDATE kas SET saldo=saldo-%s WHERE id=%s",(paid,cash_id),commit=False)
                    database.execute("INSERT INTO kas_mutasi (kas_id,tipe,jumlah,referensi,keterangan,operator) VALUES (%s,'keluar',%s,%s,'Pembayaran pembelian Android',%s)",(cash_id,paid,invoice,str(g.user_id)),commit=False)
                debt=grand-paid
                if debt>0:database.execute("UPDATE supplier SET saldo_hutang=COALESCE(saldo_hutang,0)+%s WHERE id=%s",(debt,supplier_id),commit=False)
                result={'ok':True,'purchase_id':purchase_id,'no_faktur':invoice,'grand_total':grand,'hutang':debt}
                emit_sync_event('purchase', purchase_id, 'insert', {'no_faktur':invoice,'supplier_id':supplier_id,'grand_total':grand,'hutang':debt})
                idem_save(key,result)
            return jsonify(result),201
        except Exception as exc:return jsonify(ok=False,error=str(exc)[:200]),400

    @app.post('/api/v2/expenses')
    @guarded
    def v2_expenses():
        denied=require_role('admin')
        if denied:return denied
        body,error=payload()
        if error:return error
        key=request.headers.get('Idempotency-Key','').strip()
        if not key:return jsonify(ok=False,error="Header Idempotency-Key wajib diisi."),400
        cached=idem_cached(key)
        if cached:return cached
        try:
            category=str(body.get('kategori','')).strip(); description=str(body.get('keterangan','')).strip()
            amount=float(body.get('jumlah',0)); cash_id=int(body.get('kas_id',0))
            if not category or not description or amount<=0:raise ValueError("Kategori, keterangan, dan jumlah positif wajib diisi.")
            with database.transaction():
                account=database.fetchone("SELECT id,saldo FROM kas WHERE id=%s",(cash_id,))
                if not account:raise ValueError("Akun kas/bank tidak ditemukan.")
                if float(account['saldo'])<amount:raise ValueError("Saldo kas/bank tidak mencukupi.")
                ref=str(body.get('referensi') or ('MOB-EXP-'+secrets.token_hex(4).upper()))
                database.execute("INSERT INTO biaya_operasional (kategori,keterangan,jumlah,kas_id,metode,referensi,operator) VALUES (%s,%s,%s,%s,%s,%s,%s)",(category,description,amount,cash_id,body.get('metode','tunai'),ref,str(g.user_id)),commit=False)
                expense_id=database.lastrowid
                database.execute("UPDATE kas SET saldo=saldo-%s WHERE id=%s",(amount,cash_id),commit=False)
                database.execute("INSERT INTO kas_mutasi (kas_id,tipe,jumlah,referensi,keterangan,operator) VALUES (%s,'keluar',%s,%s,%s,%s)",(cash_id,amount,ref,'Biaya operasional: '+category+' - '+description,str(g.user_id)),commit=False)
                database.execute("INSERT INTO audit_log (username,aksi,modul,referensi,detail) VALUES (%s,'tambah','biaya_operasional',%s,%s)",(str(g.user_id),ref,category+': '+str(amount)),commit=False)
                result={'ok':True,'expense_id':expense_id,'referensi':ref}
                emit_sync_event('expense', expense_id, 'insert', {'referensi':ref,'kategori':category,'jumlah':amount,'kas_id':cash_id})
                idem_save(key,result)
            return jsonify(result),201
        except Exception as exc:return jsonify(ok=False,error=str(exc)[:200]),400

    @app.post('/api/v2/sales')
    @guarded
    def v2_sales():
        denied=require_role('admin','kasir')
        if denied:return denied
        body,error=payload()
        if error:return error
        key=request.headers.get('Idempotency-Key','').strip()
        if not key:return jsonify(ok=False,error="Header Idempotency-Key wajib diisi."),400
        cached=idem_cached(key)
        if cached:return cached
        lines=body.get('items')
        if not isinstance(lines,list) or not lines or len(lines)>100:return jsonify(ok=False,error="Daftar item penjualan tidak valid."),400
        try:
            total=0.0; normalized=[]
            for line in lines:
                item_id=int(line.get('barang_id',0)); qty=int(line.get('qty',0)); price=float(line.get('harga',-1))
                if item_id<=0 or qty<=0 or price<0:raise ValueError("Detail barang tidak valid.")
                item=database.fetchone("SELECT id,nama,stok,is_serial FROM barang WHERE id=%s",(item_id,))
                if not item or int(item['stok'])<qty:raise ValueError("Barang tidak ditemukan atau stok tidak cukup: "+str(item.get('nama','')) if item else "Barang tidak ditemukan.")
                unit_id=None
                unit_code=str(line.get('imei') or line.get('serial_number') or '').strip()
                if (item.get('is_serial') or 'N') == 'Y' and not unit_code:
                    raise ValueError("IMEI/serial wajib diisi untuk barang serial: "+str(item.get('nama','')))
                if unit_code:
                    if qty != 1: raise ValueError("Satu IMEI/serial hanya boleh digunakan untuk qty 1.")
                    unit=database.fetchone("SELECT id,status FROM imei WHERE barang_id=%s AND (imei=%s OR imei2=%s OR serial_number=%s) LIMIT 1",(item_id,unit_code,unit_code,unit_code))
                    if not unit or unit.get('status') != 'ready': raise ValueError("IMEI/serial tidak ditemukan atau unit bukan status ready.")
                    unit_id=unit['id']
                subtotal=qty*price;total+=subtotal;normalized.append((item_id,qty,price,subtotal,int(item['stok']),unit_id))
            discount=max(0.0,float(body.get('diskon',0))); grand=max(0.0,total-discount)
            cash=float(body.get('tunai',grand)); cash_id=int(body.get('kas_id',0) or 0)
            if cash_id <= 0: raise ValueError("Akun kas/bank wajib dipilih.")
            if cash < grand:raise ValueError("Pembayaran tunai kurang; transaksi kredit belum didukung endpoint ini.")
            cash_account=database.fetchone("SELECT id FROM kas WHERE id=%s",(cash_id,))
            if not cash_account:raise ValueError("Akun kas/bank tidak ditemukan.")
            customer_id=body.get('pelanggan_id')
            if customer_id not in (None, "", 0, "0") and not database.fetchone("SELECT id FROM pelanggan WHERE id=%s",(int(customer_id),)):
                raise ValueError("Pelanggan tidak ditemukan.")
            with database.transaction():
                invoice=str(body.get('no_faktur') or ('MOB-'+secrets.token_hex(6).upper()))
                database.execute("INSERT INTO penjualan (no_faktur,pelanggan_id,total,diskon,grand_total,tunai,kembali,kas_id,operator) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",(invoice,body.get('pelanggan_id'),total,discount,grand,cash,cash-grand,cash_id,str(g.user_id)),commit=False)
                sale_id=database.lastrowid
                for item_id,qty,price,subtotal,old_stock,unit_id in normalized:
                    database.execute("INSERT INTO penjualan_detail (penjualan_id,barang_id,qty,harga,subtotal) VALUES (%s,%s,%s,%s,%s)",(sale_id,item_id,qty,price,subtotal),commit=False)
                    database.execute("UPDATE barang SET stok=stok-%s,updated_at=CURRENT_TIMESTAMP WHERE id=%s AND stok>=%s",(qty,item_id,qty),commit=False)
                    if database.rowcount != 1:raise ValueError("Stok berubah saat transaksi diproses; silakan ulangi.")
                    database.execute("INSERT INTO stok_history (barang_id,tipe,qty,stok_awal,stok_akhir,referensi,keterangan) VALUES (%s,'out',%s,%s,%s,%s,'Penjualan Android')",(item_id,qty,old_stock,old_stock-qty,invoice),commit=False)
                    if unit_id:
                        database.execute("UPDATE imei SET status='sold',penjualan_id=%s WHERE id=%s AND status='ready'",(sale_id,unit_id),commit=False)
                        if database.rowcount != 1:raise ValueError("Status unit berubah; transaksi dibatalkan.")
                if cash_id:
                    database.execute("UPDATE kas SET saldo=saldo+%s WHERE id=%s",(grand,cash_id),commit=False)
                    database.execute("INSERT INTO kas_mutasi (kas_id,tipe,jumlah,referensi,keterangan,operator) VALUES (%s,'masuk',%s,%s,%s,%s)",(cash_id,grand,invoice,"Penjualan Android",str(g.user_id)),commit=False)
                result={"ok":True,"sale_id":sale_id,"no_faktur":invoice,"grand_total":grand}
                emit_sync_event('sale', sale_id, 'insert', {'no_faktur':invoice,'pelanggan_id':customer_id,'grand_total':grand,'kas_id':cash_id})
                idem_save(key,result)
            return jsonify(result),201
        except Exception as exc:return jsonify(ok=False,error=str(exc)[:200]),400

    @app.get('/api/v2/sync/events')
    @guarded
    def v2_events():
        try:after=max(0,int(request.args.get('after_id',0)));limit=min(500,max(1,int(request.args.get('limit',100))))
        except ValueError:return jsonify(ok=False,error="Cursor/limit tidak valid."),400
        rows=database.fetchall("SELECT id,entity,entity_id,operation,payload,created_at FROM sync_outbox WHERE id>%s ORDER BY id LIMIT %s",(after,limit))
        for row in rows:
            try:row['payload']=json.loads(row.get('payload') or '{}')
            except Exception:row['payload']={}
        return jsonify(ok=True,events=rows,next_after_id=rows[-1]['id'] if rows else after)

    @app.post('/api/v2/sync/ack')
    @guarded
    def v2_ack():
        body,error=payload(16_000)
        if error:return error
        try:event_id=int(body.get('event_id',0))
        except Exception:event_id=0
        if event_id<=0:return jsonify(ok=False,error="event_id harus integer positif."),400
        exists=database.fetchone("SELECT id FROM api_device_ack WHERE device_uuid=%s AND event_id=%s",(g.device_uuid,event_id))
        if not exists: database.execute("INSERT INTO api_device_ack (device_uuid,event_id) VALUES (%s,%s)",(g.device_uuid,event_id))
        return jsonify(ok=True,device=g.device_uuid,event_id=event_id,duplicate=bool(exists))

    @app.post('/api/v2/sync/operations')
    @guarded
    def v2_sync_operation():
        body,error=payload()
        if error:return error
        key=request.headers.get('Idempotency-Key','').strip()
        if not key:return jsonify(ok=False,error="Idempotency-Key wajib diisi."),400
        cached=idem_cached(key)
        if cached:return cached
        module=str(body.get('module',''));action=str(body.get('action',''));data=body.get('payload')
        if module not in ('items','customers','cash') or action not in ('create','update') or not isinstance(data,dict):
            return jsonify(ok=False,error="Operasi offline tidak diizinkan atau payload tidak valid."),400
        roles={'items':('admin','gudang'),'customers':('admin','kasir'),'cash':('admin',)}
        denied=require_role(*roles[module])
        if denied:return denied
        try:
            with database.transaction():
                if module=='items' and action=='create':
                    if not data.get('kode') or not data.get('nama'):raise ValueError("Kode dan nama barang wajib diisi.")
                    database.execute("INSERT INTO barang (kode,barcode,nama,kategori,satuan,harga_beli,harga_jual,stok,stok_minimal,is_serial) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",(data['kode'],data.get('barcode'),data['nama'],data.get('kategori'),data.get('satuan','PCS'),float(data.get('harga_beli',0)),float(data.get('harga_jual',0)),int(data.get('stok',0)),int(data.get('stok_minimal',0)),data.get('is_serial','N')),commit=False)
                    result={'ok':True,'id':database.lastrowid}
                elif module=='customers' and action=='create':
                    if not data.get('kode') or not data.get('nama'):raise ValueError("Kode dan nama pelanggan wajib diisi.")
                    database.execute("INSERT INTO pelanggan (kode,nama,alamat,telepon) VALUES (%s,%s,%s,%s)",(data['kode'],data['nama'],data.get('alamat',''),data.get('telepon','')),commit=False)
                    result={'ok':True,'id':database.lastrowid}
                elif module=='cash' and action=='create':
                    kind=data.get('tipe'); amount=float(data.get('jumlah',0)); cash_id=int(data.get('kas_id',0))
                    if kind not in ('masuk','keluar') or amount<=0:raise ValueError("Mutasi kas tidak valid.")
                    acc=database.fetchone("SELECT saldo FROM kas WHERE id=%s",(cash_id,))
                    if not acc:raise ValueError("Akun kas tidak ditemukan.")
                    bal=float(acc['saldo'])+(amount if kind=='masuk' else -amount)
                    if bal<0:raise ValueError("Saldo kas tidak cukup.")
                    database.execute("UPDATE kas SET saldo=%s WHERE id=%s",(bal,cash_id),commit=False)
                    database.execute("INSERT INTO kas_mutasi (kas_id,tipe,jumlah,keterangan,operator) VALUES (%s,%s,%s,%s,%s)",(cash_id,kind,amount,data.get('keterangan',''),str(g.user_id)),commit=False)
                    result={'ok':True,'saldo':bal}
                else:raise ValueError("Operasi update offline belum diaktifkan untuk modul ini.")
                emit_sync_event(module, result.get('id', result.get('saldo', '')), action, {'operation_id':body.get('operation_id'),'result':result})
                idem_save(key,result)
            return jsonify(result),201
        except Exception as exc:return jsonify(ok=False,error=str(exc)[:180]),400

