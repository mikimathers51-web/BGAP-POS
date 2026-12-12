"""Ledger pembayaran hutang/piutang BGAP POS v6."""
from src.database import db
from src import session

class AccountingService:
    @staticmethod
    def bayar_hutang(supplier_id, jumlah, kas_id, metode="tunai", referensi="", catatan=""):
        jumlah = float(jumlah)
        if jumlah <= 0: raise ValueError("Jumlah pembayaran harus lebih dari nol.")
        with db.transaction():
            supplier = db.fetchone("SELECT saldo_hutang FROM supplier WHERE id=%s", (supplier_id,))
            if not supplier: raise ValueError("Supplier tidak ditemukan.")
            saldo = float(supplier.get("saldo_hutang") or 0)
            if jumlah > saldo + 0.0001: raise ValueError("Pembayaran melebihi sisa hutang.")
            db.execute("UPDATE supplier SET saldo_hutang=saldo_hutang-%s WHERE id=%s", (jumlah, supplier_id))
            db.execute("INSERT INTO pembayaran_hutang (supplier_id,jumlah,kas_id,metode,referensi,catatan,operator) VALUES (%s,%s,%s,%s,%s,%s,%s)", (supplier_id,jumlah,kas_id,metode,referensi,catatan,session.get_username()))
            if kas_id:
                db.execute("UPDATE kas SET saldo=saldo-%s WHERE id=%s", (jumlah,kas_id))
                db.execute("INSERT INTO kas_mutasi (kas_id,tipe,jumlah,referensi,keterangan,operator) VALUES (%s,'keluar',%s,%s,%s,%s)", (kas_id,jumlah,referensi,"Pembayaran hutang supplier",session.get_username()))
            db.execute("INSERT INTO audit_log (username,aksi,modul,referensi,detail) VALUES (%s,'pembayaran','hutang',%s,%s)", (session.get_username(),referensi,str(jumlah)))

    @staticmethod
    def terima_piutang(pelanggan_id, jumlah, kas_id, metode="tunai", referensi="", catatan=""):
        jumlah = float(jumlah)
        if jumlah <= 0: raise ValueError("Jumlah pembayaran harus lebih dari nol.")
        with db.transaction():
            pelanggan = db.fetchone("SELECT saldo_piutang FROM pelanggan WHERE id=%s", (pelanggan_id,))
            if not pelanggan: raise ValueError("Pelanggan tidak ditemukan.")
            saldo = float(pelanggan.get("saldo_piutang") or 0)
            if jumlah > saldo + 0.0001: raise ValueError("Pembayaran melebihi sisa piutang.")
            db.execute("UPDATE pelanggan SET saldo_piutang=saldo_piutang-%s WHERE id=%s", (jumlah,pelanggan_id))
            db.execute("INSERT INTO pembayaran_piutang (pelanggan_id,jumlah,kas_id,metode,referensi,catatan,operator) VALUES (%s,%s,%s,%s,%s,%s,%s)", (pelanggan_id,jumlah,kas_id,metode,referensi,catatan,session.get_username()))
            if kas_id:
                db.execute("UPDATE kas SET saldo=saldo+%s WHERE id=%s", (jumlah,kas_id))
                db.execute("INSERT INTO kas_mutasi (kas_id,tipe,jumlah,referensi,keterangan,operator) VALUES (%s,'masuk',%s,%s,%s,%s)", (kas_id,jumlah,referensi,"Penerimaan piutang pelanggan",session.get_username()))
            db.execute("INSERT INTO audit_log (username,aksi,modul,referensi,detail) VALUES (%s,'penerimaan','piutang',%s,%s)", (session.get_username(),referensi,str(jumlah)))
