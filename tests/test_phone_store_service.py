import os
import sqlite3
import tempfile
import unittest

from src.database import Database
from src.phone_store_service import (
    register_phone_unit, record_unit_cost, unit_cost_history, profit_per_phone,
    create_purchase_order, set_purchase_order_status, receive_purchase_order,
    start_stock_opname, add_stock_opname_count, close_stock_opname,
    create_warranty_claim, update_warranty_claim, pending_sync_events,
)


class PhoneStoreServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.database = Database.__new__(Database)
        self.database.engine = 'sqlite'
        self.database._placeholder = '?'
        self.database._in_transaction = False
        self.database.connection = sqlite3.connect(os.path.join(self.tmp.name, 'test.db'))
        self.database.connection.row_factory = sqlite3.Row
        self.database.cursor = self.database.connection.cursor()
        self.database.cursor.execute('PRAGMA foreign_keys=ON')
        self.database._init_schema_sqlite()
        self.database._migrate()
        self.database._init_v6_tables()
        self.database._init_v65_tables()
        self.database.execute("INSERT INTO supplier (kode,nama) VALUES ('S1','Supplier Test')")
        self.supplier_id = self.database.lastrowid
        self.database.execute("INSERT INTO barang (kode,nama,kategori,is_serial,stok,garansi_bulan) VALUES ('HP1','Test Phone','HP','Y',0,12)")
        self.barang_id = self.database.lastrowid

    def tearDown(self):
        self.database.close()
        self.tmp.cleanup()

    def test_unit_registration_cost_history_and_profit(self):
        unit_id = register_phone_unit(self.barang_id, '123456789012345', 1500000,
                                      database=self.database, warranty_months=12)
        self.assertGreater(unit_id, 0)
        record_unit_cost('123456789012345', 1550000, database=self.database)
        hist = unit_cost_history('123456789012345', self.database)
        self.assertEqual(len(hist), 2)
        self.database.execute("UPDATE imei SET status='sold',harga_jual=1800000,tgl_jual=CURRENT_TIMESTAMP WHERE id=%s", (unit_id,))
        report = profit_per_phone(database=self.database)
        self.assertEqual(len(report['rows']), 1)
        self.assertEqual(report['total_laba'], 250000)

    def test_purchase_order_receipt_and_imei(self):
        po_id = create_purchase_order('PO-001', self.supplier_id,
            [{'barang_id': self.barang_id, 'qty': 1, 'harga': 1400000}], database=self.database)
        self.assertEqual(set_purchase_order_status(po_id, 'approved', self.database), True)
        detail = self.database.fetchone('SELECT id FROM purchase_order_detail WHERE po_id=%s', (po_id,))
        status = receive_purchase_order(po_id, [{'detail_id': detail['id'], 'qty': 1,
            'units': [{'imei': '222222222222222'}]}], self.database)
        self.assertEqual(status, 'received')
        self.assertEqual(self.database.fetchone("SELECT stok FROM barang WHERE id=%s", (self.barang_id,))['stok'], 1)

    def test_stock_opname_adjusts_stock(self):
        self.database.execute("UPDATE barang SET stok=3 WHERE id=%s", (self.barang_id,))
        opname_id = start_stock_opname('OP-001', database=self.database)
        add_stock_opname_count(opname_id, self.barang_id, 2, database=self.database)
        close_stock_opname(opname_id, self.database)
        self.assertEqual(self.database.fetchone("SELECT stok FROM barang WHERE id=%s", (self.barang_id,))['stok'], 2)

    def test_warranty_claim_and_sync_outbox(self):
        unit_id = register_phone_unit(self.barang_id, '333333333333333', 1000000, database=self.database)
        self.database.execute("UPDATE imei SET status='sold' WHERE id=%s", (unit_id,))
        claim_id = create_warranty_claim('WG-001', '333333333333333', 'Layar bermasalah', database=self.database)
        self.assertEqual(self.database.fetchone('SELECT status FROM imei WHERE id=%s', (unit_id,))['status'], 'warranty')
        update_warranty_claim(claim_id, 'selesai_diperbaiki', 'LCD diganti', database=self.database)
        self.assertEqual(self.database.fetchone('SELECT status FROM imei WHERE id=%s', (unit_id,))['status'], 'sold')
        self.assertGreater(len(pending_sync_events(database=self.database)), 0)


if __name__ == '__main__':
    unittest.main()
