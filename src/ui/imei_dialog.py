"""
IMEI / Serial Number dialogs for BGAP POS
- Input saat pembelian (barang serial)
- Pilih saat penjualan
- Tracking / daftar IMEI
"""
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from datetime import datetime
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

        form = QGridLayout()
        self.txt_imei = QLineEdit(); self.txt_imei.setPlaceholderText("IMEI 1 (wajib)")
        self.txt_imei2 = QLineEdit(); self.txt_imei2.setPlaceholderText("IMEI 2 (opsional)")
        self.txt_serial = QLineEdit(); self.txt_serial.setPlaceholderText("Serial Number (opsional)")
        self.txt_imei.returnPressed.connect(self.add_imei)
        form.addWidget(QLabel("IMEI 1"),0,0); form.addWidget(self.txt_imei,0,1)
        form.addWidget(QLabel("IMEI 2"),1,0); form.addWidget(self.txt_imei2,1,1)
        form.addWidget(QLabel("Serial"),2,0); form.addWidget(self.txt_serial,2,1)
        btn_add = QPushButton("Tambah Unit"); btn_add.clicked.connect(self.add_imei)
        form.addWidget(btn_add,3,1); layout.addLayout(form)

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
        imei2 = self.txt_imei2.text().strip().upper()
        serial = self.txt_serial.text().strip().upper()
        if not imei: return
        if len(imei) < 8 or (imei2 and len(imei2) < 8):
            QMessageBox.warning(self, "IMEI", "IMEI 1/2 terlalu pendek (minimal 8 karakter).")
            return
        if any(x.get("imei") == imei or (imei2 and (x.get("imei") == imei2 or x.get("imei2") == imei2)) for x in self.serials):
            QMessageBox.warning(self, "IMEI", "IMEI sudah ada pada daftar unit ini."); return
        for value in [imei, imei2]:
            if value and db.fetchone("SELECT id FROM imei WHERE imei=%s OR imei2=%s", (value,value)):
                QMessageBox.warning(self, "IMEI", f"Nomor {value} sudah terdaftar di sistem."); return

        if len(self.serials) >= self.qty:
            QMessageBox.information(self, "IMEI", f"Sudah cukup {self.qty} IMEI.")
            return

        self.serials.append({"imei": imei, "imei2": imei2 or None, "serial_number": serial or None})
        self.list_widget.addItem(imei + (f" / {imei2}" if imei2 else "") + (f" — SN {serial}" if serial else ""))
        self.txt_imei.clear(); self.txt_imei2.clear(); self.txt_serial.clear()
        self._update_progress(); self.txt_imei.setFocus()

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

    def __init__(self, parent=None, barang_id=None, barang_nama="", qty=1, exclude_ids=None):
        super().__init__(parent)
        self.barang_id = barang_id
        self.qty = max(1, int(qty))
        self.selected = []
        self.exclude_ids = set(exclude_ids or [])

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

        self.load_data(warn=True)

    def load_data(self, *_args, warn=False):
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

        # sembunyikan IMEI yang sudah masuk keranjang
        rows = [r for r in rows if r["id"] not in self.exclude_ids]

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

        if not rows and warn:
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
        self.txt_cari.setPlaceholderText("Cari IMEI / barang / pembeli / no. faktur...")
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
        self.table.setColumnCount(9)
        self.table.setHorizontalHeaderLabels(
            ["IMEI", "Kode Barang", "Nama Barang", "Status", "Tgl Input",
             "Pembeli", "Faktur Jual", "Tgl Jual", "Garansi s/d"]
        )
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        layout.addWidget(self.table)

        # Actions
        act = QHBoxLayout()
        btn_return = QPushButton("↩️ Retur Penjualan (terpilih)")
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
                   i.pembelian_id, i.penjualan_id,
                   i.tgl_jual, i.garansi_sampai,
                   p.no_faktur AS faktur_jual,
                   pl.nama AS pembeli, pl.telepon AS telp
            FROM imei i
            JOIN barang b ON b.id = i.barang_id
            LEFT JOIN penjualan p ON p.id = i.penjualan_id
            LEFT JOIN pelanggan pl ON pl.id = p.pelanggan_id
            WHERE 1=1
        """
        params = []

        if status and status != "Semua Status":
            sql += " AND i.status = %s"
            params.append(status)

        if keyword:
            sql += (" AND (i.imei LIKE %s OR b.kode LIKE %s OR b.nama LIKE %s"
                    " OR p.no_faktur LIKE %s OR pl.nama LIKE %s OR pl.telepon LIKE %s)")
            kw = f"%{keyword}%"
            params.extend([kw, kw, kw, kw, kw, kw])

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
            pembeli = r.get("pembeli") or ""
            if pembeli and r.get("telp"):
                pembeli += f" ({r['telp']})"
            self.table.setItem(i, 5, QTableWidgetItem(pembeli))
            self.table.setItem(i, 6, QTableWidgetItem(r.get("faktur_jual") or ""))
            self.table.setItem(i, 7, QTableWidgetItem(str(r.get("tgl_jual") or "")[:10]))
            gar = str(r.get("garansi_sampai") or "")[:10]
            gar_item = QTableWidgetItem("")
            if gar and r["status"] == "sold":
                aktif = gar >= datetime.now().strftime("%Y-%m-%d")
                gar_item.setText(f"{gar}  ({'aktif' if aktif else 'habis'})")
                gar_item.setForeground(QColor("#27ae60" if aktif else "#e74c3c"))
            self.table.setItem(i, 8, gar_item)

        # Stats
        stats = db.fetchall(
            "SELECT status, COUNT(*) as cnt FROM imei GROUP BY status"
        )
        parts = [f"{s['status']}: {s['cnt']}" for s in stats]
        self.lbl_stats.setText(" | ".join(parts) if parts else "Belum ada data IMEI")

    def mark_return(self):
        """Retur kini lewat menu Retur Penjualan (uang, stok, piutang ikut tercatat)."""
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "IMEI", "Pilih baris IMEI dulu.")
            return
        imei_val = self.table.item(row, 0).text()
        status = self.table.item(row, 3).text()
        if status != "sold":
            QMessageBox.warning(self, "IMEI", "Hanya IMEI berstatus sold yang bisa diretur.")
            return
        from .retur_dialog import ReturPenjualanDialog
        ReturPenjualanDialog(self, imei=imei_val).exec_()
        self.load_data()

