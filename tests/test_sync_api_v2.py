import sqlite3
import unittest
from contextlib import contextmanager

try:
    from flask import Flask
    FLASK_AVAILABLE = True
except Exception:
    FLASK_AVAILABLE = False

from src.security import hash_password
if FLASK_AVAILABLE:
    from src.sync_api_v2 import register_v2_routes


class MemoryDatabase:
    engine = "sqlite"

    def __init__(self):
        self.connection = sqlite3.connect(":memory:")
        self.connection.row_factory = sqlite3.Row
        self.cursor = self.connection.cursor()
        self._in_transaction = False
        schema = [
            "CREATE TABLE kasir (id INTEGER PRIMARY KEY, username TEXT, password TEXT, nama TEXT, level TEXT, aktif TEXT)",
            "CREATE TABLE sync_device (id INTEGER PRIMARY KEY AUTOINCREMENT, device_uuid TEXT UNIQUE, device_name TEXT, platform TEXT, last_seen TEXT, active TEXT)",
            "CREATE TABLE barang (id INTEGER PRIMARY KEY, kode TEXT, nama TEXT, stok INTEGER, harga_beli REAL DEFAULT 0, harga_jual REAL, is_serial TEXT, updated_at TEXT)",
            "CREATE TABLE supplier (id INTEGER PRIMARY KEY, kode TEXT, nama TEXT, alamat TEXT, telepon TEXT, saldo_hutang REAL DEFAULT 0)",
            "CREATE TABLE imei (id INTEGER PRIMARY KEY, barang_id INTEGER, imei TEXT, imei2 TEXT, serial_number TEXT, status TEXT, penjualan_id INTEGER, pembelian_id INTEGER, unit_cost REAL DEFAULT 0, supplier_id INTEGER, garansi_mulai TEXT, garansi_sampai TEXT, lokasi TEXT)",
            "CREATE TABLE pelanggan (id INTEGER PRIMARY KEY, kode TEXT, nama TEXT, alamat TEXT, telepon TEXT, saldo_piutang REAL DEFAULT 0)",
            "CREATE TABLE kas (id INTEGER PRIMARY KEY, kode TEXT, nama TEXT, saldo REAL)",
            "CREATE TABLE penjualan (id INTEGER PRIMARY KEY AUTOINCREMENT, no_faktur TEXT UNIQUE, tanggal TEXT DEFAULT CURRENT_TIMESTAMP, pelanggan_id INTEGER, total REAL, diskon REAL, ppn REAL DEFAULT 0, grand_total REAL, tunai REAL, kembali REAL, kas_id INTEGER, operator TEXT)",
            "CREATE TABLE penjualan_detail (id INTEGER PRIMARY KEY AUTOINCREMENT, penjualan_id INTEGER, barang_id INTEGER, qty INTEGER, harga REAL, subtotal REAL)",
            "CREATE TABLE stok_history (id INTEGER PRIMARY KEY AUTOINCREMENT, barang_id INTEGER, tanggal TEXT DEFAULT CURRENT_TIMESTAMP, tipe TEXT, qty INTEGER, stok_awal INTEGER, stok_akhir INTEGER, referensi TEXT, keterangan TEXT)",
            "CREATE TABLE pembelian (id INTEGER PRIMARY KEY AUTOINCREMENT, no_faktur TEXT UNIQUE, tanggal TEXT DEFAULT CURRENT_TIMESTAMP, supplier_id INTEGER, total REAL, diskon REAL, grand_total REAL, pembayaran TEXT, kas_id INTEGER, status TEXT, operator TEXT)",
            "CREATE TABLE pembelian_detail (id INTEGER PRIMARY KEY AUTOINCREMENT, pembelian_id INTEGER, barang_id INTEGER, qty INTEGER, harga REAL, subtotal REAL)",
            "CREATE TABLE kas_mutasi (id INTEGER PRIMARY KEY AUTOINCREMENT, kas_id INTEGER, tipe TEXT, jumlah REAL, referensi TEXT, keterangan TEXT, operator TEXT)",
            "CREATE TABLE biaya_operasional (id INTEGER PRIMARY KEY AUTOINCREMENT, kategori TEXT, keterangan TEXT, jumlah REAL, kas_id INTEGER, metode TEXT, referensi TEXT, operator TEXT)",
            "CREATE TABLE audit_log (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, aksi TEXT, modul TEXT, referensi TEXT, detail TEXT)",
            "CREATE TABLE unit_cost_history (id INTEGER PRIMARY KEY AUTOINCREMENT, imei_id INTEGER, modal REAL, sumber TEXT, referensi TEXT, supplier_id INTEGER, operator TEXT)",
            "CREATE TABLE sync_outbox (id INTEGER PRIMARY KEY AUTOINCREMENT, entity TEXT, entity_id TEXT, operation TEXT, payload TEXT, status TEXT DEFAULT 'pending', created_at TEXT DEFAULT CURRENT_TIMESTAMP)",
        ]
        for sql in schema:
            self.cursor.execute(sql)
        self.connection.commit()

    def _sql(self, sql):
        return sql.replace("%s", "?")

    def execute(self, sql, params=None, commit=True):
        self.cursor.execute(self._sql(sql), params or ())
        if commit and not self._in_transaction:
            self.connection.commit()
        return self.cursor

    def fetchone(self, sql, params=None):
        row = self.cursor.execute(self._sql(sql), params or ()).fetchone()
        return dict(row) if row else None

    def fetchall(self, sql, params=None):
        return [dict(r) for r in self.cursor.execute(self._sql(sql), params or ()).fetchall()]

    @property
    def lastrowid(self):
        return self.cursor.lastrowid

    @property
    def rowcount(self):
        return self.cursor.rowcount

    @contextmanager
    def transaction(self):
        self.connection.execute("BEGIN")
        self._in_transaction = True
        try:
            yield self
            self.connection.commit()
        except Exception:
            self.connection.rollback()
            raise
        finally:
            self._in_transaction = False


