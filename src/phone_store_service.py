"""Layanan operasional toko HP untuk BGAP POS v6.5.

API service ini menjadi lapisan bisnis yang dapat dipakai UI desktop sekarang dan
adapter REST Android pada tahap berikutnya. Tidak mengklaim sinkronisasi Android
sudah aktif; sync_outbox hanya menyiapkan antrean perubahan.
"""
from datetime import datetime
import json
import uuid

from src.database import db as default_db


class PhoneStoreError(Exception):
    """Kesalahan validasi operasional yang aman ditampilkan ke pengguna."""


def _db(database=None):
    return database or default_db


def _operator(value=None):
    if value:
        return str(value)
    try:
        from src.session import get_username
        return get_username()
    except Exception:
        return "system"


def register_phone_unit(barang_id, imei, unit_cost, imei2=None, serial_number=None,
                        supplier_id=None, purchase_id=None, warranty_months=0,
                        database=None, operator=None, reference=None):
    """Daftarkan satu unit fisik HP; IMEI utama wajib unik."""
    d = _db(database)
    imei = str(imei or "").strip()
    if not imei:
        raise PhoneStoreError("IMEI 1 wajib diisi.")
    if float(unit_cost) < 0:
        raise PhoneStoreError("Modal unit tidak boleh negatif.")
    barang = d.fetchone("SELECT id, stok FROM barang WHERE id=%s", (barang_id,))
    if not barang:
        raise PhoneStoreError("Barang tidak ditemukan.")
    if d.fetchone("SELECT id FROM imei WHERE imei=%s", (imei,)):
        raise PhoneStoreError("IMEI sudah terdaftar.")
    garansi_mulai = datetime.now().strftime("%Y-%m-%d")
    garansi_sampai = None
    if int(warranty_months or 0) > 0:
        from calendar import monthrange
        now = datetime.now()
        month_index = now.month - 1 + int(warranty_months)
        year = now.year + month_index // 12
        month = month_index % 12 + 1
        day = min(now.day, monthrange(year, month)[1])
        garansi_sampai = now.replace(year=year, month=month, day=day).strftime("%Y-%m-%d")
    with d.transaction():
        d.execute("""INSERT INTO imei
            (barang_id,imei,status,pembelian_id,imei2,serial_number,unit_cost,supplier_id,
             garansi_mulai,garansi_sampai,lokasi)
            VALUES (%s,%s,'ready',%s,%s,%s,%s,%s,%s,%s,'Toko Utama')""",
            (barang_id, imei, purchase_id, imei2, serial_number, float(unit_cost), supplier_id,
             garansi_mulai, garansi_sampai), commit=False)
        unit_id = d.lastrowid
        d.execute("INSERT INTO unit_cost_history (imei_id,modal,sumber,referensi,supplier_id,operator) VALUES (%s,%s,'pembelian',%s,%s,%s)",
                  (unit_id, float(unit_cost), reference or (str(purchase_id) if purchase_id else None), supplier_id, _operator(operator)), commit=False)
        d.execute("UPDATE barang SET stok=COALESCE(stok,0)+1, harga_beli=%s WHERE id=%s",
                  (float(unit_cost), barang_id), commit=False)
        d.execute("INSERT INTO stok_history (barang_id,tipe,qty,stok_awal,stok_akhir,referensi,keterangan) VALUES (%s,'in',1,%s,%s,%s,%s)",
                  (barang_id, int(barang.get('stok') or 0), int(barang.get('stok') or 0)+1,
                   reference or "UNIT-IMEI", "Penerimaan unit " + imei), commit=False)
        d.execute("INSERT INTO audit_log (username,aksi,modul,referensi,detail) VALUES (%s,'register_unit','imei',%s,%s)",
                  (_operator(operator), imei, "Unit HP didaftarkan"), commit=False)
        _queue_sync(d, "imei", unit_id, "upsert", {"imei": imei, "barang_id": barang_id, "status": "ready"})
    return unit_id


