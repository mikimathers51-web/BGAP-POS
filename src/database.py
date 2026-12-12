import mysql.connector
from mysql.connector import Error
import configparser
import os
from datetime import datetime

class Database:
    def __init__(self):
        self.config = configparser.ConfigParser()
        self.config.read('config.ini')
        self.connection = None
        self.cursor = None
        self.connect()
        self.init_schema()
    
    def connect(self):
        try:
            self.connection = mysql.connector.connect(
                host=self.config['database']['host'],
                user=self.config['database']['user'],
                password=self.config['database']['password'],
                port=self.config['database'].getint('port', 3306)
            )
            self.cursor = self.connection.cursor(dictionary=True)
            
            # Create database if not exists
            db_name = self.config['database']['database']
            self.cursor.execute(f"CREATE DATABASE IF NOT EXISTS {db_name}")
            self.cursor.execute(f"USE {db_name}")
            self.connection.commit()
            print(f"✓ Connected to MySQL database: {db_name}")
            
        except Error as e:
            print(f"Error connecting to MySQL: {e}")
            raise
    
    def init_schema(self):
        """Initialize database tables"""
        tables = [
            # Master Barang
            """
            CREATE TABLE IF NOT EXISTS barang (
                id INT AUTO_INCREMENT PRIMARY KEY,
                kode VARCHAR(50) UNIQUE NOT NULL,
                barcode VARCHAR(100),
                nama VARCHAR(255) NOT NULL,
                kategori VARCHAR(100),
                satuan VARCHAR(50) DEFAULT 'PCS',
                harga_beli DECIMAL(15,2) DEFAULT 0,
                harga_jual DECIMAL(15,2) DEFAULT 0,
                stok INT DEFAULT 0,
                stok_minimal INT DEFAULT 0,
                supplier_id INT,
                is_serial ENUM('Y','N') DEFAULT 'N',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                INDEX idx_kode (kode),
                INDEX idx_barcode (barcode),
                INDEX idx_nama (nama)
            )
            """,
            
            # Master Supplier
            """
            CREATE TABLE IF NOT EXISTS supplier (
                id INT AUTO_INCREMENT PRIMARY KEY,
                kode VARCHAR(50) UNIQUE NOT NULL,
                nama VARCHAR(255) NOT NULL,
                alamat TEXT,
                telepon VARCHAR(20),
                saldo_hutang DECIMAL(15,2) DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """,
            
            # Master Pelanggan
            """
            CREATE TABLE IF NOT EXISTS pelanggan (
                id INT AUTO_INCREMENT PRIMARY KEY,
                kode VARCHAR(50) UNIQUE NOT NULL,
                nama VARCHAR(255) NOT NULL,
                alamat TEXT,
                telepon VARCHAR(20),
                saldo_piutang DECIMAL(15,2) DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """,
            
            # Master Kasir/User
            """
            CREATE TABLE IF NOT EXISTS kasir (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(50) UNIQUE NOT NULL,
                password VARCHAR(255) NOT NULL,
                nama VARCHAR(255) NOT NULL,
                level ENUM('admin','kasir','gudang') DEFAULT 'kasir',
                aktif ENUM('Y','N') DEFAULT 'Y',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """,
            
            # Master Kas
            """
            CREATE TABLE IF NOT EXISTS kas (
                id INT AUTO_INCREMENT PRIMARY KEY,
                kode VARCHAR(50) UNIQUE NOT NULL,
                nama VARCHAR(255) NOT NULL,
                saldo DECIMAL(15,2) DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """,
            
            # Transaksi Pembelian (Header)
            """
            CREATE TABLE IF NOT EXISTS pembelian (
                id INT AUTO_INCREMENT PRIMARY KEY,
                no_faktur VARCHAR(50) UNIQUE NOT NULL,
                tanggal DATETIME DEFAULT CURRENT_TIMESTAMP,
                supplier_id INT,
                total DECIMAL(15,2) DEFAULT 0,
                diskon DECIMAL(15,2) DEFAULT 0,
                grand_total DECIMAL(15,2) DEFAULT 0,
                pembayaran ENUM('cash','kredit') DEFAULT 'cash',
                jatuh_tempo DATE NULL,
                kas_id INT,
                status ENUM('lunas','hutang') DEFAULT 'lunas',
                operator VARCHAR(50),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (supplier_id) REFERENCES supplier(id),
                FOREIGN KEY (kas_id) REFERENCES kas(id)
            )
            """,
            
            # Detail Pembelian
            """
            CREATE TABLE IF NOT EXISTS pembelian_detail (
                id INT AUTO_INCREMENT PRIMARY KEY,
                pembelian_id INT NOT NULL,
                barang_id INT NOT NULL,
                qty INT NOT NULL,
                harga DECIMAL(15,2) NOT NULL,
                subtotal DECIMAL(15,2) NOT NULL,
                FOREIGN KEY (pembelian_id) REFERENCES pembelian(id) ON DELETE CASCADE,
                FOREIGN KEY (barang_id) REFERENCES barang(id)
            )
            """,
            
            # Transaksi Penjualan (Header)
            """
            CREATE TABLE IF NOT EXISTS penjualan (
                id INT AUTO_INCREMENT PRIMARY KEY,
                no_faktur VARCHAR(50) UNIQUE NOT NULL,
                tanggal DATETIME DEFAULT CURRENT_TIMESTAMP,
                pelanggan_id INT NULL,
                total DECIMAL(15,2) DEFAULT 0,
                diskon DECIMAL(15,2) DEFAULT 0,
                ppn DECIMAL(15,2) DEFAULT 0,
                grand_total DECIMAL(15,2) DEFAULT 0,
                tunai DECIMAL(15,2) DEFAULT 0,
                kembali DECIMAL(15,2) DEFAULT 0,
                pembayaran ENUM('cash','kredit') DEFAULT 'cash',
                kas_id INT,
                operator VARCHAR(50),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (pelanggan_id) REFERENCES pelanggan(id),
                FOREIGN KEY (kas_id) REFERENCES kas(id)
            )
            """,
            
            # Detail Penjualan
            """
            CREATE TABLE IF NOT EXISTS penjualan_detail (
                id INT AUTO_INCREMENT PRIMARY KEY,
                penjualan_id INT NOT NULL,
                barang_id INT NOT NULL,
                qty INT NOT NULL,
                harga DECIMAL(15,2) NOT NULL,
                diskon DECIMAL(15,2) DEFAULT 0,
                subtotal DECIMAL(15,2) NOT NULL,
                FOREIGN KEY (penjualan_id) REFERENCES penjualan(id) ON DELETE CASCADE,
                FOREIGN KEY (barang_id) REFERENCES barang(id)
            )
            """,
            
            # Serial Number / IMEI Tracking
            """
            CREATE TABLE IF NOT EXISTS serial_number (
                id INT AUTO_INCREMENT PRIMARY KEY,
                barang_id INT NOT NULL,
                serial_no VARCHAR(100) NOT NULL,
                status ENUM('available','sold','returned') DEFAULT 'available',
                pembelian_id INT NULL,
                penjualan_id INT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (barang_id) REFERENCES barang(id),
                UNIQUE KEY unique_serial (barang_id, serial_no)
            )
            """,
            
            # Stok History (Kartu Stok)
            """
            CREATE TABLE IF NOT EXISTS stok_history (
                id INT AUTO_INCREMENT PRIMARY KEY,
                barang_id INT NOT NULL,
                tanggal DATETIME DEFAULT CURRENT_TIMESTAMP,
                tipe ENUM('in','out','adjustment') NOT NULL,
                qty INT NOT NULL,
                stok_awal INT,
                stok_akhir INT,
                referensi VARCHAR(100),
                keterangan TEXT,
                FOREIGN KEY (barang_id) REFERENCES barang(id)
            )
            """
        ]
        
        for table in tables:
            self.cursor.execute(table)
        
        # Insert default data
        self.cursor.execute("SELECT COUNT(*) as cnt FROM kasir WHERE username='admin'")
        if self.cursor.fetchone()['cnt'] == 0:
            self.cursor.execute(
                "INSERT INTO kasir (username, password, nama, level) VALUES ('admin', 'admin', 'Administrator', 'admin')"
            )
            self.cursor.execute(
                "INSERT INTO kas (kode, nama, saldo) VALUES ('KAS1', 'Kas Utama', 0)"
            )
        
        self.connection.commit()
        print("✓ Database schema initialized")
    
    def execute(self, query, params=None):
        """Execute query with params"""
        self.cursor.execute(query, params or ())
        self.connection.commit()
        return self.cursor
    
    def fetchall(self, query, params=None):
        """Fetch all results"""
        self.cursor.execute(query, params or ())
        return self.cursor.fetchall()
    
    def fetchone(self, query, params=None):
        """Fetch one result"""
        self.cursor.execute(query, params or ())
        return self.cursor.fetchone()
    
    def close(self):
        if self.connection:
            self.connection.close()

# Singleton instance
db = Database()
  
