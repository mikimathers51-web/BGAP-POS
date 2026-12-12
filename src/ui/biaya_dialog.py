from PyQt5.QtWidgets import *
from PyQt5.QtCore import Qt, QDate
from src.database import db
from src.expense_service import ExpenseService

class BiayaOperasionalDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Biaya Operasional')
        self.resize(980, 580)
        root=QVBoxLayout(self)
        form=QGridLayout()
        self.category=QComboBox(); self.category.setEditable(True)
        self.category.addItems(['Sewa tempat','Listrik','Internet','Gaji','Transportasi','Perlengkapan toko','Konsumsi','Promosi','Perawatan','Lain-lain'])
        self.description=QLineEdit(); self.description.setPlaceholderText('Contoh: pembayaran listrik bulan ini')
        self.amount=QLineEdit(); self.amount.setPlaceholderText('Jumlah rupiah')
        self.cash=QComboBox()
        for row in db.fetchall('SELECT id,nama FROM kas ORDER BY nama'):
            self.cash.addItem(row['nama'],row['id'])
        self.method=QComboBox(); self.method.addItems(['tunai','transfer','qris','debit'])
        self.reference=QLineEdit(); self.reference.setPlaceholderText('Nomor bukti/referensi (opsional)')
        form.addWidget(QLabel('Kategori'),0,0); form.addWidget(self.category,0,1)
        form.addWidget(QLabel('Keterangan'),0,2); form.addWidget(self.description,0,3)
        form.addWidget(QLabel('Jumlah'),1,0); form.addWidget(self.amount,1,1)
        form.addWidget(QLabel('Dibayar dari'),1,2); form.addWidget(self.cash,1,3)
        form.addWidget(QLabel('Metode'),2,0); form.addWidget(self.method,2,1)
        form.addWidget(QLabel('Referensi'),2,2); form.addWidget(self.reference,2,3)
        root.addLayout(form)
        row=QHBoxLayout(); save=QPushButton('Simpan Biaya'); save.clicked.connect(self.save)
        refresh=QPushButton('Muat Ulang'); refresh.clicked.connect(self.load)
        row.addWidget(save); row.addWidget(refresh); row.addStretch(); root.addLayout(row)
        filters=QHBoxLayout(); self.start=QDateEdit(QDate.currentDate().addDays(-30)); self.start.setCalendarPopup(True)
        self.end=QDateEdit(QDate.currentDate()); self.end.setCalendarPopup(True)
        show=QPushButton('Tampilkan Periode'); show.clicked.connect(self.load)
        self.total=QLabel('Total biaya: Rp 0')
        filters.addWidget(QLabel('Dari')); filters.addWidget(self.start); filters.addWidget(QLabel('Sampai')); filters.addWidget(self.end); filters.addWidget(show); filters.addWidget(self.total); filters.addStretch(); root.addLayout(filters)
        self.table=QTableWidget(); self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels(['Tanggal','Kategori','Keterangan','Jumlah','Akun','Metode','Referensi','Operator'])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers); self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(2,QHeaderView.Stretch); root.addWidget(self.table)
        close=QPushButton('Tutup'); close.clicked.connect(self.accept); root.addWidget(close)
        self.load()
    def load(self):
        a=self.start.date().toString('yyyy-MM-dd'); b=self.end.date().toString('yyyy-MM-dd')
        rows=ExpenseService.list_between(a,b); self.table.setRowCount(len(rows))
        for i,r in enumerate(rows):
            vals=[r.get('tanggal'),r.get('kategori'),r.get('keterangan'),f"Rp {float(r.get('jumlah') or 0):,.0f}",r.get('akun'),r.get('metode'),r.get('referensi'),r.get('operator')]
            for j,v in enumerate(vals): self.table.setItem(i,j,QTableWidgetItem(str(v or '-')))
        self.total.setText(f'Total biaya: Rp {ExpenseService.total_between(a,b):,.0f}')
    def save(self):
        try:
            value=float(self.amount.text().replace('.','').replace(',','.').replace('Rp','').strip())
            ExpenseService.create(self.category.currentText(),self.description.text(),value,self.cash.currentData(),self.method.currentText(),self.reference.text().strip())
            QMessageBox.information(self,'Berhasil','Biaya tersimpan dan saldo kas telah diperbarui.')
            self.amount.clear(); self.description.clear(); self.reference.clear(); self.load()
        except Exception as e: QMessageBox.warning(self,'Tidak dapat menyimpan',str(e))