def record_unit_cost(imei, modal, sumber="penyesuaian", referensi=None, supplier_id=None,
                     catatan=None, database=None, operator=None):
    d = _db(database)
    if float(modal) < 0:
        raise PhoneStoreError("Modal tidak boleh negatif.")
    unit = d.fetchone("SELECT id FROM imei WHERE imei=%s", (str(imei).strip(),))
    if not unit:
        raise PhoneStoreError("IMEI tidak ditemukan.")
    with d.transaction():
        d.execute("UPDATE imei SET unit_cost=%s, supplier_id=COALESCE(%s,supplier_id) WHERE id=%s",
                  (float(modal), supplier_id, unit['id']), commit=False)
        d.execute("INSERT INTO unit_cost_history (imei_id,modal,sumber,referensi,supplier_id,catatan,operator) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                  (unit['id'], float(modal), sumber, referensi, supplier_id, catatan, _operator(operator)), commit=False)
        _queue_sync(d, "unit_cost_history", unit['id'], "insert", {"imei": imei, "modal": float(modal), "sumber": sumber})
    return True


def unit_cost_history(imei, database=None):
    return _db(database).fetchall("""SELECT h.*, i.imei FROM unit_cost_history h
        JOIN imei i ON i.id=h.imei_id WHERE i.imei=%s ORDER BY h.tanggal,h.id""", (imei,))


def profit_per_phone(dari=None, sampai=None, database=None):
    """Laba per unit terjual = harga jual unit - modal unit tersimpan."""
    d = _db(database)
    sql = """SELECT i.imei,i.imei2,i.serial_number,b.kode,b.nama,i.tgl_jual,
        COALESCE(i.harga_jual,0) AS harga_jual,COALESCE(i.unit_cost,0) AS modal,
        COALESCE(i.harga_jual,0)-COALESCE(i.unit_cost,0) AS laba,
        p.no_faktur,p.operator
        FROM imei i JOIN barang b ON b.id=i.barang_id
        LEFT JOIN penjualan p ON p.id=i.penjualan_id WHERE i.status='sold'"""
    params=[]
    if dari:
        sql += " AND date(i.tgl_jual)>=date(%s)"; params.append(dari)
    if sampai:
        sql += " AND date(i.tgl_jual)<=date(%s)"; params.append(sampai)
    sql += " ORDER BY i.tgl_jual DESC,i.id DESC"
    rows=d.fetchall(sql,tuple(params))
    return {"rows":rows,"total_modal":sum(float(x.get('modal') or 0) for x in rows),
            "total_penjualan":sum(float(x.get('harga_jual') or 0) for x in rows),
            "total_laba":sum(float(x.get('laba') or 0) for x in rows)}


def create_purchase_order(no_po, supplier_id, items, catatan=None, database=None, operator=None):
    d=_db(database)
    if not no_po or not items:
        raise PhoneStoreError("Nomor PO dan minimal satu barang wajib diisi.")
    if not d.fetchone("SELECT id FROM supplier WHERE id=%s", (supplier_id,)):
        raise PhoneStoreError("Supplier tidak ditemukan.")
    total=0
    for item in items:
        qty=int(item.get('qty',0)); harga=float(item.get('harga',0))
        if qty <= 0 or harga < 0: raise PhoneStoreError("Qty harus positif dan harga tidak boleh negatif.")
        if not d.fetchone("SELECT id FROM barang WHERE id=%s", (item.get('barang_id'),)):
            raise PhoneStoreError("Barang pada PO tidak ditemukan.")
        total += qty*harga
    with d.transaction():
        d.execute("INSERT INTO purchase_order (no_po,supplier_id,status,subtotal,catatan,operator) VALUES (%s,%s,'draft',%s,%s,%s)",
                  (no_po,supplier_id,total,catatan,_operator(operator)),commit=False)
        po_id=d.lastrowid
        for item in items:
            d.execute("INSERT INTO purchase_order_detail (po_id,barang_id,qty,harga) VALUES (%s,%s,%s,%s)",
                      (po_id,int(item['barang_id']),int(item['qty']),float(item['harga'])),commit=False)
        _queue_sync(d,"purchase_order",po_id,"insert",{"no_po":no_po,"status":"draft","subtotal":total})
    return po_id


def set_purchase_order_status(po_id, status, database=None, operator=None):
    if status not in ("approved", "cancelled"):
        raise PhoneStoreError("Status hanya dapat diubah menjadi approved atau cancelled melalui fungsi ini.")
    d=_db(database)
    po=d.fetchone("SELECT status FROM purchase_order WHERE id=%s",(po_id,))
    if not po or po['status']!='draft': raise PhoneStoreError("PO tidak ditemukan atau bukan berstatus draft.")
    with d.transaction():
        d.execute("UPDATE purchase_order SET status=%s,approved_at=CURRENT_TIMESTAMP WHERE id=%s",(status,po_id),commit=False)
        _queue_sync(d,"purchase_order",po_id,"update",{"status":status})
    return True


def receive_purchase_order(po_id, received_lines, database=None, operator=None):
    """Terima PO. received_lines: [{detail_id, units:[{imei,imei2,serial_number}], qty}].
    Untuk HP serial, satu unit harus memiliki IMEI unik. Barang non-serial memakai qty.
    """
    d=_db(database)
    po=d.fetchone("SELECT * FROM purchase_order WHERE id=%s",(po_id,))
    if not po or po['status']!='approved': raise PhoneStoreError("PO harus disetujui sebelum diterima.")
    with d.transaction():
        for line in received_lines:
            detail=d.fetchone("SELECT * FROM purchase_order_detail WHERE id=%s AND po_id=%s",(line.get('detail_id'),po_id))
            if not detail: raise PhoneStoreError("Detail PO tidak ditemukan.")
            qty=int(line.get('qty',len(line.get('units') or [])))
            if qty<=0 or int(detail['diterima'] or 0)+qty>int(detail['qty']): raise PhoneStoreError("Jumlah penerimaan melebihi sisa PO.")
            barang=d.fetchone("SELECT * FROM barang WHERE id=%s",(detail['barang_id'],))
            units=line.get('units') or []
            if (barang.get('is_serial')=='Y') and len(units)!=qty:
                raise PhoneStoreError("Setiap unit HP serial wajib memiliki data IMEI.")
            if barang.get('is_serial')=='Y':
                for unit in units:
                    imei_value=str(unit.get('imei') or '').strip()
                    if not imei_value:
                        raise PhoneStoreError("IMEI 1 wajib diisi untuk setiap unit.")
                    if d.fetchone("SELECT id FROM imei WHERE imei=%s",(imei_value,)):
                        raise PhoneStoreError("IMEI sudah terdaftar: "+imei_value)
                    warranty_end=None
                    months=int(barang.get('garansi_bulan') or 0)
                    if months>0:
                        from calendar import monthrange
                        now=datetime.now(); mi=now.month-1+months; yy=now.year+mi//12; mm=mi%12+1
                        warranty_end=now.replace(year=yy,month=mm,day=min(now.day,monthrange(yy,mm)[1])).strftime('%Y-%m-%d')
                    d.execute("""INSERT INTO imei (barang_id,imei,status,pembelian_id,imei2,serial_number,unit_cost,supplier_id,garansi_mulai,garansi_sampai,lokasi)
                        VALUES (%s,%s,'ready',NULL,%s,%s,%s,%s,%s,%s,'Toko Utama')""",
                        (detail['barang_id'],imei_value,unit.get('imei2'),unit.get('serial_number'),float(detail['harga']),po['supplier_id'],datetime.now().strftime('%Y-%m-%d'),warranty_end),commit=False)
                    new_unit_id=d.lastrowid
                    d.execute("INSERT INTO unit_cost_history (imei_id,modal,sumber,referensi,supplier_id,operator) VALUES (%s,%s,'purchase_order',%s,%s,%s)",
                        (new_unit_id,float(detail['harga']),po['no_po'],po['supplier_id'],_operator(operator)),commit=False)
                    old_stock=int(barang.get('stok') or 0)
                    d.execute("UPDATE barang SET stok=stok+1,harga_beli=%s WHERE id=%s",(float(detail['harga']),detail['barang_id']),commit=False)
                    d.execute("INSERT INTO stok_history (barang_id,tipe,qty,stok_awal,stok_akhir,referensi,keterangan) VALUES (%s,'in',1,%s,%s,%s,%s)",
                        (detail['barang_id'],old_stock,old_stock+1,po['no_po'],'Penerimaan unit '+imei_value),commit=False)
                    _queue_sync(d,'imei',new_unit_id,'upsert',{'imei':imei_value,'barang_id':detail['barang_id'],'status':'ready'})
            else:
                old=int(barang.get('stok') or 0)
                d.execute("UPDATE barang SET stok=stok+%s,harga_beli=%s WHERE id=%s",(qty,detail['harga'],detail['barang_id']),commit=False)
                d.execute("INSERT INTO stok_history (barang_id,tipe,qty,stok_awal,stok_akhir,referensi,keterangan) VALUES (%s,'in',%s,%s,%s,%s,'Penerimaan Purchase Order')",
                          (detail['barang_id'],qty,old,old+qty,po['no_po']),commit=False)
            d.execute("UPDATE purchase_order_detail SET diterima=diterima+%s WHERE id=%s",(qty,detail['id']),commit=False)
        remain=d.fetchone("SELECT COUNT(*) AS n FROM purchase_order_detail WHERE po_id=%s AND diterima<qty",(po_id,))
        new_status='received' if int(remain['n'])==0 else 'partially_received'
        d.execute("UPDATE purchase_order SET status=%s,received_at=CURRENT_TIMESTAMP WHERE id=%s",(new_status,po_id),commit=False)
        _queue_sync(d,"purchase_order",po_id,"update",{"status":new_status})
    return new_status


def start_stock_opname(no_opname, catatan=None, database=None, operator=None):
    d=_db(database)
    with d.transaction():
        d.execute("INSERT INTO stock_opname (no_opname,status,catatan,operator) VALUES (%s,'draft',%s,%s)",(no_opname,catatan,_operator(operator)),commit=False)
        oid=d.lastrowid
        _queue_sync(d,"stock_opname",oid,"insert",{"no_opname":no_opname,"status":"draft"})
    return oid


def add_stock_opname_count(opname_id, barang_id, stok_fisik, imei=None, catatan=None, database=None):
    d=_db(database)
    opname=d.fetchone("SELECT status FROM stock_opname WHERE id=%s",(opname_id,))
    barang=d.fetchone("SELECT stok FROM barang WHERE id=%s",(barang_id,))
    if not opname or opname['status']!='draft': raise PhoneStoreError("Opname tidak ditemukan atau sudah ditutup.")
    if not barang: raise PhoneStoreError("Barang tidak ditemukan.")
    if int(stok_fisik)<0: raise PhoneStoreError("Stok fisik tidak boleh negatif.")
    d.execute("INSERT INTO stock_opname_detail (opname_id,barang_id,stok_sistem,stok_fisik,selisih,imei,catatan) VALUES (%s,%s,%s,%s,%s,%s,%s)",
              (opname_id,barang_id,int(barang['stok'] or 0),int(stok_fisik),int(stok_fisik)-int(barang['stok'] or 0),imei,catatan))
    return True


def close_stock_opname(opname_id, database=None, operator=None):
    d=_db(database)
    opname=d.fetchone("SELECT status FROM stock_opname WHERE id=%s",(opname_id,))
    if not opname or opname['status']!='draft': raise PhoneStoreError("Opname tidak ditemukan atau sudah ditutup.")
    details=d.fetchall("SELECT * FROM stock_opname_detail WHERE opname_id=%s",(opname_id,))
    if not details: raise PhoneStoreError("Opname belum memiliki hasil hitung.")
    with d.transaction():
        for row in details:
            old=int(row['stok_sistem']); new=int(row['stok_fisik']); delta=new-old
            if delta:
                d.execute("UPDATE barang SET stok=%s WHERE id=%s",(new,row['barang_id']),commit=False)
                d.execute("INSERT INTO stok_history (barang_id,tipe,qty,stok_awal,stok_akhir,referensi,keterangan) VALUES (%s,'adjustment',%s,%s,%s,%s,'Penyesuaian stock opname')",
                          (row['barang_id'],delta,old,new,"OPNAME-"+str(opname_id)),commit=False)
        d.execute("UPDATE stock_opname SET status='closed',closed_at=CURRENT_TIMESTAMP WHERE id=%s",(opname_id,),commit=False)
        _queue_sync(d,"stock_opname",opname_id,"update",{"status":"closed"})
        d.execute("INSERT INTO audit_log (username,aksi,modul,referensi,detail) VALUES (%s,'close','stock_opname',%s,%s)",
                  (_operator(operator),str(opname_id),"Stock opname ditutup"),commit=False)
    return True


def create_warranty_claim(no_klaim, imei, keluhan, jenis='toko', supplier_id=None,
                          database=None, operator=None):
    d=_db(database)
    unit=d.fetchone("SELECT id,status,garansi_sampai FROM imei WHERE imei=%s",(imei,))
    if not unit: raise PhoneStoreError("IMEI tidak ditemukan.")
    if not keluhan or not str(keluhan).strip(): raise PhoneStoreError("Keluhan wajib diisi.")
    with d.transaction():
        d.execute("INSERT INTO warranty_claim (no_klaim,imei_id,jenis,keluhan,status_sebelum,supplier_id,operator) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                  (no_klaim,unit['id'],jenis,keluhan,unit['status'],supplier_id,_operator(operator)),commit=False)
        claim_id=d.lastrowid
        d.execute("UPDATE imei SET status='warranty' WHERE id=%s AND status IN ('sold','return','ready')",(unit['id'],),commit=False)
        _queue_sync(d,"warranty_claim",claim_id,"insert",{"no_klaim":no_klaim,"imei":imei,"status":"diajukan"})
    return claim_id


def update_warranty_claim(claim_id, status, hasil=None, biaya=0, database=None, operator=None):
    allowed={'diajukan','dikirim_supplier','diproses','selesai_diperbaiki','ditukar','ditolak','ditutup'}
    if status not in allowed: raise PhoneStoreError("Status klaim garansi tidak valid.")
    d=_db(database)
    claim=d.fetchone("SELECT * FROM warranty_claim WHERE id=%s",(claim_id,))
    if not claim: raise PhoneStoreError("Klaim garansi tidak ditemukan.")
    with d.transaction():
        d.execute("""UPDATE warranty_claim SET status=%s,hasil=%s,biaya=%s,
            tanggal_kirim=CASE WHEN %s='dikirim_supplier' THEN CURRENT_TIMESTAMP ELSE tanggal_kirim END,
            tanggal_selesai=CASE WHEN %s IN ('selesai_diperbaiki','ditukar','ditolak','ditutup') THEN CURRENT_TIMESTAMP ELSE tanggal_selesai END WHERE id=%s""",
            (status,hasil,float(biaya),status,status,claim_id),commit=False)
        if status in ('selesai_diperbaiki','ditukar','ditolak','ditutup'):
            unit=d.fetchone("SELECT imei_id,status_sebelum FROM warranty_claim WHERE id=%s",(claim_id,))
            if unit:
                restore_status=unit.get('status_sebelum') or 'sold'
                d.execute("UPDATE imei SET status=%s WHERE id=%s AND status='warranty'",(restore_status,unit['imei_id']),commit=False)
        _queue_sync(d,"warranty_claim",claim_id,"update",{"status":status,"hasil":hasil})
    return True


def _queue_sync(d, entity, entity_id, operation, payload):
    """Antrean lokal untuk adapter sinkronisasi server/Android tahap mendatang."""
    d.execute("INSERT INTO sync_outbox (entity,entity_id,operation,payload,status) VALUES (%s,%s,%s,%s,'pending')",
              (entity,str(entity_id),operation,json.dumps(payload,ensure_ascii=False,default=str)),commit=False)


def pending_sync_events(limit=100, database=None):
    return _db(database).fetchall("SELECT * FROM sync_outbox WHERE status='pending' ORDER BY id LIMIT %s",(int(limit),))


def mark_sync_event(event_id, success, error=None, database=None):
    d=_db(database)
    if success:
        d.execute("UPDATE sync_outbox SET status='synced',synced_at=CURRENT_TIMESTAMP,error=NULL WHERE id=%s",(event_id,))
    else:
        d.execute("UPDATE sync_outbox SET status='failed',error=%s WHERE id=%s",(str(error or 'Unknown error'),event_id))
