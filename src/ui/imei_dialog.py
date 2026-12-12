"""
IMEI / Serial Number dialogs for BGAP POS
- Input saat pembelian (barang serial)
- Pilih saat penjualan
- Tracking / daftar IMEI
"""
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from src.database import db


class ImeiInputDialog(QDialog):
    """Dialog input IMEI saat pembelian barang serial."""

    def __init__(self, parent=None, barang_id=None, barang_nama="", qty=1):
        super().__init__(parent)
        self.barang_id = barang_id
        self.qty = max(1, int(qty))
        self.serials = []

        self.setWindowTitle(f"Input IMEI — {barang_nama}")
        self.setMinimumSize(480, 420)
        self.setModal(True)

        layout = QVBoxLayout(self)

        info = QLabel(
            f"Barang serial membutuhkan <b>{self.qty}</b> IMEI unik.<br>"
            "Scan atau ketik IMEI lalu tekan Enter."
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        self.lbl_progress = QLabel(f"0 / {self.qty}")
        self.lbl_progress.setStyleSheet("font-size: 16px; font-weight: bold;")
        layout.addWidget(self.lbl_progress)

        row = QHBoxLayout()
        self.txt_imei = QLineEdit()
        self.txt_imei.setPlaceholderText("Scan / ketik IMEI di sini...")
        self.txt_imei.returnPressed.connect(self.add_imei)
        row.addWidget(self.txt_imei)

        btn_add = QPushButton("Tambah")
        btn_add.clicked.connect(self.add_imei)
        row.addWidget(btn_add)
        layout.addLayout(row)

        self.list_widget = QListWidget()
        layout.addWidget(self.list_widget)

        btn_row = QHBoxLayout()
        btn_hapus = QPushButton("Hapus terpilih")
        btn_hapus.clicked.connect(self.remove_selected)
        btn_row.addWidget(btn_hapus)
        btn_row.addStretch()

        self.btn_ok = QPushButton("Selesai")
        self.btn_ok.setStyleSheet("background:#27ae60;color:white;padding:8px 16px;")
        self.btn_ok.clicked.connect(self.finish)
        self.btn_ok.setEnabled(False)
        btn_row.addWidget(self.btn_ok)

        btn_batal = QPushButton("Batal")
        btn_batal.clicked.connect(self.reject)
        btn_row.addWidget(btn_batal)
        layout.addLayout(btn_row)

        self.txt_imei.setFocus()

    def add_imei(self):
        imei = self.txt_imei.text().strip().upper()
        self.txt_imei.clear()
        if not imei:
            return

        if len(imei) < 8:
            QMessageBox.warning(self, "IMEI", "IMEI terlalu pendek (minimal 8 karakter).")
            return

        if imei in self.serials:
            QMessageBox.warning(self, "IMEI", f"IMEI {imei} sudah diinput di list ini.")
            return

        # Cek di database
        existing = db.fetchone("SELECT id, status FROM imei WHERE imei = %s", (imei,))
        if existing:
            QMessageBox.warning(
                self, "IMEI",
                f"IMEI {imei} sudah terdaftar di sistem (status: {existing['status']})."
            )
            return

        if len(self.serials) >= self.qty:
            QMessageBox.information(self, "IMEI", f"Sudah cukup {self.qty} IMEI.")
            return

        self.serials.append(imei)
        self.list_widget.addItem(imei)
        self._update_progress()

    def remove_selected(self):
        row = self.list_widget.currentRow()
        if row >= 0:
            self.list_widget.takeItem(row)
            del self.serials[row]
            self._update_progress()

    def _update_progress(self):
        n = len(self.serials)
        self.lbl_progress.setText(f"{n} / {self.qty}")
        self.btn_ok.setEnabled(n == self.qty)

    def finish(self):
        if len(self.serials) != self.qty:
            QMessageBox.warning(self, "IMEI", f"Harus tepat {self.qty} IMEI.")
            return
        self.accept()

    def get_serials(self):
        return list(self.serials)


class ImeiSelectDialog(QDialog):
    """Dialog pilih IMEI tersedia saat penjualan barang serial."""

    def __init__(self, parent=None, barang_id=None, barang_nama="", qty=1):
        super().__init__(parent)
        self.barang_id = barang_id
        self.qty = max(1, int(qty))
        self.selected = []

        self.setWindowTitle(f"Pilih IMEI — {barang_nama}")
        self.setMinimumSize(520, 450)
        self.setModal(True)

        layout = QVBoxLayout(self)

        layout.addWidget(QLabel(
            f"Pilih <b>{self.qty}</b> IMEI yang tersedia (status ready) untuk dijual."
        ))

        self.lbl_progress = QLabel(f"0 / {self.qty} dipilih")
        self.lbl_progress.setStyleSheet("font-size: 15px; font-weight: bold;")
        layout.addWidget(self.lbl_progress)

        # Search
        self.txt_cari = QLineEdit()
        self.txt_cari.setPlaceholderText("Cari IMEI...")
        self.txt_cari.textChanged.connect(self.load_data)
        layout.addWidget(self.txt_cari)

        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["Pilih", "IMEI", "Status"])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        layout.addWidget(self.table)

        btn_row = QHBoxLayout()
        btn_ok = QPushButton("OK")
        btn_ok.setStyleSheet("background:#27ae60;color:white;padding:8px 16px;")
        btn_ok.clicked.connect(self.finish)
        btn_batal = QPushButton("Batal")
        btn_batal.clicked.connect(self.reject)
        btn_row.addStretch()
        btn_row.addWidget(btn_ok)
        btn_row.addWidget(btn_batal)
        layout.addLayout(btn_row)

        self.load_data()

    def load_data(self):
        keyword = self.txt_cari.text().strip()
        if keyword:
            rows = db.fetchall(
                """
                SELECT id, imei, status FROM imei
                WHERE barang_id = %s AND status = 'ready' AND imei LIKE %s
                ORDER BY imei
                """,
                (self.barang_id, f"%{keyword}%"),
            )
        else:
            rows = db.fetchall(
                """
                SELECT id, imei, status FROM imei
                WHERE barang_id = %s AND status = 'ready'
                ORDER BY imei
                """,
                (self.barang_id,),
            )

        self.table.setRowCount(len(rows))
        self._checks = []
        for i, r in enumerate(rows):
            chk = QCheckBox()
            chk.stateChanged.connect(self._on_check)
            self._checks.append((chk, r))
            cell = QWidget()
            hl = QHBoxLayout(cell)
            hl.addWidget(chk)
            hl.setAlignment(Qt.AlignCenter)
            hl.setContentsMargins(0, 0, 0, 0)
            self.table.setCellWidget(i, 0, cell)
            self.table.setItem(i, 1, QTableWidgetItem(r["imei"]))
            self.table.setItem(i, 2, QTableWidgetItem(r["status"]))

        if not rows:
            QMessageBox.warning(
                self, "IMEI",
                "Tidak ada IMEI ready untuk barang ini.\n"
                "Pastikan sudah diinput saat pembelian."
            )

    def _on_check(self):
        n = sum(1 for chk, _ in self._checks if chk.isChecked())
        self.lbl_progress.setText(f"{n} / {self.qty} dipilih")

    def finish(self):
        chosen = [r for chk, r in self._checks if chk.isChecked()]
        if len(chosen) != self.qty:
            QMessageBox.warning(self, "IMEI", f"Harus pilih tepat {self.qty} IMEI.")
            return
        self.selected = chosen
        self.accept()

    def get_selected(self):
        """Return list of dict {id, imei, status}"""
        return list(self.selected)


