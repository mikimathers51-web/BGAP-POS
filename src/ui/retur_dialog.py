"""Retur Penjualan — cari berdasarkan IMEI atau No. Faktur, lalu proses retur."""
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from src.database import db
from src import session
from src import retur_service as rs
from src.retur_service import ReturError
from src.penjualan_service import parse_num, rp, METODE_LABEL


class ReturPenjualanDialog(QDialog):
    def __init__(self, parent=None, imei=None):
        super().__init__(parent)
        self.setWindowTitle("Retur Penjualan")
        self.setGeometry(60, 60, 1050, 740)
        self.setModal(True)

        self.cands = []
        self.cur = None

        layout = QVBoxLayout(self)

        # ---------- cari
        cari_group = QGroupBox("1. Cari transaksi")
        cl = QHBoxLayout(cari_group)
        self.txt_cari = QLineEdit()
        self.txt_cari.setPlaceholderText("Scan IMEI HP atau ketik No. Faktur (mis. PJ-261212-0001) lalu ENTER...")
        self.txt_cari.setStyleSheet("font-size: 15px; padding: 8px;")
        self.txt_cari.returnPressed.connect(self.cari)
        btn_cari = QPushButton("Cari")
        btn_cari.clicked.connect(self.cari)
        cl.addWidget(self.txt_cari)
        cl.addWidget(btn_cari)
        layout.addWidget(cari_group)

        self.lbl_info = QLabel("")
        self.lbl_info.setWordWrap(True)
        self.lbl_info.setStyleSheet("padding:8px;background:#ecf0f1;border-radius:6px;")
        layout.addWidget(self.lbl_info)

        # ---------- item
        self.tbl = QTableWidget()
        self.tbl.setColumnCount(6)
        self.tbl.setHorizontalHeaderLabels(
            ["Barang", "IMEI", "Qty bisa diretur", "Harga jual", "Nilai bayar/unit", "Garansi s/d"])
        self.tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tbl.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tbl.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tbl.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tbl.setMaximumHeight(170)
        self.tbl.cellClicked.connect(lambda r, c: self.pilih(r))
        layout.addWidget(self.tbl)

        # ---------- form
        form_group = QGroupBox("2. Detail retur")
        f = QGridLayout(form_group)

        self.spn_qty = QSpinBox()
        self.spn_qty.setMinimum(1)
        self.spn_qty.setMaximum(1)
        self.spn_qty.valueChanged.connect(self._isi_jumlah_default)

        self.cmb_alasan = QComboBox()
        for k, label in rs.ALASAN:
            self.cmb_alasan.addItem(label, k)
        self.cmb_kondisi = QComboBox()
        for k, label in rs.KONDISI:
            self.cmb_kondisi.addItem(label, k)
        self.cmb_selesai = QComboBox()
        for k, label in rs.PENYELESAIAN:
            self.cmb_selesai.addItem(label, k)
        self.cmb_selesai.currentIndexChanged.connect(self._update_hint)

        self.txt_jumlah = QLineEdit("0")
        self.cmb_kas = QComboBox()
        for k in db.fetchall("SELECT id, kode, nama, saldo FROM kas"):
            self.cmb_kas.addItem(f"{k['kode']} - {k['nama']}", k['id'])
        self.txt_catatan = QLineEdit()
        self.txt_catatan.setPlaceholderText("Catatan (mis. kerusakan, kelengkapan yang dikembalikan)")

        f.addWidget(QLabel("Qty:"), 0, 0);              f.addWidget(self.spn_qty, 0, 1)
        f.addWidget(QLabel("Alasan:"), 0, 2);           f.addWidget(self.cmb_alasan, 0, 3)
        f.addWidget(QLabel("Kondisi barang:"), 1, 0);   f.addWidget(self.cmb_kondisi, 1, 1, 1, 3)
        f.addWidget(QLabel("Penyelesaian:"), 2, 0);     f.addWidget(self.cmb_selesai, 2, 1, 1, 3)
        f.addWidget(QLabel("Jumlah (Rp):"), 3, 0);      f.addWidget(self.txt_jumlah, 3, 1)
        f.addWidget(QLabel("Kas:"), 3, 2);              f.addWidget(self.cmb_kas, 3, 3)
        f.addWidget(self.txt_catatan, 4, 0, 1, 4)

        self.lbl_hint = QLabel("")
        self.lbl_hint.setWordWrap(True)
        self.lbl_hint.setStyleSheet("color:#7f8c8d;")
        f.addWidget(self.lbl_hint, 5, 0, 1, 4)
        layout.addWidget(form_group)

        btns = QHBoxLayout()
        self.btn_proses = QPushButton("↩️ PROSES RETUR (F8)")
        self.btn_proses.setStyleSheet(
            "background:#e67e22;color:white;padding:14px;font-size:16px;font-weight:bold;")
        self.btn_proses.clicked.connect(self.proses)
        btn_tutup = QPushButton("Tutup")
        btn_tutup.clicked.connect(self.accept)
        btns.addWidget(self.btn_proses, 1)
        btns.addWidget(btn_tutup)
        layout.addLayout(btns)

        # ---------- riwayat
        hist_group = QGroupBox("Riwayat retur terakhir")
        hl = QVBoxLayout(hist_group)
        self.tbl_hist = QTableWidget()
        self.tbl_hist.setColumnCount(8)
        self.tbl_hist.setHorizontalHeaderLabels(
            ["No. Retur", "Tanggal", "Faktur", "Barang", "IMEI", "Alasan", "Penyelesaian", "Nilai"])
        self.tbl_hist.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tbl_hist.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        hl.addWidget(self.tbl_hist)
        layout.addWidget(hist_group)

        QShortcut(QKeySequence("F8"), self, activated=self.proses)

        self._update_hint()
        self.load_riwayat()
        if imei:
            self.txt_cari.setText(imei)
            self.cari()
        self.txt_cari.setFocus()

    # ------------------------------------------------------------- cari
    def cari(self, quiet=False):
        kw = self.txt_cari.text().strip()
        if not kw:
            return
        self.cands = rs.cari_item_retur(kw)
        self.cur = None
        if not self.cands:
            self.tbl.setRowCount(0)
            self.lbl_info.setText("")
            if not quiet:
                QMessageBox.information(self, "Retur", rs.alasan_tidak_ditemukan(kw))
            return

        c = self.cands[0]
        self.lbl_info.setText(
            f"<b>{c['no_faktur']}</b> — {str(c['tanggal'])[:16]} "
            f"({c['hari_sejak']} hari lalu) — Pelanggan: <b>{c['pelanggan']}</b>"
            f"{' (' + c['telp'] + ')' if c['telp'] else ''} — "
            f"Bayar: {METODE_LABEL.get(c['metode'], c['metode'])} / {c['status_faktur']}")

        self.tbl.setRowCount(len(self.cands))
        for i, it in enumerate(self.cands):
            self.tbl.setItem(i, 0, QTableWidgetItem(f"{it['kode']} - {it['nama']}"))
            self.tbl.setItem(i, 1, QTableWidgetItem(it["imei"] or "-"))
            self.tbl.setItem(i, 2, QTableWidgetItem(str(it["qty_max"])))
            self.tbl.setItem(i, 3, QTableWidgetItem(rp(it["harga"])))
            self.tbl.setItem(i, 4, QTableWidgetItem(rp(it["nilai_unit"])))
            self.tbl.setItem(i, 5, QTableWidgetItem(it["garansi_sampai"] or "-"))
        self.pilih(0)

    def pilih(self, row):
        if not (0 <= row < len(self.cands)):
            return
        self.cur = self.cands[row]
        self.spn_qty.setMaximum(max(1, self.cur["qty_max"]))
        self.spn_qty.setValue(1)
        self.spn_qty.setEnabled(not self.cur["is_serial"])
        self._isi_jumlah_default()
        self._update_hint()

    def _isi_jumlah_default(self, *_):
        if self.cur:
            q = 1 if self.cur["is_serial"] else self.spn_qty.value()
            self.txt_jumlah.setText(str(int(self.cur["nilai_unit"] * q)))

    def _update_hint(self, *_):
        k = self.cmb_selesai.currentData()
        self.lbl_hint.setText({
            "uang": "Uang kembali dikurangkan dari kas yang dipilih. Jumlah boleh lebih kecil dari nilai bayar (mis. potongan biaya).",
            "piutang": "Hanya untuk faktur kredit. Piutang pelanggan dikurangi; jika piutang sudah lunas, sisanya dikembalikan tunai dari kas.",
            "tukar": "Tidak ada uang bergerak. Jumlah ini menjadi nilai tukar: di kasir, masukkan sebagai DISKON pada penjualan unit pengganti dan tulis nomor retur di catatan.",
        }.get(k, ""))

    def load_riwayat(self):
        rows = rs.riwayat_retur(30)
        self.tbl_hist.setRowCount(len(rows))
        for i, r in enumerate(rows):
            vals = [r["no_retur"], str(r["tanggal"])[:16], r["no_faktur"], r["nama"],
                    r["imei"] or "-", rs.ALASAN_LABEL.get(r["alasan"], r["alasan"] or ""),
                    r["penyelesaian"] or "", rp(r["nilai"])]
            for c, v in enumerate(vals):
                self.tbl_hist.setItem(i, c, QTableWidgetItem(str(v)))

    # ----------------------------------------------------------- proses
    def proses(self):
        if not self.cur:
            QMessageBox.warning(self, "Retur", "Cari transaksi dan pilih item yang diretur dulu.")
            return
        try:
            jumlah = parse_num(self.txt_jumlah.text())
        except ValueError:
            QMessageBox.warning(self, "Retur", "Jumlah harus berupa angka.")
            return

        it = self.cur
        alasan = self.cmb_alasan.currentData()
        kondisi = self.cmb_kondisi.currentData()
        selesai = self.cmb_selesai.currentData()
        qty = 1 if it["is_serial"] else self.spn_qty.value()

        if alasan == "salah_beli" and it["hari_sejak"] > rs.BATAS_HARI_SALAH_BELI:
            r = QMessageBox.question(
                self, "Melewati batas retur",
                f"Transaksi ini {it['hari_sejak']} hari lalu (batas retur salah beli "
                f"{rs.BATAS_HARI_SALAH_BELI} hari).\nTetap proses retur?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                return

        ringkas = (f"{it['nama']}" + (f"\nIMEI {it['imei']}" if it["imei"] else f" x{qty}") +
                   f"\nFaktur {it['no_faktur']}\n\n"
                   f"Kondisi: {rs.KONDISI_LABEL[kondisi].split(' —')[0]}\n"
                   f"Penyelesaian: {rs.PENYELESAIAN_LABEL[selesai].split(' (')[0]} — {rp(jumlah)}\n\n"
                   "Proses retur ini?")
        if QMessageBox.question(self, "Konfirmasi Retur", ringkas,
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return

        try:
            h = rs.proses_retur(
                item=it, qty=qty, alasan=alasan, kondisi=kondisi, penyelesaian=selesai,
                jumlah=jumlah, kas_id=self.cmb_kas.currentData(),
                catatan=self.txt_catatan.text().strip(), operator=session.get_username())
        except ReturError as e:
            QMessageBox.warning(self, "Retur tidak bisa diproses", str(e))
            return
        except Exception as e:
            QMessageBox.critical(
                self, "Error", f"Gagal memproses retur (tidak ada data yang berubah):\n{e}")
            return

        pesan = f"Retur {h['no_retur']} berhasil.\n"
        if h["uang_keluar"] > 0:
            pesan += f"Uang kembali: {rp(h['uang_keluar'])}\n"
        if h["piutang_dikurangi"] > 0:
            pesan += f"Piutang dikurangi: {rp(h['piutang_dikurangi'])}\n"
        if h["nilai_kredit"] > 0:
            pesan += (f"Nilai tukar: {rp(h['nilai_kredit'])}\n"
                      f"Masukkan sebagai DISKON di penjualan baru, catatan: 'Tukar {h['no_retur']}'.\n")
        pesan += ("Barang kembali ke stok dan bisa dijual lagi." if kondisi == "baik"
                  else "Barang ditandai rusak (tidak masuk stok jual).")
        QMessageBox.information(self, "Retur Berhasil", pesan)

        faktur = it["no_faktur"]
        self.txt_catatan.clear()
        self.load_riwayat()
        self.txt_cari.setText(faktur)   # tampilkan sisa item faktur yang masih bisa diretur
        self.cari(quiet=True)
