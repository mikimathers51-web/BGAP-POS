from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from src.database import db
from src import session
from datetime import datetime, timedelta
from .imei_dialog import ImeiInputDialog

class PembelianDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Transaksi Pembelian")
        self.setGeometry(100, 100, 1000, 700)
        self.setModal(True)
        
        self.items = []  # Temporary storage for purchase items
        
        layout = QVBoxLayout()
        
        # Header info
        header_group = QGroupBox("Informasi Pembelian")
        header = QGridLayout()
        
        self.txt_no_faktur = QLineEdit(self.generate_no_faktur())
        self.txt_no_faktur.setReadOnly(True)
        
        self.date_tanggal = QDateEdit(QDate.currentDate())
        self.date_tanggal.setCalendarPopup(True)
        
        self.cmb_supplier = QComboBox()
        suppliers = db.fetchall("SELECT id, kode, nama FROM supplier ORDER BY nama")
        self.cmb_supplier.addItem("-- Pilih Supplier --", None)
        for s in suppliers:
            self.cmb_supplier.addItem(f"{s['kode']} - {s['nama']}", s['id'])
        
        self.cmb_pembayaran = QComboBox()
        self.cmb_pembayaran.addItems(["Cash", "Kredit 1 Minggu", "Kredit 2 Minggu", "Kredit 1 Bulan"])
        
        self.cmb_kas = QComboBox()
        kas = db.fetchall("SELECT id, kode, nama FROM kas")
        for k in kas:
            self.cmb_kas.addItem(f"{k['kode']} - {k['nama']}", k['id'])
        
        header.addWidget(QLabel("No. Faktur:"), 0, 0)
        header.addWidget(self.txt_no_faktur, 0, 1)
        header.addWidget(QLabel("Tanggal:"), 0, 2)
        header.addWidget(self.date_tanggal, 0, 3)
        
        header.addWidget(QLabel("Supplier:"), 1, 0)
        header.addWidget(self.cmb_supplier, 1, 1)
        header.addWidget(QLabel("Pembayaran:"), 1, 2)
        header.addWidget(self.cmb_pembayaran, 1, 3)
        
        header.addWidget(QLabel("Kas:"), 2, 0)
        header.addWidget(self.cmb_kas, 2, 1)
        
        header_group.setLayout(header)
        layout.addWidget(header_group)
        
        # Input barang
        input_group = QGroupBox("Input Barang")
        input_layout = QGridLayout()
        
        self.txt_kode_barang = QLineEdit()
        self.txt_kode_barang.setPlaceholderText("Scan barcode atau ketik kode/nama barang...")
        self.txt_kode_barang.returnPressed.connect(self.cari_barang)
        
        self.txt_qty = QLineEdit("1")
        self.txt_harga = QLineEdit("0")
        self.txt_diskon = QLineEdit("0")
        
        btn_add = QPushButton("➕ Tambah (Enter)")
        btn_add.clicked.connect(self.add_item)
        
        input_layout.addWidget(QLabel("Kode/Nama Barang:"), 0, 0)
        input_layout.addWidget(self.txt_kode_barang, 0, 1, 1, 3)
        
        input_layout.addWidget(QLabel("Qty:"), 1, 0)
        input_layout.addWidget(self.txt_qty, 1, 1)
        input_layout.addWidget(QLabel("Harga:"), 1, 2)
        input_layout.addWidget(self.txt_harga, 1, 3)
        input_layout.addWidget(QLabel("Diskon:"), 1, 4)
        input_layout.addWidget(self.txt_diskon, 1, 5)
        input_layout.addWidget(btn_add, 1, 6)
        
        input_group.setLayout(input_layout)
        layout.addWidget(input_group)
        
        # Table items
        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels(["Kode", "Nama Barang", "Qty", "Harga", "Diskon", "Subtotal", "Hapus"])
        layout.addWidget(self.table)
        
        # Footer
        footer = QHBoxLayout()
        
        total_group = QGroupBox("Total Pembelian")
        total_layout = QGridLayout()
        
        self.lbl_total = QLabel("Rp 0")
        self.lbl_total.setStyleSheet("font-size: 24px; font-weight: bold; color: #e74c3c;")
        
        self.txt_bayar = QLineEdit("0")
        self.txt_bayar.textChanged.connect(self.hitung_kembali)
        
        self.lbl_kembali = QLabel("Rp 0")
        self.lbl_kembali.setStyleSheet("font-size: 18px; color: #27ae60;")
        
        total_layout.addWidget(QLabel("TOTAL:"), 0, 0)
        total_layout.addWidget(self.lbl_total, 0, 1)
        total_layout.addWidget(QLabel("BAYAR:"), 1, 0)
        total_layout.addWidget(self.txt_bayar, 1, 1)
        total_layout.addWidget(QLabel("KEMBALI:"), 2, 0)
        total_layout.addWidget(self.lbl_kembali, 2, 1)
        
        total_group.setLayout(total_layout)
        footer.addWidget(total_group)
        
        # Action buttons
        btn_layout = QVBoxLayout()
        btn_simpan = QPushButton("💾 SIMPAN (F8)")
        btn_simpan.setStyleSheet("background: #27ae60; color: white; padding: 15px; font-size: 16px;")
        btn_simpan.clicked.connect(self.simpan)
        
        btn_batal = QPushButton("❌ BATAL (ESC)")
        btn_batal.setStyleSheet("background: #e74c3c; color: white; padding: 15px;")
        btn_batal.clicked.connect(self.reject)
        
        btn_layout.addWidget(btn_simpan)
        btn_layout.addWidget(btn_batal)
        footer.addLayout(btn_layout)
        
        layout.addLayout(footer)
        self.setLayout(layout)
        
        QShortcut(QKeySequence("F8"), self, activated=self.simpan)
    
    def generate_no_faktur(self):
        today = datetime.now().strftime("%y%m%d")
        last = db.fetchone(
            "SELECT no_faktur FROM pembelian WHERE no_faktur LIKE %s ORDER BY id DESC LIMIT 1",
            (f"PB-{today}%",)
        )
        if last:
            last_num = int(last['no_faktur'].split('-')[-1])
            new_num = last_num + 1
        else:
            new_num = 1
        return f"PB-{today}-{new_num:04d}"
    
    def cari_barang(self):
        keyword = self.txt_kode_barang.text()
        if not keyword:
            return
        
        # Try barcode first
        barang = db.fetchone(
            "SELECT * FROM barang WHERE barcode = %s OR kode = %s",
            (keyword, keyword)
        )
        
        if not barang:
            # Search by name
            results = db.fetchall(
                "SELECT * FROM barang WHERE nama LIKE %s LIMIT 1",
                (f"%{keyword}%",)
            )
            if results:
                barang = results[0]
        
        if barang:
            self.txt_kode_barang.setText(barang['kode'])
            self.txt_harga.setText(str(barang['harga_beli']))
            self.txt_qty.setFocus()
            self.txt_qty.selectAll()
        else:
            QMessageBox.warning(self, "Tidak Ditemukan", f"Barang '{keyword}' tidak ditemukan!")
    
    def add_item(self):
        kode = self.txt_kode_barang.text()
        if not kode:
            return

        barang = db.fetchone("SELECT * FROM barang WHERE kode = %s", (kode,))
        if not barang:
            QMessageBox.warning(self, "Error", "Barang tidak ditemukan!")
            return

        qty = int(self.txt_qty.text() or 0)
        if qty <= 0:
            QMessageBox.warning(self, "Error", "Qty harus lebih dari 0!")
            return

        harga = float(self.txt_harga.text() or 0)
        diskon = float(self.txt_diskon.text() or 0)
        subtotal = (qty * harga) - diskon

        serials = []
        is_serial = (barang.get("is_serial") or "N") == "Y"

        if is_serial:
            dlg = ImeiInputDialog(
                self,
                barang_id=barang["id"],
                barang_nama=barang["nama"],
                qty=qty,
            )
            if dlg.exec_() != QDialog.Accepted:
                return  # user batal → jangan tambah item
            serials = dlg.get_serials()
            if len(serials) != qty:
                QMessageBox.warning(self, "IMEI", "Jumlah IMEI tidak sesuai qty.")
                return

        item = {
            "barang_id": barang["id"],
            "kode": barang["kode"],
            "nama": barang["nama"],
            "qty": qty,
            "harga": harga,
            "diskon": diskon,
            "subtotal": subtotal,
            "is_serial": "Y" if is_serial else "N",
            "serials": serials,
        }

        self.items.append(item)
        self.refresh_table()
        self.clear_input()
    
    def refresh_table(self):
        self.table.setRowCount(len(self.items))
        total = 0
        
        for i, item in enumerate(self.items):
            self.table.setItem(i, 0, QTableWidgetItem(item['kode']))
            self.table.setItem(i, 1, QTableWidgetItem(item['nama']))
            self.table.setItem(i, 2, QTableWidgetItem(str(item['qty'])))
            self.table.setItem(i, 3, QTableWidgetItem(f"Rp {item['harga']:,.0f}"))
            self.table.setItem(i, 4, QTableWidgetItem(f"Rp {item['diskon']:,.0f}"))
            self.table.setItem(i, 5, QTableWidgetItem(f"Rp {item['subtotal']:,.0f}"))
            
            btn_hapus = QPushButton("Hapus")
            btn_hapus.clicked.connect(lambda checked, row=i: self.remove_item(row))
            self.table.setCellWidget(i, 6, btn_hapus)
            
            total += item['subtotal']
        
        self.lbl_total.setText(f"Rp {total:,.0f}")
        self.hitung_kembali()
    
    def remove_item(self, row):
        del self.items[row]
        self.refresh_table()
    
    def clear_input(self):
        self.txt_kode_barang.clear()
        self.txt_qty.setText("1")
        self.txt_harga.setText("0")
        self.txt_diskon.setText("0")
        self.txt_kode_barang.setFocus()
    
    def hitung_kembali(self):
        total = sum(item['subtotal'] for item in self.items)
        bayar = float(self.txt_bayar.text() or 0)
        kembali = bayar - total
        self.lbl_kembali.setText(f"Rp {kembali:,.0f}")
    
    def simpan(self):
        if not self.items:
            QMessageBox.warning(self, "Peringatan", "Belum ada item yang ditambahkan!")
            return
        
        if not self.cmb_supplier.currentData():
            QMessageBox.warning(self, "Peringatan", "Pilih supplier terlebih dahulu!")
            return
        
        try:
            with db.transaction():
                self._simpan_transaksi()
            QMessageBox.information(self, "Sukses", f"Pembelian {self.txt_no_faktur.text()} berhasil disimpan!")
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal menyimpan: {str(e)}")

    def _simpan_transaksi(self):
            total = sum(item['subtotal'] for item in self.items)
            bayar = float(self.txt_bayar.text() or 0)
            if bayar < 0:
                raise ValueError("Pembayaran tidak boleh negatif.")
            if bayar > total:
                raise ValueError("Pembayaran tidak boleh melebihi total pembelian.")
            sisa_hutang = max(0, total - bayar)
            status = 'lunas' if sisa_hutang <= 0 else 'hutang'
            
            # Insert header
            db.execute("""
                INSERT INTO pembelian (no_faktur, tanggal, supplier_id, total, grand_total, 
                pembayaran, kas_id, status, operator)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                self.txt_no_faktur.text(),
                self.date_tanggal.date().toString("yyyy-MM-dd"),
                self.cmb_supplier.currentData(),
                total, total,
                'cash' if 'Cash' in self.cmb_pembayaran.currentText() else 'kredit',
                self.cmb_kas.currentData(),
                status,
                session.get_username()
            ))
            
            pembelian_id = db.lastrowid
            
            # Insert details, stock, and IMEI
            for item in self.items:
                db.execute("""
                    INSERT INTO pembelian_detail (pembelian_id, barang_id, qty, harga, subtotal)
                    VALUES (%s, %s, %s, %s, %s)
                """, (pembelian_id, item['barang_id'], item['qty'], item['harga'], item['subtotal']))

                db.execute("""
                    UPDATE barang SET stok = stok + %s WHERE id = %s
                """, (item['qty'], item['barang_id']))

                current_stock = db.fetchone(
                    "SELECT stok FROM barang WHERE id = %s", (item['barang_id'],)
                )['stok']
                db.execute("""
                    INSERT INTO stok_history (barang_id, tipe, qty, stok_akhir, referensi, keterangan)
                    VALUES (%s, 'in', %s, %s, %s, 'Pembelian')
                """, (item['barang_id'], item['qty'], current_stock, self.txt_no_faktur.text()))

                # Simpan IMEI jika barang serial
                for unit in item.get("serials") or []:
                    # Kompatibilitas dengan data lama yang masih berupa string IMEI.
                    if isinstance(unit, str): unit = {"imei": unit}
                    db.execute("""
                        INSERT INTO imei (barang_id, imei, imei2, serial_number, status, pembelian_id)
                        VALUES (%s, %s, %s, %s, 'ready', %s)
                    """, (item['barang_id'], unit.get("imei"), unit.get("imei2"), unit.get("serial_number"), pembelian_id))

            if bayar > 0 and self.cmb_kas.currentData():
                db.execute("UPDATE kas SET saldo = saldo - %s WHERE id = %s", (bayar, self.cmb_kas.currentData()))
                db.execute("INSERT INTO kas_mutasi (kas_id,tipe,jumlah,referensi,keterangan,operator) VALUES (%s,'keluar',%s,%s,%s,%s)",
                           (self.cmb_kas.currentData(), bayar, self.txt_no_faktur.text(), "Pembayaran pembelian", session.get_username()))
            if sisa_hutang > 0:
                db.execute(
                    "UPDATE supplier SET saldo_hutang = COALESCE(saldo_hutang,0) + %s WHERE id = %s",
                    (sisa_hutang, self.cmb_supplier.currentData()),
                )