class ImeiTrackingDialog(QDialog):
    """Halaman tracking semua IMEI."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tracking IMEI / Serial Number")
        self.setMinimumSize(900, 550)
        self.setModal(True)

        layout = QVBoxLayout(self)

        # Filter bar
        filter_row = QHBoxLayout()
        self.txt_cari = QLineEdit()
        self.txt_cari.setPlaceholderText("Cari IMEI / kode barang / nama...")
        self.txt_cari.textChanged.connect(self.load_data)
        filter_row.addWidget(self.txt_cari)

        self.cmb_status = QComboBox()
        self.cmb_status.addItems(["Semua Status", "ready", "sold", "return"])
        self.cmb_status.currentTextChanged.connect(self.load_data)
        filter_row.addWidget(self.cmb_status)

        btn_refresh = QPushButton("Refresh")
        btn_refresh.clicked.connect(self.load_data)
        filter_row.addWidget(btn_refresh)
        layout.addLayout(filter_row)

        # Stats
        self.lbl_stats = QLabel("")
        layout.addWidget(self.lbl_stats)

        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(
            ["IMEI", "Kode Barang", "Nama Barang", "Status", "Tgl Input", "Keterangan"]
        )
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        layout.addWidget(self.table)

        # Actions
        act = QHBoxLayout()
        btn_return = QPushButton("Tandai Return (selected)")
        btn_return.clicked.connect(self.mark_return)
        act.addWidget(btn_return)
        act.addStretch()
        btn_close = QPushButton("Tutup")
        btn_close.clicked.connect(self.accept)
        act.addWidget(btn_close)
        layout.addLayout(act)

        self.load_data()

    def load_data(self):
        keyword = self.txt_cari.text().strip()
        status = self.cmb_status.currentText()

        sql = """
            SELECT i.id, i.imei, i.status, i.created_at,
                   b.kode, b.nama,
                   i.pembelian_id, i.penjualan_id
            FROM imei i
            JOIN barang b ON b.id = i.barang_id
            WHERE 1=1
        """
        params = []

        if status and status != "Semua Status":
            sql += " AND i.status = %s"
            params.append(status)

        if keyword:
            sql += " AND (i.imei LIKE %s OR b.kode LIKE %s OR b.nama LIKE %s)"
            kw = f"%{keyword}%"
            params.extend([kw, kw, kw])

        sql += " ORDER BY i.id DESC LIMIT 500"

        rows = db.fetchall(sql, tuple(params) if params else None)

        self.table.setRowCount(len(rows))
        self._row_ids = []
        for i, r in enumerate(rows):
            self._row_ids.append(r["id"])
            self.table.setItem(i, 0, QTableWidgetItem(r["imei"]))
            self.table.setItem(i, 1, QTableWidgetItem(r["kode"] or ""))
            self.table.setItem(i, 2, QTableWidgetItem(r["nama"] or ""))
            status_item = QTableWidgetItem(r["status"])
            if r["status"] == "ready":
                status_item.setForeground(QColor("#27ae60"))
            elif r["status"] == "sold":
                status_item.setForeground(QColor("#e74c3c"))
            self.table.setItem(i, 3, status_item)
            self.table.setItem(i, 4, QTableWidgetItem(str(r["created_at"] or "")[:19]))
            ket = []
            if r.get("pembelian_id"):
                ket.append(f"Beli#{r['pembelian_id']}")
            if r.get("penjualan_id"):
                ket.append(f"Jual#{r['penjualan_id']}")
            self.table.setItem(i, 5, QTableWidgetItem(" | ".join(ket)))

        # Stats
        stats = db.fetchall(
            "SELECT status, COUNT(*) as cnt FROM imei GROUP BY status"
        )
        parts = [f"{s['status']}: {s['cnt']}" for s in stats]
        self.lbl_stats.setText(" | ".join(parts) if parts else "Belum ada data IMEI")

    def mark_return(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "IMEI", "Pilih baris IMEI dulu.")
            return
        imei_id = self._row_ids[row]
        imei_val = self.table.item(row, 0).text()
        status = self.table.item(row, 3).text()
        if status != "sold":
            QMessageBox.warning(self, "IMEI", "Hanya IMEI berstatus sold yang bisa di-return.")
            return
        reply = QMessageBox.question(
            self, "Return IMEI",
            f"Tandai IMEI {imei_val} sebagai return dan kembalikan stok?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        rowdata = db.fetchone("SELECT barang_id FROM imei WHERE id = %s", (imei_id,))
        if not rowdata:
            return
        db.execute(
            "UPDATE imei SET status = 'return', penjualan_id = NULL WHERE id = %s",
            (imei_id,),
        )
        db.execute(
            "UPDATE barang SET stok = stok + 1 WHERE id = %s",
            (rowdata["barang_id"],),
        )
        db.execute(
            """
            INSERT INTO stok_history (barang_id, tipe, qty, referensi, keterangan)
            VALUES (%s, 'in', 1, %s, 'Return IMEI')
            """,
            (rowdata["barang_id"], imei_val),
        )
        QMessageBox.information(self, "IMEI", f"IMEI {imei_val} berhasil di-return.")
        self.load_data()
