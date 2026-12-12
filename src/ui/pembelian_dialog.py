from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from src.database import db
from datetime import datetime, timedelta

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
        harga = float(self.txt_harga.text() or 0)
        diskon = float(self.txt_diskon.text() or 0)
        subtotal = (qty * harga) - diskon
        
        item = {
            'barang_id': barang['id'],
            'kode': barang['kode'],
            'nama': barang['nama'],
            'qty': qty,
            'harga': harga,
            'diskon': diskon,
            'subtotal': subtotal,
            'is_serial': barang['is_serial']
        }
        
        self.items.append(item)
        self.refresh_table()
        self.clear_input()
        
        # If serial number item, open serial input
        if barang['is_serial'] == 'Y':
            self.input_serial(barang['id'], qty)
    
    def input_serial(self, barang_id, qty):
        dialog = SerialInputDialog(self, barang_id, qty)
        dialog.exec_()
    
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
            total = sum(item['subtotal'] for item in self.items)
            bayar = float(self.txt_bayar.text() or 0)
            status = 'lunas' if bayar >= total else 'hutang'
            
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
                'admin'  # TODO: Get from login session
            ))
            
            pembelian_id = db.cursor.lastrowid
            
            # Insert details and update stock
            for item in self.items:
                db.execute("""
                    INSERT INTO pembelian_detail (pembelian_id, barang_id, qty, harga, subtotal)
                    VALUES (%s, %s, %s, %s, %s)
                """, (pembelian_id, item['barang_id'], item['qty'], item['harga'], item['subtotal']))
                
                # Update stock
                db.execute("""
                    UPDATE barang SET stok = stok + %s WHERE id = %s
                """, (item['qty'], item['barang_id']))
                
                # Record stock history
                current_stock = db.fetchone("SELECT stok FROM barang WHERE id = %s", (item['barang_id'],))['stok']
                db.execute("""
                    INSERT INTO stok_history (barang_id, tipe, qty, stok_akhir, referensi, keterangan)
                    VALUES (%s, 'in', %s, %s, %s, 'Pembelian')
                """, (item['barang_id'], item['qty'], current_stock, self.txt_no_faktur.text()))
            
            # Update kas if cash
            if status == 'lunas':
                db.execute("""
                    UPDATE kas SET saldo = saldo - %s WHERE id = %s
                """, (total, self.cmb_kas.currentData()))
            
            QMessageBox.information(self, "Sukses", f"Pembelian {self.txt_no_faktur.text()} berhasil disimpan!")
            self.accept()
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal menyimpan: {str(e)}")


class SerialInputDialog(QDialog):
    """Dialog untuk input serial number/IMEI"""
    def __init__(self, parent=None, barang_id=None, qty=1):
        super().__init__(parent)
        self.barang_id = barang_id
        self.qty = qty
        self.serials = []
        
        self.setWindowTitle(f"Input Serial Number ({qty} unit)")
        self.setGeometry(300, 300, 400, 300)
        
        layout = QVBoxLayout()
        layout.addWidget(QLabel(f"Scan/Ketik {qty} serial number:"))
        
        self.txt_serial = QLineEdit()
        self.txt_serial.returnPressed = self.add_serial
        layout.addWidget(self.txt_serial)
        
        self.list_widget = QListWidget()
        layout.addWidget(self.list_widget)
        
        btn_done = QPushButton("Selesai")
        btn_done.clicked.connect(self.accept)
        layout.addWidget(btn_done)
        
        self.setLayout(layout)
    
    def add_serial(self):
        serial = self.txt_serial.text()
        if serial and len(self.serials) < self.qty:
            self.serials.append(serial)
            self.list_widget.addItem(serial)
            self.txt_serial.clear()
            self.txt_serial.setFocus()
