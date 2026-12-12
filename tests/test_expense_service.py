import unittest
from contextlib import contextmanager
from unittest.mock import patch

from src import expense_service

class FakeDB:
    def __init__(self):
        self.calls=[]
        self.lastrowid=17
        self.rolled_back=False
    @contextmanager
    def transaction(self):
        try:
            yield self
        except Exception:
            self.rolled_back=True
            raise
    def fetchone(self, query, params=None):
        return {'id': params[0]} if params and params[0] == 3 else None
    def execute(self, query, params=None):
        self.calls.append((query,params))

class ExpenseServiceTests(unittest.TestCase):
    def test_create_records_expense_cash_out_and_audit(self):
        fake=FakeDB()
        with patch.object(expense_service, 'db', fake), patch.object(expense_service.session, 'get_username', return_value='tester'):
            result=expense_service.ExpenseService.create('Listrik','Tagihan Desember',125000,3,'transfer','INV-01')
        self.assertEqual(result,17)
        self.assertEqual(len(fake.calls),4)
        self.assertIn('UPDATE kas SET saldo=saldo-%s',fake.calls[1][0])
        self.assertIn("'keluar'",fake.calls[2][0])
        self.assertIn('audit_log',fake.calls[3][0])
    def test_rejects_non_positive_amount(self):
        fake=FakeDB()
        with patch.object(expense_service, 'db', fake):
            with self.assertRaises(ValueError):
                expense_service.ExpenseService.create('Listrik','Tagihan',0,3)
        self.assertEqual(fake.calls,[])
    def test_rejects_unknown_cash_account(self):
        fake=FakeDB()
        with patch.object(expense_service, 'db', fake):
            with self.assertRaises(ValueError):
                expense_service.ExpenseService.create('Listrik','Tagihan',100,99)
        self.assertEqual(fake.calls,[])

if __name__ == '__main__':
    unittest.main()
