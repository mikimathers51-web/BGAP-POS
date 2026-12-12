from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from .master_dialog import MasterBarangDialog, MasterSupplierDialog, MasterPelangganDialog
from .pembelian_dialog import PembelianDialog
from .penjualan_dialog import PenjualanDialog
from .imei_dialog import ImeiTrackingDialog

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("BGAP POS - Point of Sale System")
        self.setGeometry(100, 100, 1200, 700)
        
        # Create central widget and layout
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.layout = QVBoxLayout(self.central_widget)
        
        # Header
        header = QLabel("BGAP POS SYSTEM")
        header.setStyleSheet("font-size: 24px; font-weight: bold; padding: 10px; background-color: #2c3e50; color: white;")
        header.setAlignment(Qt.AlignCenter)
        self.layout.addWidget(header)
        
        # Tab widget
        self.tabs = QTabWidget()
        self.layout.addWidget(self.tabs)
        
        # Setup tabs
        self.setup_dashboard_tab()
        self.setup_master_tab()
        self.setup_transaksi_tab()
        self.setup_laporan_tab()
        
        # Status bar
        self.statusBar().showMessage("Ready | Database: SQLite (atau MySQL) | User: admin")
    
    def setup_dashboard_tab(self):
        widget = QWidget()
        layout = QVBoxLayout()
        
        # Quick stats
        stats_group = QGroupBox("Statistik Hari Ini")
        stats_layout = QHBoxLayout()
        
        self.lbl_penjualan = QLabel("Penjualan: Rp 0")
        self.lbl_pembelian = QLabel("Pembelian: Rp 0")
        self.lbl_transaksi = QLabel("Transaksi: 0")
        
        for lbl in [self.lbl_penjualan, self.lbl_pembelian, self.lbl_transaksi]:
            lbl.setStyleSheet("font-size: 16px; padding: 20px; background: #ecf0f1; border-radius: 5px;")
            stats_layout.addWidget(lbl)
        
        stats_group.setLayout(stats_layout)
        layout.addWidget(stats_group)
        
        # Quick actions
        actions_group = QGroupBox("Aksi Cepat")
        actions_layout = QHBoxLayout()
        
        btn_jual = QPushButton("🛒 Penjualan Baru")
        btn_jual.setStyleSheet("font-size: 14px; padding: 15px; background: #27ae60; color: white;")
        btn_jual.clicked.connect(self.open_penjualan)

        btn_beli = QPushButton("📦 Pembelian Baru")
        btn_beli.setStyleSheet("font-size: 14px; padding: 15px; background: #2980b9; color: white;")
        btn_beli.clicked.connect(self.open_pembelian)

        btn_barang = QPushButton("📋 Data Barang")
        btn_barang.setStyleSheet("font-size: 14px; padding: 15px; background: #8e44ad; color: white;")
        btn_barang.clicked.connect(lambda: self.open_master('barang'))

        btn_imei = QPushButton("📱 Tracking IMEI")
        btn_imei.setStyleSheet("font-size: 14px; padding: 15px; background: #16a085; color: white;")
        btn_imei.clicked.connect(self.open_imei_tracking)

        actions_layout.addWidget(btn_jual)
        actions_layout.addWidget(btn_beli)
        actions_layout.addWidget(btn_barang)
        actions_layout.addWidget(btn_imei)
        
        actions_group.setLayout(actions_layout)
        layout.addWidget(actions_group)
        
        widget.setLayout(layout)
        self.tabs.addTab(widget, "🏠 Dashboard")
    
    def setup_master_tab(self):
        widget = QWidget()
        layout = QVBoxLayout()
        
        # Toolbar
        toolbar = QHBoxLayout()
        
        btn_barang = QPushButton("Data Barang")
        btn_barang.clicked.connect(lambda: self.open_master('barang'))

        btn_supplier = QPushButton("Data Supplier")
        btn_supplier.clicked.connect(lambda: self.open_master('supplier'))

        btn_pelanggan = QPushButton("Data Pelanggan")
        btn_pelanggan.clicked.connect(lambda: self.open_master('pelanggan'))

        btn_imei = QPushButton("📱 Tracking IMEI")
        btn_imei.setStyleSheet("background:#16a085;color:white;")
        btn_imei.clicked.connect(self.open_imei_tracking)

        toolbar.addWidget(btn_barang)
        toolbar.addWidget(btn_supplier)
        toolbar.addWidget(btn_pelanggan)
        toolbar.addWidget(btn_imei)
        toolbar.addStretch()
        
        layout.addLayout(toolbar)
        
        # Table for displaying data
        self.master_table = QTableWidget()
        self.master_table.setColumnCount(6)
        self.master_table.setHorizontalHeaderLabels(["Kode", "Nama", "Kategori", "Harga Beli", "Harga Jual", "Stok"])
        layout.addWidget(self.master_table)
        
        # Load initial data
        self.load_barang_data()
        
        widget.setLayout(layout)
        self.tabs.addTab(widget, "📋 Master Data")
    
    def setup_transaksi_tab(self):
        widget = QWidget()
        layout = QVBoxLayout()
        
        btn_pembelian = QPushButton("📝 Transaksi Pembelian")
        btn_pembelian.setStyleSheet("padding: 20px; font-size: 16px;")
        btn_pembelian.clicked.connect(self.open_pembelian)
        
        btn_penjualan = QPushButton("🛒 Transaksi Penjualan (Kasir)")
        btn_penjualan.setStyleSheet("padding: 20px; font-size: 16px;")
        btn_penjualan.clicked.connect(self.open_penjualan)
        
        layout.addWidget(btn_pembelian)
        layout.addWidget(btn_penjualan)
        layout.addStretch()
        
        widget.setLayout(layout)
        self.tabs.addTab(widget, "💳 Transaksi")
    
    def setup_laporan_tab(self):
        widget = QWidget()
        layout = QVBoxLayout()
        layout.addWidget(QLabel("Laporan akan segera hadir..."))
        layout.addStretch()
        widget.setLayout(layout)
        self.tabs.addTab(widget, "📊 Laporan")
    
    def load_barang_data(self):
        from src.database import db
        data = db.fetchall("SELECT kode, nama, kategori, harga_beli, harga_jual, stok FROM barang ORDER BY id DESC LIMIT 100")
        
        self.master_table.setRowCount(len(data))
        for i, row in enumerate(data):
            self.master_table.setItem(i, 0, QTableWidgetItem(row['kode']))
            self.master_table.setItem(i, 1, QTableWidgetItem(row['nama']))
            self.master_table.setItem(i, 2, QTableWidgetItem(row['kategori'] or '-'))
            self.master_table.setItem(i, 3, QTableWidgetItem(f"Rp {row['harga_beli']:,.0f}"))
            self.master_table.setItem(i, 4, QTableWidgetItem(f"Rp {row['harga_jual']:,.0f}"))
            self.master_table.setItem(i, 5, QTableWidgetItem(str(row['stok'])))
    
    def open_master(self, jenis):
        if jenis == 'barang':
            dialog = MasterBarangDialog(self)
            dialog.exec_()
            self.load_barang_data()
        elif jenis == 'supplier':
            dialog = MasterSupplierDialog(self)
            dialog.exec_()
        elif jenis == 'pelanggan':
            dialog = MasterPelangganDialog(self)
            dialog.exec_()
    
    def open_pembelian(self):
        dialog = PembelianDialog(self)
        dialog.exec_()
        self.load_barang_data()

    def open_penjualan(self):
        dialog = PenjualanDialog(self)
        dialog.exec_()
        self.load_barang_data()

    def open_imei_tracking(self):
        dialog = ImeiTrackingDialog(self)
        dialog.exec_()
