import unittest
from unittest.mock import patch
from src import finance_service

class FinanceServiceTests(unittest.TestCase):
    @patch.object(finance_service.db, 'fetchone')
    def test_net_profit_subtracts_returns_and_expenses(self, fetchone):
        fetchone.side_effect = [
            {'penjualan': 10000000, 'hpp': 7000000},
            {'penjualan': 1000000, 'hpp': 700000},
            {'total': 500000},
        ]
        result = finance_service.laba_bersih('2026-12-01', '2026-12-31')
        self.assertEqual(result['penjualan_bersih'], 9000000)
        self.assertEqual(result['hpp_bersih'], 6300000)
        self.assertEqual(result['laba_kotor'], 2700000)
        self.assertEqual(result['biaya_operasional'], 500000)
        self.assertEqual(result['laba_bersih'], 2200000)

    @patch.object(finance_service.db, 'fetchall')
    def test_cashflow_totals(self, fetchall):
        fetchall.return_value = [
            {'tipe':'masuk','jumlah':100000,'tanggal':'2026-12-01'},
            {'tipe':'keluar','jumlah':40000,'tanggal':'2026-12-02'},
        ]
        result=finance_service.arus_kas('2026-12-01','2026-12-31')
        self.assertEqual(result['masuk'],100000)
        self.assertEqual(result['keluar'],40000)
        self.assertEqual(result['bersih'],60000)

if __name__ == '__main__': unittest.main()
