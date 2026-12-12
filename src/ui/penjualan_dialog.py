"""Kasir / Penjualan — alur khusus toko HP.

Fitur:
- Scan IMEI langsung di kolom cari (otomatis masuk keranjang)
- Harga bisa dinegosiasi per item (peringatan kalau di bawah modal)
- Metode bayar: tunai, transfer, QRIS, debit, kredit (DP + piutang)
- Garansi otomatis per produk, tercatat per IMEI
- Simpan atomik (lihat src/penjualan_service.py)
"""
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from PyQt5.QtPrintSupport import QPrinter, QPrintDialog
from src.database import db
from src import session
from src import penjualan_service as svc
from src.penjualan_service import PenjualanError, parse_num, rp
from datetime import datetime
from .imei_dialog import ImeiSelectDialog
from .settings_dialog import get_toko_info


class PelangganBaruDialog(QDialog):
    """Tambah pelanggan cepat dari kasir (nama + telepon untuk garansi/piutang)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Pelanggan Baru")
        self.setMinimumWidth(360)
        form = QFormLayout(self)
        self.txt_nama = QLineEdit()
        self.txt_telp = QLineEdit()
        self.txt_alamat = QLineEdit()
        form.addRow("Nama *", self.txt_nama)
        form.addRow("Telepon / WA", self.txt_telp)
        form.addRow("Alamat", self.txt_alamat)
        btn = QPushButton("Simpan")
        btn.setStyleSheet("background:#27ae60;color:white;padding:8px;")
        btn.clicked.connect(self._simpan)
        form.addRow(btn)
        self.result_id = None
        self.result_label = ""

    def _simpan(self):
        nama = self.txt_nama.text().strip()
        if not nama:
            QMessageBox.warning(self, "Pelanggan", "Nama wajib diisi.")
            return
        n = int(db.fetchone("SELECT COALESCE(MAX(id),0)+1 AS n FROM pelanggan")["n"])
        kode = f"PLG-{n:04d}"
        while db.fetchone("SELECT id FROM pelanggan WHERE kode = %s", (kode,)):
            n += 1
            kode = f"PLG-{n:04d}"
        db.execute(
            "INSERT INTO pelanggan (kode, nama, alamat, telepon) VALUES (%s,%s,%s,%s)",
            (kode, nama, self.txt_alamat.text().strip(), self.txt_telp.text().strip()),
        )
        self.result_id = db.lastrowid
        self.result_label = f"{kode} - {nama}"
        self.accept()


class PenjualanDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Kasir / Penjualan")
        self.setGeometry(50, 50, 1150, 760)
        self.setModal(True)

        self.items = []
        self.total = 0.0
        self._done = False

        layout = QVBoxLayout()

        # ---------------- Header
        header_group = QGroupBox("Informasi Penjualan")
        header = QGridLayout()

        self.txt_no_faktur = QLineEdit(svc.generate_no_faktur())
        self.txt_no_faktur.setReadOnly(True)

        self.date_tanggal = QDateEdit(QDate.currentDate())
        self.date_tanggal.setCalendarPopup(True)
        self.date_tanggal.setEnabled(False)  # tanggal transaksi = hari ini (anti backdate)

        self.cmb_pelanggan = QComboBox()
        self.cmb_pelanggan.addItem("Umum", None)
        for p in db.fetchall("SELECT id, kode, nama FROM pelanggan ORDER BY nama"):
            self.cmb_pelanggan.addItem(f"{p['kode']} - {p['nama']}", p['id'])
        btn_plg = QPushButton("＋ Baru")
        btn_plg.setToolTip("Tambah pelanggan baru")
        btn_plg.clicked.connect(self.tambah_pelanggan)
        plg_row = QHBoxLayout()
        plg_row.setContentsMargins(0, 0, 0, 0)
        plg_row.addWidget(self.cmb_pelanggan, 1)
        plg_row.addWidget(btn_plg)
        plg_widget = QWidget()
        plg_widget.setLayout(plg_row)

        self.cmb_kas = QComboBox()
        for k in db.fetchall("SELECT id, kode, nama FROM kas"):
            self.cmb_kas.addItem(f"{k['kode']} - {k['nama']}", k['id'])

        self.cmb_metode = QComboBox()
        for kode, label in svc.METODE_BAYAR:
            self.cmb_metode.addItem(label, kode)
        self.cmb_metode.currentIndexChanged.connect(self.on_metode_changed)

        self.date_tempo = QDateEdit(QDate.currentDate().addMonths(1))
        self.date_tempo.setCalendarPopup(True)
        self.date_tempo.setMinimumDate(QDate.currentDate())
        self.lbl_tempo = QLabel("Jatuh tempo:")

        self.txt_catatan = QLineEdit()
        self.txt_catatan.setPlaceholderText("Catatan (mis. kelengkapan: dus, charger, case)")

        header.addWidget(QLabel("No. Faktur:"), 0, 0)
        header.addWidget(self.txt_no_faktur, 0, 1)
        header.addWidget(QLabel("Tanggal:"), 0, 2)
        header.addWidget(self.date_tanggal, 0, 3)
        header.addWidget(QLabel("Pelanggan:"), 1, 0)
        header.addWidget(plg_widget, 1, 1)
        header.addWidget(QLabel("Kas:"), 1, 2)
        header.addWidget(self.cmb_kas, 1, 3)
        header.addWidget(QLabel("Metode bayar:"), 2, 0)
        header.addWidget(self.cmb_metode, 2, 1)
        header.addWidget(self.lbl_tempo, 2, 2)
        header.addWidget(self.date_tempo, 2, 3)
        header.addWidget(self.txt_catatan, 3, 0, 1, 4)
        header_group.setLayout(header)
        layout.addWidget(header_group)

        # ---------------- Cari / scan
        search_group = QGroupBox("Scan IMEI / Barcode / Cari Barang")
        search_layout = QHBoxLayout()
        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText(
            "🔍 Scan IMEI HP, scan barcode, atau ketik kode/nama barang lalu ENTER...")
        self.txt_search.setStyleSheet("font-size: 16px; padding: 10px;")
        self.txt_search.returnPressed.connect(self.cari_barang)
        search_layout.addWidget(self.txt_search)
        search_group.setLayout(search_layout)
        layout.addWidget(search_group)

        # ---------------- Tabel keranjang
        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels(
            ["Kode", "Nama Barang / IMEI", "Harga", "Qty", "Subtotal", "Garansi", "Aksi"])
        self.table.setStyleSheet("font-size: 14px;")
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.cellDoubleClicked.connect(self._on_cell_double_click)
        layout.addWidget(self.table)

        # ---------------- Panel bawah
        right_panel = QHBoxLayout()
        totals_group = QGroupBox("Pembayaran")
        tl = QGridLayout()

        self.lbl_total = QLabel("Rp 0")
        self.lbl_total.setStyleSheet("font-size: 32px; font-weight: bold; color: #e74c3c;")

        self.txt_diskon = QLineEdit("0")
        self.txt_diskon.textChanged.connect(self.hitung_total)

        self.lbl_bayar = QLabel("BAYAR:")
        self.txt_bayar = QLineEdit("0")
        self.txt_bayar.setStyleSheet("font-size: 20px; padding: 5px;")
        self.txt_bayar.textChanged.connect(self.hitung_kembali)

        self.lbl_kembali_cap = QLabel("KEMBALI:")
        self.lbl_kembali = QLabel("Rp 0")
        self.lbl_kembali.setStyleSheet("font-size: 24px; color: #27ae60;")

        tl.addWidget(QLabel("TOTAL:"), 0, 0)
        tl.addWidget(self.lbl_total, 0, 1)
        tl.addWidget(QLabel("DISKON (Rp):"), 1, 0)
        tl.addWidget(self.txt_diskon, 1, 1)
        tl.addWidget(self.lbl_bayar, 2, 0)
        tl.addWidget(self.txt_bayar, 2, 1)
        tl.addWidget(self.lbl_kembali_cap, 3, 0)
        tl.addWidget(self.lbl_kembali, 3, 1)
        totals_group.setLayout(tl)
        right_panel.addWidget(totals_group)

        btn_layout = QVBoxLayout()
        btn_bayar = QPushButton("💵 BAYAR (F8)")
        btn_bayar.setStyleSheet(
            "background: #27ae60; color: white; padding: 20px; font-size: 18px; font-weight: bold;")
        btn_bayar.clicked.connect(self.bayar)

        btn_harga = QPushButton("✏️ Ubah Harga (F2)")
        btn_harga.setStyleSheet("background: #2980b9; color: white; padding: 10px;")
        btn_harga.clicked.connect(self.ubah_harga_terpilih)

        btn_hapus = QPushButton("🗑️ Hapus Item (DEL)")
        btn_hapus.setStyleSheet("background: #e67e22; color: white; padding: 10px;")
        btn_hapus.clicked.connect(self.hapus_terpilih)

        btn_batal = QPushButton("❌ Batal (ESC)")
        btn_batal.setStyleSheet("background: #e74c3c; color: white; padding: 10px;")
        btn_batal.clicked.connect(self.reject)

        for b in (btn_bayar, btn_harga, btn_hapus, btn_batal):
            btn_layout.addWidget(b)
        right_panel.addLayout(btn_layout)
        layout.addLayout(right_panel)
        self.setLayout(layout)

        # ---------------- Shortcut
        QShortcut(QKeySequence("F8"), self, activated=self.bayar)
        QShortcut(QKeySequence("F2"), self, activated=self.ubah_harga_terpilih)
        sc_del = QShortcut(QKeySequence(Qt.Key_Delete), self.table, activated=self.hapus_terpilih)
        sc_del.setContext(Qt.WidgetShortcut)  # hanya saat fokus di tabel (tidak ganggu ketik)

        self.on_metode_changed()
        self.txt_search.setFocus()

    # ================================================================ util
    def _metode(self):
        return self.cmb_metode.currentData() or "tunai"

    def _diskon(self):
        try:
            return max(parse_num(self.txt_diskon.text()), 0.0)
        except ValueError:
            return 0.0

    def _bayar_val(self):
        try:
            return max(parse_num(self.txt_bayar.text()), 0.0)
        except ValueError:
            return 0.0

    def _grand_total(self):
        return max(self.total - self._diskon(), 0.0)

    def _keranjang_imei_ids(self):
        ids = set()
        for it in self.items:
            ids.update(it.get("imei_ids") or [])
        return ids

    def reject(self):
        if self.items and not self._done:
            r = QMessageBox.question(
                self, "Batalkan transaksi?",
                "Keranjang masih berisi barang. Batalkan transaksi ini?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                return
        super().reject()

    # ======================================================== pelanggan/metode
    def tambah_pelanggan(self):
        dlg = PelangganBaruDialog(self)
        if dlg.exec_() == QDialog.Accepted and dlg.result_id:
            self.cmb_pelanggan.addItem(dlg.result_label, dlg.result_id)
            self.cmb_pelanggan.setCurrentIndex(self.cmb_pelanggan.count() - 1)

    def on_metode_changed(self, *_):
        m = self._metode()
        kredit = (m == "kredit")
        self.lbl_tempo.setVisible(kredit)
        self.date_tempo.setVisible(kredit)
        if kredit:
            self.lbl_bayar.setText("DP:")
            self.lbl_kembali_cap.setText("SISA PIUTANG:")
            self.txt_bayar.setEnabled(True)
            self.txt_bayar.setText("0")
            self.lbl_kembali.setStyleSheet("font-size: 24px; color: #e67e22;")
        elif m == "tunai":
            self.lbl_bayar.setText("BAYAR:")
            self.lbl_kembali_cap.setText("KEMBALI:")
            self.txt_bayar.setEnabled(True)
            self.lbl_kembali.setStyleSheet("font-size: 24px; color: #27ae60;")
        else:  # non-tunai: nominal pas
            self.lbl_bayar.setText("BAYAR:")
            self.lbl_kembali_cap.setText("KEMBALI:")
            self.txt_bayar.setEnabled(False)
            self.lbl_kembali.setStyleSheet("font-size: 24px; color: #27ae60;")
        self.hitung_total()

    # ================================================================ cari
    def cari_barang(self):
        keyword = self.txt_search.text().strip()
        if not keyword:
            return
        self.txt_search.clear()

        # 1) IMEI persis -> langsung masuk keranjang
        info = svc.cari_imei(keyword)
        if info:
            self._tambah_dari_imei(info)
            self.txt_search.setFocus()
            return

        # 2) barcode / kode persis
        barang = db.fetchone(
            "SELECT * FROM barang WHERE barcode = %s OR kode = %s", (keyword, keyword))

        # 3) pencarian nama / kode
        if not barang:
            results = db.fetchall(
                "SELECT * FROM barang WHERE nama LIKE %s OR kode LIKE %s ORDER BY nama LIMIT 20",
                (f"%{keyword}%", f"%{keyword}%"))
            if len(results) == 1:
                barang = results[0]
            elif len(results) > 1:
                self._pilih_dari_hasil(results)
                self.txt_search.setFocus()
                return

        if barang:
            self.add_item(barang)
        else:
            QMessageBox.warning(self, "Tidak Ditemukan", f"Barang / IMEI '{keyword}' tidak ditemukan!")
        self.txt_search.setFocus()

    def _pilih_dari_hasil(self, results):
        dialog = QDialog(self)
        dialog.setWindowTitle("Pilih Barang")
        dialog.setMinimumWidth(460)
        lay = QVBoxLayout()
        list_widget = QListWidget()
        for b in results:
            list_widget.addItem(
                f"{b['kode']} - {b['nama']}  |  {rp(b['harga_jual'])}  |  Stok: {b['stok']}")
        lay.addWidget(list_widget)
        btn = QPushButton("Pilih")
        lay.addWidget(btn)
        dialog.setLayout(lay)

        def select():
            if list_widget.currentRow() >= 0:
                chosen = results[list_widget.currentRow()]
                dialog.accept()
                self.add_item(chosen)

        btn.clicked.connect(select)
        list_widget.itemDoubleClicked.connect(lambda *_: select())
        list_widget.setCurrentRow(0)
        dialog.exec_()

    def _tambah_dari_imei(self, info):
        """Hasil scan IMEI: tambahkan unit itu saja ke keranjang."""
        if info["status"] != "ready":
            if info["status"] == "sold":
                kapan = str(info.get("tanggal_jual") or info.get("tgl_jual") or "")[:10]
                pembeli = info.get("pembeli") or "Umum"
                QMessageBox.warning(
                    self, "IMEI sudah terjual",
                    f"IMEI {info['imei']} ({info['nama']}) sudah terjual.\n\n"
                    f"Faktur : {info.get('faktur_jual') or '-'}\n"
                    f"Tanggal: {kapan or '-'}\n"
                    f"Pembeli: {pembeli}")
            else:
                QMessageBox.warning(
                    self, "IMEI tidak tersedia",
                    f"IMEI {info['imei']} berstatus '{info['status']}', tidak bisa dijual.")
            return
        if info["id"] in self._keranjang_imei_ids():
            QMessageBox.information(self, "IMEI", f"IMEI {info['imei']} sudah ada di keranjang.")
            return
        barang = db.fetchone("SELECT * FROM barang WHERE id = %s", (info["barang_id"],))
        if not barang:
            return
        self._append_serial(barang, {"id": info["id"], "imei": info["imei"]})
        self.refresh_table()

    # ============================================================ keranjang
    def _append_serial(self, barang, imei_row):
        harga = float(barang.get("harga_jual") or 0)
        modal = svc.modal_imei(imei_row["id"], barang.get("harga_beli") or 0)
        self.items.append({
            "barang_id": barang["id"], "kode": barang["kode"], "nama": barang["nama"],
            "harga": harga, "harga_beli": modal, "qty": 1, "subtotal": harga,
            "is_serial": "Y", "imei_ids": [imei_row["id"]], "imeis": [imei_row["imei"]],
            "garansi_bulan": int(barang.get("garansi_bulan") or 0), "stok": 1,
        })

    def add_item(self, barang):
        is_serial = (barang.get("is_serial") or "N") == "Y"

        if is_serial:
            sudah = self._keranjang_imei_ids()
            ready = db.fetchall(
                "SELECT id FROM imei WHERE barang_id = %s AND status = 'ready'", (barang["id"],))
            tersedia = [r for r in ready if r["id"] not in sudah]
            if not tersedia:
                QMessageBox.warning(
                    self, "IMEI",
                    f"Tidak ada IMEI ready untuk {barang['nama']}.\n"
                    "Input IMEI dulu lewat menu Pembelian.")
                return
            dlg = ImeiSelectDialog(
                self, barang_id=barang["id"], barang_nama=barang["nama"],
                qty=1, exclude_ids=sudah)
            if dlg.exec_() != QDialog.Accepted:
                return
            for s in dlg.get_selected():
                self._append_serial(barang, s)
            self.refresh_table()
            return

        stok = int(barang.get("stok") or 0)
        for item in self.items:
            if item["barang_id"] == barang["id"] and item.get("is_serial") != "Y":
                if item["qty"] + 1 > stok:
                    QMessageBox.warning(self, "Stok", f"Stok {barang['nama']} hanya {stok}.")
                    return
                item["qty"] += 1
                item["subtotal"] = item["qty"] * item["harga"]
                self.refresh_table()
                return

        if stok <= 0:
            QMessageBox.warning(self, "Stok Habis", f"Stok {barang['nama']} habis!")
            return
        harga = float(barang.get("harga_jual") or 0)
        self.items.append({
            "barang_id": barang["id"], "kode": barang["kode"], "nama": barang["nama"],
            "harga": harga, "harga_beli": float(barang.get("harga_beli") or 0),
            "qty": 1, "subtotal": harga, "is_serial": "N", "imei_ids": [], "imeis": [],
            "garansi_bulan": int(barang.get("garansi_bulan") or 0), "stok": stok,
        })
        self.refresh_table()

    def refresh_table(self):
        self.table.setRowCount(len(self.items))
        for i, item in enumerate(self.items):
            nama = item["nama"]
            if item.get("imeis"):
                nama = f"{nama}\nIMEI: {', '.join(item['imeis'])}"
            self.table.setItem(i, 0, QTableWidgetItem(item["kode"]))
            self.table.setItem(i, 1, QTableWidgetItem(nama))

            harga_item = QTableWidgetItem(rp(item["harga"]))
            if item["harga"] < item.get("harga_beli", 0):
                harga_item.setForeground(QColor("#e74c3c"))  # merah = di bawah modal
                harga_item.setToolTip("Harga di bawah modal!")
            self.table.setItem(i, 2, harga_item)

            if item.get("is_serial") == "Y":
                self.table.removeCellWidget(i, 3)
                self.table.setItem(i, 3, QTableWidgetItem("1"))
            else:
                spin = QSpinBox()
                spin.setMinimum(1)
                spin.setMaximum(max(1, int(item.get("stok") or 1)))
                spin.setValue(item["qty"])
                spin.valueChanged.connect(lambda val, row=i: self.update_qty(row, val))
                self.table.setCellWidget(i, 3, spin)

            self.table.setItem(i, 4, QTableWidgetItem(rp(item["subtotal"])))
            gb = int(item.get("garansi_bulan") or 0)
            self.table.setItem(i, 5, QTableWidgetItem(f"{gb} bln" if gb else "-"))

            btn_hapus = QPushButton("Hapus")
            btn_hapus.clicked.connect(lambda checked=False, row=i: self.remove_item(row))
            self.table.setCellWidget(i, 6, btn_hapus)
            self.table.setRowHeight(i, 46 if item.get("imeis") else 34)

        self.hitung_total()

    def update_qty(self, row, qty):
        # Hanya update angka (tidak rebuild tabel) agar widget pengirim sinyal tidak dihapus.
        if 0 <= row < len(self.items):
            it = self.items[row]
            it["qty"] = qty
            it["subtotal"] = qty * it["harga"]
            self.table.setItem(row, 4, QTableWidgetItem(rp(it["subtotal"])))
            self.hitung_total()

    def remove_item(self, row):
        if 0 <= row < len(self.items):
            del self.items[row]
            self.refresh_table()

    def hapus_terpilih(self):
        row = self.table.currentRow()
        if row < 0 and len(self.items) == 1:
            row = 0
        if row < 0:
            QMessageBox.information(self, "Hapus Item", "Pilih baris item dulu.")
            return
        self.remove_item(row)

    # ---- ubah harga (negosiasi)
    def _on_cell_double_click(self, row, col):
        if col == 2:
            self.ubah_harga(row)

    def ubah_harga_terpilih(self):
        row = self.table.currentRow()
        if row < 0 and len(self.items) == 1:
            row = 0
        if row < 0:
            QMessageBox.information(self, "Ubah Harga", "Pilih baris item dulu.")
            return
        self.ubah_harga(row)

    def ubah_harga(self, row):
        if not (0 <= row < len(self.items)):
            return
        it = self.items[row]
        teks, ok = QInputDialog.getText(
            self, "Ubah Harga", f"Harga jual {it['nama']} (per unit):", text=str(int(it["harga"])))
        if not ok:
            return
        try:
            baru = parse_num(teks)
        except ValueError:
            QMessageBox.warning(self, "Ubah Harga", "Harga harus berupa angka.")
            return
        if baru <= 0:
            QMessageBox.warning(self, "Ubah Harga", "Harga harus lebih dari 0.")
            return
        if baru < it.get("harga_beli", 0):
            r = QMessageBox.question(
                self, "Di bawah modal",
                f"Harga {rp(baru)} di bawah modal {rp(it['harga_beli'])} "
                f"(rugi {rp(it['harga_beli'] - baru)}).\nTetap lanjutkan?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                return
        it["harga"] = baru
        it["subtotal"] = baru * it["qty"]
        self.refresh_table()

    # ============================================================ total/bayar
    def hitung_total(self, *_):
        self.total = sum(i["subtotal"] for i in self.items)
        self.lbl_total.setText(rp(self._grand_total()))
        if self._metode() not in ("tunai", "kredit"):
            self.txt_bayar.blockSignals(True)
            self.txt_bayar.setText(str(int(self._grand_total())))
            self.txt_bayar.blockSignals(False)
        self.hitung_kembali()

    def hitung_kembali(self, *_):
        gt = self._grand_total()
        bayar = self._bayar_val()
        if self._metode() == "kredit":
            self.lbl_kembali.setText(rp(max(gt - bayar, 0)))
        else:
            self.lbl_kembali.setText(rp(bayar - gt))

    # ================================================================ bayar
    def bayar(self):
        if not self.items:
            QMessageBox.warning(self, "Peringatan", "Keranjang kosong!")
            return

        try:
            diskon = parse_num(self.txt_diskon.text())
            bayar = parse_num(self.txt_bayar.text())
        except ValueError:
            QMessageBox.warning(self, "Peringatan", "Diskon / bayar harus berupa angka.")
            return

        rugi = [i for i in self.items if i["harga"] < i.get("harga_beli", 0)]
        if rugi:
            nama = "\n".join(f"• {i['nama']}" for i in rugi[:5])
            r = QMessageBox.question(
                self, "Jual di bawah modal",
                f"Barang berikut dijual di bawah modal:\n{nama}\n\nTetap lanjutkan?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                return

        metode = self._metode()
        try:
            hasil = svc.simpan_penjualan(
                items=self.items,
                metode=metode,
                kas_id=self.cmb_kas.currentData(),
                bayar=bayar,
                diskon=diskon,
                pelanggan_id=self.cmb_pelanggan.currentData(),
                jatuh_tempo=self.date_tempo.date().toPyDate() if metode == "kredit" else None,
                catatan=self.txt_catatan.text().strip(),
                operator=session.get_username(),
            )
        except PenjualanError as e:
            QMessageBox.warning(self, "Tidak bisa disimpan", str(e))
            return
        except Exception as e:
            QMessageBox.critical(
                self, "Error", f"Gagal menyimpan (data dibatalkan, tidak ada yang tersimpan):\n{e}")
            return

        self._done = True
        self.txt_no_faktur.setText(hasil["no_faktur"])

        pesan = (f"Transaksi {hasil['no_faktur']} berhasil!\n"
                 f"Total: {rp(hasil['grand_total'])}\n")
        if hasil["sisa_piutang"] > 0:
            pesan += (f"DP: {rp(hasil['bayar'])}\n"
                      f"Sisa piutang: {rp(hasil['sisa_piutang'])} "
                      f"(jatuh tempo {hasil['jatuh_tempo'].strftime('%d/%m/%Y')})")
        elif metode == "tunai":
            pesan += f"Kembali: {rp(hasil['kembali'])}"
        else:
            pesan += f"Dibayar via {svc.METODE_LABEL[metode]}"
        QMessageBox.information(self, "Sukses", pesan)

        reply = QMessageBox.question(self, "Cetak Struk", "Cetak struk pembayaran?")
        if reply == QMessageBox.Yes:
            self.cetak_struk(hasil)
        self.accept()

    # ================================================================ struk
    def cetak_struk(self, hasil):
        W = 32
        toko = get_toko_info()
        L = ["=" * W, toko["nama"].center(W)]
        if toko.get("alamat"):
            L.append(toko["alamat"][:W].center(W))
        if toko.get("telepon"):
            L.append(("Telp: " + toko["telepon"])[:W].center(W))
        L += ["   Struk Penjualan", "=" * W,
              f"No   : {hasil['no_faktur']}",
              f"Tgl  : {hasil['tanggal'].strftime('%d/%m/%Y %H:%M')}",
              f"Kasir: {session.get_nama()}",
              f"Plgn : {self.cmb_pelanggan.currentText()}",
              "-" * W]

        for it in hasil["items"]:
            L.append(it["nama"][:W])
            for imei in it.get("imeis") or []:
                L.append(f"  IMEI: {imei}")
            L.append(f"  {it['qty']} x {it['harga']:,.0f} = {it['harga'] * it['qty']:,.0f}".replace(",", "."))
            if it.get("garansi_sampai"):
                L.append(f"  Garansi s/d {it['garansi_sampai'].strftime('%d/%m/%Y')}")

        L.append("-" * W)
        L.append(f"Subtotal  : {rp(hasil['total'])}")
        if hasil["diskon"]:
            L.append(f"Diskon    : {rp(hasil['diskon'])}")
        L.append(f"TOTAL     : {rp(hasil['grand_total'])}")
        L.append(f"Metode    : {svc.METODE_LABEL[hasil['metode']]}")
        if hasil["sisa_piutang"] > 0:
            L.append(f"DP        : {rp(hasil['bayar'])}")
            L.append(f"SISA      : {rp(hasil['sisa_piutang'])}")
            L.append(f"Jth tempo : {hasil['jatuh_tempo'].strftime('%d/%m/%Y')}")
        elif hasil["metode"] == "tunai":
            L.append(f"Tunai     : {rp(hasil['bayar'])}")
            L.append(f"Kembali   : {rp(hasil['kembali'])}")
        L += ["=" * W, "   " + (toko.get("footer") or "Terima kasih"), "=" * W]
        text_struk = "\n".join(L)

        dlg = QDialog(self)
        dlg.setWindowTitle("Preview Struk")
        dlg.setMinimumSize(380, 520)
        v = QVBoxLayout(dlg)
        te = QPlainTextEdit()
        te.setReadOnly(True)
        te.setPlainText(text_struk)
        te.setFont(QFont("Courier New", 10))
        v.addWidget(te)

        btns = QHBoxLayout()
        btn_save = QPushButton("Simpan .txt")
        paper = QComboBox(); paper.addItem("Thermal 58 mm", 58); paper.addItem("Thermal 80 mm", 80)
        btn_print = QPushButton("Print")
        btn_close = QPushButton("Tutup")
        btns.addWidget(paper)
        for b in (btn_save, btn_print, btn_close):
            btns.addWidget(b)
        v.addLayout(btns)

        def do_save():
            path_save, _ = QFileDialog.getSaveFileName(
                dlg, "Simpan Struk", f"struk_{hasil['no_faktur']}.txt", "Text (*.txt)")
            if path_save:
                with open(path_save, "w", encoding="utf-8") as f:
                    f.write(text_struk)
                QMessageBox.information(dlg, "Struk", "Tersimpan:\n" + path_save)

        def do_print():
            printer = QPrinter(QPrinter.HighResolution)
            from PyQt5.QtCore import QSizeF
            width_mm = float(paper.currentData())
            printer.setPaperSize(QSizeF(width_mm, 200.0), QPrinter.Millimeter)
            printer.setPageMargins(2, 2, 2, 2, QPrinter.Millimeter)
            if QPrintDialog(printer, dlg).exec_() == QPrintDialog.Accepted:
                doc = QTextDocument()
                doc.setDefaultFont(QFont("Courier New", 8 if width_mm == 58 else 9))
                doc.setPlainText(text_struk)
                doc.setPageSize(QSizeF((width_mm-4)*96/25.4, 200*96/25.4))
                doc.print_(printer)

        btn_save.clicked.connect(do_save)
        btn_print.clicked.connect(do_print)
        btn_close.clicked.connect(dlg.accept)
        dlg.exec_()