@unittest.skipUnless(FLASK_AVAILABLE, "Flask tersedia pada dependency GitHub Actions")
class SyncApiV2Tests(unittest.TestCase):
    def setUp(self):
        self.db = MemoryDatabase()
        self.db.execute("INSERT INTO kasir (id,username,password,nama,level,aktif) VALUES (1,'admin',%s,'Admin','admin','Y')", (hash_password("secret123"),))
        self.db.execute("INSERT INTO barang (id,kode,nama,stok,harga_jual,is_serial,updated_at) VALUES (1,'HP01','HP Test',2,1500000,'Y',CURRENT_TIMESTAMP)")
        self.db.execute("INSERT INTO imei (id,barang_id,imei,imei2,serial_number,status) VALUES (1,1,'111222333444555','999888777666555','SERIAL-1','ready')")
        self.db.execute("INSERT INTO kas (id,kode,nama,saldo) VALUES (1,'KAS1','Kas Utama',10000000)")
        self.db.execute("INSERT INTO supplier (id,kode,nama,saldo_hutang) VALUES (1,'SUP1','Supplier Test',0)")
        self.db.execute("INSERT INTO barang (id,kode,nama,stok,harga_beli,harga_jual,is_serial,updated_at) VALUES (2,'AKS01','Aksesoris Test',5,10000,20000,'N',CURRENT_TIMESTAMP)")
        self.app = Flask(__name__)
        register_v2_routes(self.app, self.db)
        self.client = self.app.test_client()
        login = self.client.post('/api/v2/auth/login', json={"username":"admin","password":"secret123"}, headers={"X-BGAP-Device":"device-test-01"})
        self.assertEqual(login.status_code, 200)
        self.token = login.get_json()["token"]
        self.headers = {"Authorization":"Bearer "+self.token,"X-BGAP-Device":"device-test-01","Idempotency-Key":"sale-unique-001"}

    def test_sale_is_atomic_and_idempotent(self):
        body = {"items":[{"barang_id":1,"qty":1,"harga":1500000,"imei":"111222333444555"}],"kas_id":1,"tunai":1500000}
        first = self.client.post('/api/v2/sales', json=body, headers=self.headers)
        self.assertEqual(first.status_code, 201, first.get_json())
        second = self.client.post('/api/v2/sales', json=body, headers=self.headers)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.get_json()["sale_id"], second.get_json()["sale_id"])
        self.assertEqual(self.db.fetchone("SELECT stok FROM barang WHERE id=1")["stok"], 1)
        self.assertEqual(self.db.fetchone("SELECT status FROM imei WHERE id=1")["status"], "sold")
        self.assertEqual(self.db.fetchone("SELECT saldo FROM kas WHERE id=1")["saldo"], 11500000)

    def test_purchase_is_atomic_and_idempotent(self):
        headers = dict(self.headers)
        headers["Idempotency-Key"] = "purchase-unique-001"
        body = {"supplier_id":1,"items":[{"barang_id":2,"qty":3,"harga":9000}],"dibayar":10000,"kas_id":1}
        first = self.client.post('/api/v2/purchases', json=body, headers=headers)
        self.assertEqual(first.status_code, 201, first.get_json())
        second = self.client.post('/api/v2/purchases', json=body, headers=headers)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(self.db.fetchone("SELECT stok FROM barang WHERE id=2")["stok"], 8)
        self.assertEqual(self.db.fetchone("SELECT saldo FROM kas WHERE id=1")["saldo"], 9990000)
        self.assertEqual(self.db.fetchone("SELECT saldo_hutang FROM supplier WHERE id=1")["saldo_hutang"], 17000)

    def test_expense_is_atomic_and_idempotent(self):
        headers = dict(self.headers)
        headers["Idempotency-Key"] = "expense-unique-001"
        body = {"kategori":"Operasional","keterangan":"Biaya listrik","jumlah":25000,"kas_id":1}
        first = self.client.post('/api/v2/expenses', json=body, headers=headers)
        self.assertEqual(first.status_code, 201, first.get_json())
        second = self.client.post('/api/v2/expenses', json=body, headers=headers)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(self.db.fetchone("SELECT saldo FROM kas WHERE id=1")["saldo"], 9975000)
        self.assertEqual(self.db.fetchone("SELECT COUNT(*) AS n FROM biaya_operasional")["n"], 1)

    def test_device_ack_is_persisted(self):
        response = self.client.post('/api/v2/sync/ack', json={"event_id":9}, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        duplicate = self.client.post('/api/v2/sync/ack', json={"event_id":9}, headers=self.headers)
        self.assertTrue(duplicate.get_json()["duplicate"])
        self.assertEqual(self.db.fetchone("SELECT COUNT(*) AS n FROM api_device_ack")["n"], 1)


if __name__ == "__main__":
    unittest.main()
