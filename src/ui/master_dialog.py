
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from src.database import db

class MasterBarangDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Master Data Barang")
        self.setGeometry(200, 200, 800, 600)
        self.setModal(True)
        
        layout = QVBoxLayout()
        
        # Form input
        form_group = QGroupBox("Input Data Barang")
        form = QGridLayout()
        
        self.txt_kode = QLineEdit()
        self.txt_barcode = QLineEdit()
        self.txt_nama = QLineEdit()
        self.txt_kategori = QLineEdit()
        self.txt_satuan = QLineEdit("PCS")
        self.txt_harga_beli = QLineEdit("0")
        self.txt_harga_jual = QLineEdit("0")
        self.txt_stok = QLineEdit("0")
        self.chk_serial = QCheckBox("Barang Serial/IMEI (HP, Laptop, dll)")
        self.spn_garansi = QSpinBox()
        self.spn_garansi.setRange(0, 60)
        self.spn_garansi.setSuffix(" bulan")
        self.spn_garansi.setSpecialValueText("Tanpa garansi")
        
        # Supplier combo
        self.cmb_supplier = QComboBox()
        suppliers = db.fetchall("SELECT id, nama FROM supplier ORDER BY nama")
        self.cmb_supplier.addItem("-- Pilih Supplier --", None)
        for s in suppliers:
            self.cmb_supplier.addItem(s['nama'], s['id'])
        
        form.addWidget(QLabel("Kode Barang:"), 0, 0)
        form.addWidget(self.txt_kode, 0, 1)
        form.addWidget(QLabel("Barcode:"), 0, 2)
        form.addWidget(self.txt_barcode, 0, 3)
        
        form.addWidget(QLabel("Nama Barang:"), 1, 0)
        form.addWidget(self.txt_nama, 1, 1, 1, 3)
        
        form.addWidget(QLabel("Kategori:"), 2, 0)
        form.addWidget(self.txt_kategori, 2, 1)
        form.addWidget(QLabel("Satuan:"), 2, 2)
        form.addWidget(self.txt_satuan, 2, 3)
        
        form.addWidget(QLabel("Harga Beli:"), 3, 0)
        form.addWidget(self.txt_harga_beli, 3, 1)
        form.addWidget(QLabel("Harga Jual:"), 3, 2)
        form.addWidget(self.txt_harga_jual, 3, 3)
        
        form.addWidget(QLabel("Stok Awal:"), 4, 0)
        form.addWidget(self.txt_stok, 4, 1)
        form.addWidget(QLabel("Supplier:"), 4, 2)
        form.addWidget(self.cmb_supplier, 4, 3)
        
        form.addWidget(QLabel("Garansi:"), 5, 0)
        form.addWidget(self.spn_garansi, 5, 1)
        form.addWidget(self.chk_serial, 6, 0, 1, 4)
        
        form_group.setLayout(form)
        layout.addWidget(form_group)
        
        # Buttons
        btn_layout = QHBoxLayout()
        btn_simpan = QPushButton("💾 Simpan (F8)")
        btn_simpan.setStyleSheet("background: #27ae60; color: white; padding: 10px;")
        btn_simpan.clicked.connect(self.simpan)
        
        btn_baru = QPushButton("🆕 Baru (F3)")
        btn_baru.clicked.connect(self.clear_form)
        
        btn_hapus = QPushButton("🗑️ Hapus (DEL)")
        btn_hapus.setStyleSheet("background: #e74c3c; color: white;")
        
        btn_layout.addWidget(btn_baru)
        btn_layout.addWidget(btn_simpan)
        btn_layout.addWidget(btn_hapus)
        layout.addLayout(btn_layout)
        
        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels(["Kode", "Barcode", "Nama", "Kategori", "Harga Jual", "Stok", "Serial"])
        self.table.itemClicked.connect(self.load_to_form)
        layout.addWidget(self.table)
        
        self.load_data()
        self.setLayout(layout)
        
        # Shortcuts
        QShortcut(QKeySequence("F8"), self, activated=self.simpan)
        QShortcut(QKeySequence("F3"), self, activated=self.clear_form)
    
    def load_data(self, filter_text=""):
        if filter_text:
            data = db.fetchall(
                "SELECT * FROM barang WHERE nama LIKE %s OR kode LIKE %s ORDER BY id DESC",
                (f"%{filter_text}%", f"%{filter_text}%")
            )
        else:
            data = db.fetchall("SELECT * FROM barang ORDER BY id DESC LIMIT 100")
        
        self.table.setRowCount(len(data))
        for i, row in enumerate(data):
            self.table.setItem(i, 0, QTableWidgetItem(row['kode']))
            self.table.setItem(i, 1, QTableWidgetItem(row['barcode'] or ''))
            self.table.setItem(i, 2, QTableWidgetItem(row['nama']))
            self.table.setItem(i, 3, QTableWidgetItem(row['kategori'] or ''))
            self.table.setItem(i, 4, QTableWidgetItem(f"Rp {row['harga_jual']:,.0f}"))
            self.table.setItem(i, 5, QTableWidgetItem(str(row['stok'])))
            self.table.setItem(i, 6, QTableWidgetItem("Ya" if row['is_serial'] == 'Y' else 'Tidak'))
    
    def load_to_form(self, item):
        kode = self.table.item(item.row(), 0).text()
        row = db.fetchone("SELECT * FROM barang WHERE kode = %s", (kode,))
        if not row:
            return
        self.txt_kode.setText(row['kode'] or '')
        self.txt_barcode.setText(row['barcode'] or '')
        self.txt_nama.setText(row['nama'] or '')
        self.txt_kategori.setText(row['kategori'] or '')
        self.txt_satuan.setText(row['satuan'] or 'PCS')
        self.txt_harga_beli.setText(str(int(float(row['harga_beli'] or 0))))
        self.txt_harga_jual.setText(str(int(float(row['harga_jual'] or 0))))
        self.txt_stok.setText(str(row['stok'] or 0))
        self.chk_serial.setChecked((row['is_serial'] or 'N') == 'Y')
        self.spn_garansi.setValue(int(row.get('garansi_bulan') or 0))
        idx = self.cmb_supplier.findData(row['supplier_id'])
        self.cmb_supplier.setCurrentIndex(idx if idx >= 0 else 0)

    def simpan(self):
        try:
            data = {
                'kode': self.txt_kode.text(),
                'barcode': self.txt_barcode.text(),
                'nama': self.txt_nama.text(),
                'kategori': self.txt_kategori.text(),
                'satuan': self.txt_satuan.text(),
                'harga_beli': float(self.txt_harga_beli.text() or 0),
                'harga_jual': float(self.txt_harga_jual.text() or 0),
                'stok': int(self.txt_stok.text() or 0),
                'supplier_id': self.cmb_supplier.currentData(),
                'is_serial': 'Y' if self.chk_serial.isChecked() else 'N',
                'garansi_bulan': self.spn_garansi.value(),
            }
            
            if not data['kode'] or not data['nama']:
                QMessageBox.warning(self, "Peringatan", "Kode dan Nama barang harus diisi!")
                return

            if data['is_serial'] == 'Y' and data['stok'] != 0:
                data['stok'] = 0  # stok barang serial hanya dari pembelian + input IMEI
                QMessageBox.information(
                    self, "Barang Serial",
                    "Stok awal barang serial diset 0. Tambah stok lewat menu Pembelian "
                    "(scan IMEI) agar stok dan IMEI selalu sinkron.")
            
            # Check if exists
            exists = db.fetchone("SELECT id FROM barang WHERE kode = %s", (data['kode'],))
            
            if exists:
                db.execute("""
                    UPDATE barang SET barcode=%s, nama=%s, kategori=%s, satuan=%s,
                    harga_beli=%s, harga_jual=%s, supplier_id=%s, is_serial=%s,
                    garansi_bulan=%s
                    WHERE kode=%s
                """, (data['barcode'], data['nama'], data['kategori'], data['satuan'],
                      data['harga_beli'], data['harga_jual'], data['supplier_id'],
                      data['is_serial'], data['garansi_bulan'], data['kode']))
                QMessageBox.information(self, "Sukses", "Data barang berhasil diupdate!")
            else:
                db.execute("""
                    INSERT INTO barang (kode, barcode, nama, kategori, satuan, harga_beli, harga_jual, stok, supplier_id, is_serial, garansi_bulan)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (data['kode'], data['barcode'], data['nama'], data['kategori'], data['satuan'],
                      data['harga_beli'], data['harga_jual'], data['stok'], data['supplier_id'], data['is_serial'],
                      data['garansi_bulan']))
                QMessageBox.information(self, "Sukses", "Data barang berhasil disimpan!")
            
            self.clear_form()
            self.load_data()
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal menyimpan data: {str(e)}")
    
    def clear_form(self):
        self.txt_kode.clear()
        self.txt_barcode.clear()
        self.txt_nama.clear()
        self.txt_kategori.clear()
        self.txt_harga_beli.setText("0")
        self.txt_harga_jual.setText("0")
        self.txt_stok.setText("0")
        self.chk_serial.setChecked(False)
        self.spn_garansi.setValue(0)
        self.cmb_supplier.setCurrentIndex(0)
        self.txt_kode.setFocus()


class MasterSupplierDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Master Data Supplier")
        self.setGeometry(200, 200, 600, 400)
        
        layout = QVBoxLayout()
        
        form = QGridLayout()
        self.txt_kode = QLineEdit()
        self.txt_nama = QLineEdit()
        self.txt_alamat = QTextEdit()
        self.txt_telepon = QLineEdit()
        
        form.addWidget(QLabel("Kode:"), 0, 0)
        form.addWidget(self.txt_kode, 0, 1)
        form.addWidget(QLabel("Nama:"), 1, 0)
        form.addWidget(self.txt_nama, 1, 1)
        form.addWidget(QLabel("Alamat:"), 2, 0)
        form.addWidget(self.txt_alamat, 2, 1)
        form.addWidget(QLabel("Telepon:"), 3, 0)
        form.addWidget(self.txt_telepon, 3, 1)
        
        layout.addLayout(form)
        
        btn = QPushButton("Simpan")
        btn.clicked.connect(self.simpan)
        layout.addWidget(btn)
        
        self.setLayout(layout)
    
    def simpan(self):
        db.execute(
            "INSERT INTO supplier (kode, nama, alamat, telepon) VALUES (%s, %s, %s, %s)",
            (self.txt_kode.text(), self.txt_nama.text(), self.txt_alamat.toPlainText(), self.txt_telepon.text())
        )
        QMessageBox.information(self, "Sukses", "Supplier tersimpan!")
        self.accept()


class MasterPelangganDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Master Data Pelanggan")
        self.setGeometry(200, 200, 600, 400)
        
        layout = QVBoxLayout()
        
        form = QGridLayout()
        self.txt_kode = QLineEdit()
        self.txt_nama = QLineEdit()
        self.txt_alamat = QTextEdit()
        self.txt_telepon = QLineEdit()
        
        form.addWidget(QLabel("Kode:"), 0, 0)
        form.addWidget(self.txt_kode, 0, 1)
        form.addWidget(QLabel("Nama:"), 1, 0)
        form.addWidget(self.txt_nama, 1, 1)
        form.addWidget(QLabel("Alamat:"), 2, 0)
        form.addWidget(self.txt_alamat, 2, 1)
        form.addWidget(QLabel("Telepon:"), 3, 0)
        form.addWidget(self.txt_telepon, 3, 1)
        
        layout.addLayout(form)
        
        btn = QPushButton("Simpan")
        btn.clicked.connect(self.simpan)
        layout.addWidget(btn)
        
        self.setLayout(layout)
    
    def simpan(self):
        db.execute(
            "INSERT INTO pelanggan (kode, nama, alamat, telepon) VALUES (%s, %s, %s, %s)",
            (self.txt_kode.text(), self.txt_nama.text(), self.txt_alamat.toPlainText(), self.txt_telepon.text())
        )
        QMessageBox.information(self, "Sukses", "Pelanggan tersimpan!")
        self.accept()
