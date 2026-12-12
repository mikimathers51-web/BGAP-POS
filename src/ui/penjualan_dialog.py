from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from src.database import db
from datetime import datetime
from .imei_dialog import ImeiSelectDialog

class PenjualanDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Kasir / Penjualan")
        self.setGeometry(50, 50, 1100, 700)
        self.setModal(True)
        
        self.items = []
        self.total = 0
        
        layout = QVBoxLayout()
        
        # Header
        header_group = QGroupBox("Informasi Penjualan")
        header = QGridLayout()
        
        self.txt_no_faktur = QLineEdit(self.generate_no_faktur())
        self.txt_no_faktur.setReadOnly(True)
        
        self.date_tanggal = QDateEdit(QDate.currentDate())
        self.date_tanggal.setCalendarPopup(True)
        
        self.cmb_pelanggan = QComboBox()
        pelanggan = db.fetchall("SELECT id, kode, nama FROM pelanggan ORDER BY nama")
        self.cmb_pelanggan.addItem("Umum", None)
        for p in pelanggan:
            self.cmb_pelanggan.addItem(f"{p['kode']} - {p['nama']}", p['id'])
        
        self.cmb_kas = QComboBox()
        kas = db.fetchall("SELECT id, kode, nama FROM kas")
        for k in kas:
            self.cmb_kas.addItem(f"{k['kode']} - {k['nama']}", k['id'])
        
        header.addWidget(QLabel("No. Faktur:"), 0, 0)
        header.addWidget(self.txt_no_faktur, 0, 1)
        header.addWidget(QLabel("Tanggal:"), 0, 2)
        header.addWidget(self.date_tanggal, 0, 3)
        
        header.addWidget(QLabel("Pelanggan:"), 1, 0)
        header.addWidget(self.cmb_pelanggan, 1, 1)
        header.addWidget(QLabel("Kas:"), 1, 2)
        header.addWidget(self.cmb_kas, 1, 3)
        
        header_group.setLayout(header)
        layout.addWidget(header_group)
        
        # Search barang (big focus)
        search_group = QGroupBox("Scan / Cari Barang")
        search_layout = QHBoxLayout()
        
        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText("🔍 Scan barcode atau ketik kode/nama barang lalu tekan ENTER...")
        self.txt_search.setStyleSheet("font-size: 16px; padding: 10px;")
        self.txt_search.returnPressed.connect(self.cari_barang)
        
        search_layout.addWidget(self.txt_search)
        search_group.setLayout(search_layout)
        layout.addWidget(search_group)
        
        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(["Kode", "Nama Barang", "Harga", "Qty", "Subtotal", "Aksi"])
        self.table.setStyleSheet("font-size: 14px;")
        layout.addWidget(self.table)
        
        # Right panel for totals
        right_panel = QHBoxLayout()
        
        # Totals
        totals_group = QGroupBox("Pembayaran")
        totals_layout = QGridLayout()
        
        self.lbl_total = QLabel("Rp 0")
        self.lbl_total.setStyleSheet("font-size: 32px; font-weight: bold; color: #e74c3c;")
        
        self.txt_diskon = QLineEdit("0")
        self.txt_diskon.textChanged.connect(self.hitung_total)
        
        self.txt_bayar = QLineEdit("0")
        self.txt_bayar.setStyleSheet("font-size: 20px; padding: 5px;")
        self.txt_bayar.textChanged.connect(self.hitung_kembali)
        
        self.lbl_kembali = QLabel("Rp 0")
        self.lbl_kembali.setStyleSheet("font-size: 24px; color: #27ae60;")
        
        totals_layout.addWidget(QLabel("TOTAL:"), 0, 0)
        totals_layout.addWidget(self.lbl_total, 0, 1)
        totals_layout.addWidget(QLabel("DISKON:"), 1, 0)
        totals_layout.addWidget(self.txt_diskon, 1, 1)
        totals_layout.addWidget(QLabel("BAYAR:"), 2, 0)
        totals_layout.addWidget(self.txt_bayar, 2, 1)
        totals_layout.addWidget(QLabel("KEMBALI:"), 3, 0)
        totals_layout.addWidget(self.lbl_kembali, 3, 1)
        
        totals_group.setLayout(totals_layout)
        right_panel.addWidget(totals_group)
        
        # Buttons
        btn_layout = QVBoxLayout()
        btn_bayar = QPushButton("💵 BAYAR (F8)")
        btn_bayar.setStyleSheet("background: #27ae60; color: white; padding: 20px; font-size: 18px; font-weight: bold;")
        btn_bayar.clicked.connect(self.bayar)
        
        btn_hapus = QPushButton("🗑️ Hapus Item (DEL)")
        btn_hapus.setStyleSheet("background: #e67e22; color: white; padding: 10px;")
        
        btn_batal = QPushButton("❌ Batal (ESC)")
        btn_batal.setStyleSheet("background: #e74c3c; color: white; padding: 10px;")
        btn_batal.clicked.connect(self.reject)
        
        btn_layout.addWidget(btn_bayar)
        btn_layout.addWidget(btn_hapus)
        btn_layout.addWidget(btn_batal)
        right_panel.addLayout(btn_layout)
        
        layout.addLayout(right_panel)
        self.setLayout(layout)
        
        # Shortcuts
        QShortcut(QKeySequence("F8"), self, activated=self.bayar)
        self.txt_search.setFocus()
    
    def generate_no_faktur(self):
        today = datetime.now().strftime("%y%m%d")
        last = db.fetchone(
            "SELECT no_faktur FROM penjualan WHERE no_faktur LIKE %s ORDER BY id DESC LIMIT 1",
            (f"PJ-{today}%",)
        )
        if last:
            last_num = int(last['no_faktur'].split('-')[-1])
            new_num = last_num + 1
        else:
            new_num = 1
        return f"PJ-{today}-{new_num:04d}"
    
    def cari_barang(self):
        keyword = self.txt_search.text().strip()
        if not keyword:
            return
        
        # Try exact match first (barcode/kode)
        barang = db.fetchone(
            "SELECT * FROM barang WHERE barcode = %s OR kode = %s",
            (keyword, keyword)
        )
        
        if not barang:
            # Fuzzy search
            results = db.fetchall(
                "SELECT * FROM barang WHERE nama LIKE %s OR kode LIKE %s LIMIT 5",
                (f"%{keyword}%", f"%{keyword}%")
            )
            if len(results) == 1:
                barang = results[0]
            elif len(results) > 1:
                # Show selection dialog
                dialog = QDialog(self)
                dialog.setWindowTitle("Pilih Barang")
                layout = QVBoxLayout()
                list_widget = QListWidget()
                for b in results:
                    list_widget.addItem(f"{b['kode']} - {b['nama']} (Stok: {b['stok']})")
                layout.addWidget(list_widget)
                btn = QPushButton("Pilih")
                layout.addWidget(btn)
                dialog.setLayout(layout)
                
                def select():
                    if list_widget.currentRow() >= 0:
                        self.add_item(results[list_widget.currentRow()])
                        dialog.accept()
                
                btn.clicked.connect(select)
                list_widget.doubleClicked.connect(lambda: select())
                dialog.exec_()
                self.txt_search.clear()
                return
        
        if barang:
            if barang['stok'] <= 0:
                QMessageBox.warning(self, "Stok Habis", f"Stok {barang['nama']} habis!")
                return
            self.add_item(barang)
        else:
            QMessageBox.warning(self, "Tidak Ditemukan", f"Barang '{keyword}' tidak ditemukan!")
        
        self.txt_search.clear()
        self.txt_search.setFocus()
    
    def add_item(self, barang):
        is_serial = (barang.get("is_serial") or "N") == "Y"
        harga = float(barang.get("harga_jual") or 0)

        # Barang serial: selalu minta pilih IMEI (1 unit per entry)
        if is_serial:
            # Cek stok IMEI ready
            ready = db.fetchone(
                "SELECT COUNT(*) as cnt FROM imei WHERE barang_id = %s AND status = 'ready'",
                (barang["id"],),
            )
            if not ready or int(ready.get("cnt", 0)) < 1:
                QMessageBox.warning(
                    self, "IMEI",
                    f"Tidak ada IMEI ready untuk {barang['nama']}.\n"
                    "Input IMEI dulu lewat menu Pembelian."
                )
                return

            dlg = ImeiSelectDialog(
                self,
                barang_id=barang["id"],
                barang_nama=barang["nama"],
                qty=1,
            )
            if dlg.exec_() != QDialog.Accepted:
                return
            selected = dlg.get_selected()
            if not selected:
                return

            # Satu baris per IMEI agar tracking jelas
            for s in selected:
                item = {
                    "barang_id": barang["id"],
                    "kode": barang["kode"],
                    "nama": barang["nama"],
                    "harga": harga,
                    "qty": 1,
                    "subtotal": harga,
                    "is_serial": "Y",
                    "imei_ids": [s["id"]],
                    "imeis": [s["imei"]],
                }
                self.items.append(item)
            self.refresh_table()
            return

        # Non-serial: gabungkan qty jika sudah ada
        for item in self.items:
            if item["barang_id"] == barang["id"] and item.get("is_serial") != "Y":
                item["qty"] += 1
                item["subtotal"] = item["qty"] * item["harga"]
                self.refresh_table()
                return

        item = {
            "barang_id": barang["id"],
            "kode": barang["kode"],
            "nama": barang["nama"],
            "harga": harga,
            "qty": 1,
            "subtotal": harga,
            "is_serial": "N",
            "imei_ids": [],
            "imeis": [],
        }
        self.items.append(item)
        self.refresh_table()
    
    def refresh_table(self):
        self.table.setRowCount(len(self.items))
        self.total = 0

        for i, item in enumerate(self.items):
            nama = item["nama"]
            if item.get("imeis"):
                nama = f"{nama} [{', '.join(item['imeis'])}]"

            self.table.setItem(i, 0, QTableWidgetItem(item["kode"]))
            self.table.setItem(i, 1, QTableWidgetItem(nama))
            self.table.setItem(i, 2, QTableWidgetItem(f"Rp {item['harga']:,.0f}"))

            if item.get("is_serial") == "Y":
                # Qty fixed 1 for serial
                self.table.setItem(i, 3, QTableWidgetItem("1"))
            else:
                spin_qty = QSpinBox()
                spin_qty.setValue(item["qty"])
                spin_qty.setMaximum(999)
                spin_qty.valueChanged.connect(lambda val, row=i: self.update_qty(row, val))
                self.table.setCellWidget(i, 3, spin_qty)

            self.table.setItem(i, 4, QTableWidgetItem(f"Rp {item['subtotal']:,.0f}"))

            btn_hapus = QPushButton("Hapus")
            btn_hapus.clicked.connect(lambda checked, row=i: self.remove_item(row))
            self.table.setCellWidget(i, 5, btn_hapus)

            self.total += item["subtotal"]

        self.hitung_total()
    
    def update_qty(self, row, qty):
        if 0 <= row < len(self.items):
            self.items[row]['qty'] = qty
            self.items[row]['subtotal'] = qty * self.items[row]['harga']
            self.refresh_table()
    
    def remove_item(self, row):
        del self.items[row]
        self.refresh_table()
    
    def hitung_total(self):
        diskon = float(self.txt_diskon.text() or 0)
        grand_total = self.total - diskon
        self.lbl_total.setText(f"Rp {grand_total:,.0f}")
        self.hitung_kembali()
    
    def hitung_kembali(self):
        diskon = float(self.txt_diskon.text() or 0)
        grand_total = self.total - diskon
        bayar = float(self.txt_bayar.text() or 0)
        kembali = bayar - grand_total
        self.lbl_kembali.setText(f"Rp {kembali:,.0f}")
    
    def bayar(self):
        if not self.items:
            QMessageBox.warning(self, "Peringatan", "Keranjang kosong!")
            return
        
        diskon = float(self.txt_diskon.text() or 0)
        grand_total = self.total - diskon
        bayar = float(self.txt_bayar.text() or 0)
        
        if bayar < grand_total:
            QMessageBox.warning(self, "Peringatan", "Uang bayar kurang!")
            return
        
        try:
            # Insert header
            db.execute("""
                INSERT INTO penjualan (no_faktur, tanggal, pelanggan_id, total, diskon, 
                grand_total, tunai, kembali, kas_id, operator)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                self.txt_no_faktur.text(),
                self.date_tanggal.date().toString("yyyy-MM-dd"),
                self.cmb_pelanggan.currentData(),
                self.total, diskon, grand_total,
                bayar, bayar - grand_total,
                self.cmb_kas.currentData(),
                'admin'
            ))
            
            penjualan_id = db.lastrowid
            
            # Insert details, stock, and mark IMEI sold
            for item in self.items:
                db.execute("""
                    INSERT INTO penjualan_detail (penjualan_id, barang_id, qty, harga, subtotal)
                    VALUES (%s, %s, %s, %s, %s)
                """, (penjualan_id, item['barang_id'], item['qty'], item['harga'], item['subtotal']))

                db.execute("""
                    UPDATE barang SET stok = stok - %s WHERE id = %s
                """, (item['qty'], item['barang_id']))

                current_stock = db.fetchone(
                    "SELECT stok FROM barang WHERE id = %s", (item['barang_id'],)
                )['stok']
                db.execute("""
                    INSERT INTO stok_history (barang_id, tipe, qty, stok_akhir, referensi, keterangan)
                    VALUES (%s, 'out', %s, %s, %s, 'Penjualan')
                """, (item['barang_id'], item['qty'], current_stock, self.txt_no_faktur.text()))

                # Tandai IMEI terjual
                for imei_id in item.get("imei_ids") or []:
                    db.execute("""
                        UPDATE imei SET status = 'sold', penjualan_id = %s
                        WHERE id = %s AND status = 'ready'
                    """, (penjualan_id, imei_id))

            if self.cmb_kas.currentData():
                db.execute("""
                    UPDATE kas SET saldo = saldo + %s WHERE id = %s
                """, (grand_total, self.cmb_kas.currentData()))
            
            QMessageBox.information(self, "Sukses", 
                f"Transaksi {self.txt_no_faktur.text()} berhasil!\n"
                f"Total: Rp {grand_total:,.0f}\n"
                f"Kembali: Rp {bayar - grand_total:,.0f}")
            
            # Print receipt option
            reply = QMessageBox.question(self, "Cetak Struk", "Cetak struk pembayaran?")
            if reply == QMessageBox.Yes:
                self.cetak_struk(grand_total, bayar, bayar - grand_total)
            
            self.accept()
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal menyimpan: {str(e)}")
    
    def cetak_struk(self, total, bayar, kembali):
        # TODO: Implement thermal printer support
        QMessageBox.information(self, "Cetak", "Fitur cetak struk akan segera hadir...")
