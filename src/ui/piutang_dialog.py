"""Manajemen hutang/piutang dengan pencatatan ledger dan mutasi kas atomik."""
from PyQt5.QtWidgets import *
from PyQt5.QtCore import Qt
from src.database import db
from src.accounting_service import AccountingService


class HutangPiutangDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Hutang & Piutang")
        self.setMinimumSize(900, 560)
        root = QVBoxLayout(self)
        self.tabs = QTabWidget()
        root.addWidget(self.tabs)
        self.tabs.addTab(self._build_tab("hutang"), "Hutang Supplier")
        self.tabs.addTab(self._build_tab("piutang"), "Piutang Pelanggan")
        close = QPushButton("Tutup")
        close.clicked.connect(self.accept)
        root.addWidget(close)

    def _build_tab(self, mode):
        w = QWidget(); layout = QVBoxLayout(w)
        table = QTableWidget(); table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setColumnCount(5)
        table.setHorizontalHeaderLabels(["ID", "Kode", "Nama", "Telepon", "Saldo"])
        table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        setattr(self, f"tbl_{mode}", table); layout.addWidget(table)
        form = QGridLayout()
        amount = QLineEdit(); amount.setPlaceholderText("Jumlah pembayaran")
        method = QComboBox(); method.addItems(["tunai", "transfer", "qris", "debit"])
        cash = QComboBox()
        for r in db.fetchall("SELECT id,nama FROM kas ORDER BY nama"):
            cash.addItem(r["nama"], r["id"])
        ref = QLineEdit(); ref.setPlaceholderText("Nomor referensi (opsional)")
        note = QLineEdit(); note.setPlaceholderText("Catatan (opsional)")
        form.addWidget(QLabel("Jumlah"),0,0); form.addWidget(amount,0,1)
        form.addWidget(QLabel("Metode"),0,2); form.addWidget(method,0,3)
        form.addWidget(QLabel("Kas"),1,0); form.addWidget(cash,1,1)
        form.addWidget(QLabel("Referensi"),1,2); form.addWidget(ref,1,3)
        form.addWidget(QLabel("Catatan"),2,0); form.addWidget(note,2,1,1,3)
        layout.addLayout(form)
        btnrow = QHBoxLayout()
        pay = QPushButton("Bayar Hutang" if mode == "hutang" else "Terima Piutang")
        pay.setStyleSheet("background:#27ae60;color:white;padding:8px")
        refresh = QPushButton("Refresh")
        history = QPushButton("Riwayat Pembayaran")
        btnrow.addWidget(pay); btnrow.addWidget(history); btnrow.addWidget(refresh); btnrow.addStretch()
        layout.addLayout(btnrow)
        pay.clicked.connect(lambda: self._pay(mode, amount, method, cash, ref, note))
        refresh.clicked.connect(lambda: self._load(mode))
        history.clicked.connect(lambda: self._history(mode))
        self._load(mode)
        return w

    def _load(self, mode):
        table = getattr(self, f"tbl_{mode}")
        if mode == "hutang":
            rows = db.fetchall("SELECT id,kode,nama,telepon,saldo_hutang saldo FROM supplier ORDER BY saldo_hutang DESC,nama")
        else:
            rows = db.fetchall("SELECT id,kode,nama,telepon,saldo_piutang saldo FROM pelanggan ORDER BY saldo_piutang DESC,nama")
        table.setRowCount(len(rows)); setattr(self, f"_{mode}_ids", [])
        for i,r in enumerate(rows):
            getattr(self, f"_{mode}_ids").append(r["id"])
            for j,val in enumerate([r["id"],r.get("kode"),r.get("nama"),r.get("telepon"),f"Rp {float(r.get('saldo') or 0):,.0f}"]):
                table.setItem(i,j,QTableWidgetItem(str(val or "")))

    def _pay(self, mode, amount, method, cash, ref, note):
        table = getattr(self, f"tbl_{mode}"); row = table.currentRow()
        if row < 0:
            QMessageBox.information(self,"Pembayaran","Pilih data terlebih dahulu."); return
        try: value = float(amount.text().replace(",", "").replace("Rp", "").strip())
        except ValueError:
            QMessageBox.warning(self,"Pembayaran","Jumlah tidak valid."); return
        if value <= 0 or cash.currentData() is None:
            QMessageBox.warning(self,"Pembayaran","Jumlah harus lebih dari nol dan akun kas harus tersedia."); return
        entity_id = getattr(self,f"_{mode}_ids")[row]
        try:
            if mode == "hutang":
                AccountingService.bayar_hutang(entity_id,value,cash.currentData(),method.currentText(),ref.text().strip(),note.text().strip())
            else:
                AccountingService.terima_piutang(entity_id,value,cash.currentData(),method.currentText(),ref.text().strip(),note.text().strip())
            QMessageBox.information(self,"Berhasil","Pembayaran berhasil disimpan beserta riwayat dan mutasi kas.")
            amount.clear(); ref.clear(); note.clear(); self._load(mode)
        except Exception as e:
            QMessageBox.critical(self,"Gagal menyimpan",str(e))

    def _history(self, mode):
        table_name = "pembayaran_hutang" if mode == "hutang" else "pembayaran_piutang"
        name_col = "supplier_id" if mode == "hutang" else "pelanggan_id"
        master = "supplier" if mode == "hutang" else "pelanggan"
        rows = db.fetchall(f"SELECT p.tanggal,m.nama,p.jumlah,p.metode,p.referensi,p.operator FROM {table_name} p LEFT JOIN {master} m ON m.id=p.{name_col} ORDER BY p.id DESC LIMIT 300")
        dlg=QDialog(self); dlg.setWindowTitle("Riwayat Pembayaran"); dlg.resize(850,420); lay=QVBoxLayout(dlg)
        t=QTableWidget(len(rows),6); t.setHorizontalHeaderLabels(["Tanggal","Nama","Jumlah","Metode","Referensi","Operator"]); t.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch)
        for i,r in enumerate(rows):
            vals=[r.get("tanggal"),r.get("nama"),f"Rp {float(r.get('jumlah') or 0):,.0f}",r.get("metode"),r.get("referensi"),r.get("operator")]
            for j,v in enumerate(vals): t.setItem(i,j,QTableWidgetItem(str(v or "")))
        lay.addWidget(t); b=QPushButton("Tutup"); b.clicked.connect(dlg.accept); lay.addWidget(b); dlg.exec_()
