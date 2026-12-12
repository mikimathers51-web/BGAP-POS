"""Pencatatan biaya operasional dan mutasi kas secara atomik."""
from src.database import db
from src import session

class ExpenseService:
    @staticmethod
    def create(category, description, amount, cash_id, method='tunai', reference=''):
        amount = float(amount)
        category = (category or '').strip()
        description = (description or '').strip()
        if not category:
            raise ValueError('Kategori biaya wajib diisi.')
        if not description:
            raise ValueError('Keterangan biaya wajib diisi.')
        if amount <= 0:
            raise ValueError('Jumlah biaya harus lebih dari nol.')
        if cash_id is None:
            raise ValueError('Pilih akun kas/bank.')
        with db.transaction():
            cash = db.fetchone('SELECT id FROM kas WHERE id=%s', (cash_id,))
            if not cash:
                raise ValueError('Akun kas/bank tidak ditemukan.')
            db.execute('''INSERT INTO biaya_operasional
                (kategori,keterangan,jumlah,kas_id,metode,referensi,operator)
                VALUES (%s,%s,%s,%s,%s,%s)''',
                (category, description, amount, cash_id, method, reference, session.get_username()))
            expense_id = db.lastrowid
            db.execute('UPDATE kas SET saldo=saldo-%s WHERE id=%s', (amount, cash_id))
            db.execute('''INSERT INTO kas_mutasi
                (kas_id,tipe,jumlah,referensi,keterangan,operator)
                VALUES (%s,'keluar',%s,%s,%s,%s)''',
                (cash_id, amount, reference or f'BIAYA-{expense_id}', f'Biaya operasional: {category} - {description}', session.get_username()))
            db.execute('''INSERT INTO audit_log (username,aksi,modul,referensi,detail)
                VALUES (%s,'tambah','biaya_operasional',%s,%s)''',
                (session.get_username(), reference or str(expense_id), f'{category}: {amount:.2f}'))
        return expense_id

    @staticmethod
    def list_between(start_date, end_date):
        return db.fetchall('''SELECT b.id,b.tanggal,b.kategori,b.keterangan,b.jumlah,b.metode,
            b.referensi,k.nama AS akun,b.operator
            FROM biaya_operasional b LEFT JOIN kas k ON k.id=b.kas_id
            WHERE date(b.tanggal) BETWEEN %s AND %s ORDER BY b.id DESC''', (start_date,end_date))

    @staticmethod
    def total_between(start_date, end_date):
        row = db.fetchone('''SELECT COALESCE(SUM(jumlah),0) AS total FROM biaya_operasional
            WHERE date(tanggal) BETWEEN %s AND %s''', (start_date,end_date))
        return float((row or {}).get('total') or 0)
