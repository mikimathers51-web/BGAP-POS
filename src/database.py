import sys
import os
import sqlite3
from datetime import datetime

# Optional MySQL support
try:
    import mysql.connector
    from mysql.connector import Error as MySQLError
    HAS_MYSQL = True
except ImportError:
    HAS_MYSQL = False


def _get_base_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Database:
    """
    Database layer for BGAP POS.
    Default: SQLite (file bgap_pos.db next to the EXE / project root).
    Optional: MySQL if config.ini says engine=mysql and mysql-connector is installed.
    """

    def __init__(self):
        self.engine = "sqlite"
        self.connection = None
        self.cursor = None
        self._placeholder = "?"  # SQLite style

        self._load_config()
        self.connect()
        self.init_schema()

    def _load_config(self):
        import configparser
        self.config = configparser.ConfigParser()
        base = _get_base_dir()
        config_path = os.path.join(base, "config.ini")
        if not os.path.exists(config_path):
            config_path = "config.ini"
        self.config.read(config_path)

        if self.config.has_section("database"):
            engine = self.config["database"].get("engine", "sqlite").lower().strip()
            if engine == "mysql" and HAS_MYSQL:
                self.engine = "mysql"
                self._placeholder = "%s"

    def connect(self):
        if self.engine == "mysql":
            self._connect_mysql()
        else:
            self._connect_sqlite()

    def _connect_sqlite(self):
        base = _get_base_dir()
        db_path = os.path.join(base, "bgap_pos.db")
        self.connection = sqlite3.connect(db_path, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.cursor = self.connection.cursor()
        self.cursor.execute("PRAGMA foreign_keys = ON")
        print(f"✓ Connected to SQLite: {db_path}")

    def _connect_mysql(self):
        cfg = self.config["database"]
        self.connection = mysql.connector.connect(
            host=cfg.get("host", "localhost"),
            user=cfg.get("user", "root"),
            password=cfg.get("password", ""),
            port=int(cfg.get("port", 3306)),
        )
        self.cursor = self.connection.cursor(dictionary=True)
        db_name = cfg.get("database", "bgap_pos")
        self.cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{db_name}`")
        self.cursor.execute(f"USE `{db_name}`")
        self.connection.commit()
        print(f"✓ Connected to MySQL database: {db_name}")

    def _adapt_sql(self, sql: str) -> str:
        if self.engine == "sqlite":
            return sql.replace("%s", "?")
        return sql

    def execute(self, query, params=None):
        sql = self._adapt_sql(query)
        self.cursor.execute(sql, params or ())
        self.connection.commit()
        return self.cursor

    def fetchall(self, query, params=None):
        sql = self._adapt_sql(query)
        self.cursor.execute(sql, params or ())
        rows = self.cursor.fetchall()
        if self.engine == "sqlite":
            return [dict(r) for r in rows]
        return rows

    def fetchone(self, query, params=None):
        sql = self._adapt_sql(query)
        self.cursor.execute(sql, params or ())
        row = self.cursor.fetchone()
        if row is None:
            return None
        if self.engine == "sqlite":
            return dict(row)
        return row

    @property
    def lastrowid(self):
        return self.cursor.lastrowid

    def close(self):
        if self.connection:
            try:
                self.connection.close()
            except Exception:
                pass

    def init_schema(self):
        if self.engine == "sqlite":
            self._init_schema_sqlite()
        else:
            self._init_schema_mysql()

        row = self.fetchone("SELECT COUNT(*) as cnt FROM kasir WHERE username = %s", ("admin",))
        if row and int(row.get("cnt", 0)) == 0:
            self.execute(
                "INSERT INTO kasir (username, password, nama, level) VALUES (%s, %s, %s, %s)",
                ("admin", "admin", "Administrator", "admin"),
            )
            self.execute(
                "INSERT INTO kas (kode, nama, saldo) VALUES (%s, %s, %s)",
                ("KAS1", "Kas Utama", 0),
            )
        print("✓ Database schema initialized")

    def _init_schema_sqlite(self):
        tables = [
            """
            CREATE TABLE IF NOT EXISTS barang (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kode TEXT UNIQUE NOT NULL,
                barcode TEXT,
                nama TEXT NOT NULL,
                kategori TEXT,
                satuan TEXT DEFAULT 'PCS',
                harga_beli REAL DEFAULT 0,
                harga_jual REAL DEFAULT 0,
                stok INTEGER DEFAULT 0,
                stok_minimal INTEGER DEFAULT 0,
                supplier_id INTEGER,
                is_serial TEXT DEFAULT 'N',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS supplier (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kode TEXT UNIQUE NOT NULL,
                nama TEXT NOT NULL,
                alamat TEXT,
                telepon TEXT,
                saldo_hutang REAL DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS pelanggan (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kode TEXT UNIQUE NOT NULL,
                nama TEXT NOT NULL,
                alamat TEXT,
                telepon TEXT,
                saldo_piutang REAL DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS kasir (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                nama TEXT NOT NULL,
                level TEXT DEFAULT 'kasir',
                aktif TEXT DEFAULT 'Y',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS kas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kode TEXT UNIQUE NOT NULL,
                nama TEXT NOT NULL,
                saldo REAL DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS pembelian (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                no_faktur TEXT UNIQUE NOT NULL,
                tanggal TEXT DEFAULT CURRENT_TIMESTAMP,
                supplier_id INTEGER,
                total REAL DEFAULT 0,
                diskon REAL DEFAULT 0,
                grand_total REAL DEFAULT 0,
                pembayaran TEXT DEFAULT 'cash',
                jatuh_tempo TEXT,
                kas_id INTEGER,
                status TEXT DEFAULT 'lunas',
                operator TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS pembelian_detail (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pembelian_id INTEGER NOT NULL,
                barang_id INTEGER NOT NULL,
                qty INTEGER NOT NULL,
                harga REAL NOT NULL,
                subtotal REAL NOT NULL,
                FOREIGN KEY (pembelian_id) REFERENCES pembelian(id) ON DELETE CASCADE,
                FOREIGN KEY (barang_id) REFERENCES barang(id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS penjualan (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                no_faktur TEXT UNIQUE NOT NULL,
                tanggal TEXT DEFAULT CURRENT_TIMESTAMP,
                pelanggan_id INTEGER,
                total REAL DEFAULT 0,
                diskon REAL DEFAULT 0,
                ppn REAL DEFAULT 0,
                grand_total REAL DEFAULT 0,
                tunai REAL DEFAULT 0,
                kembali REAL DEFAULT 0,
                kas_id INTEGER,
                operator TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS penjualan_detail (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                penjualan_id INTEGER NOT NULL,
                barang_id INTEGER NOT NULL,
                qty INTEGER NOT NULL,
                harga REAL NOT NULL,
                subtotal REAL NOT NULL,
                FOREIGN KEY (penjualan_id) REFERENCES penjualan(id) ON DELETE CASCADE,
                FOREIGN KEY (barang_id) REFERENCES barang(id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS stok_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                barang_id INTEGER NOT NULL,
                tanggal TEXT DEFAULT CURRENT_TIMESTAMP,
                tipe TEXT NOT NULL,
                qty INTEGER NOT NULL,
                stok_awal INTEGER,
                stok_akhir INTEGER,
                referensi TEXT,
                keterangan TEXT,
                FOREIGN KEY (barang_id) REFERENCES barang(id)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS imei (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                barang_id INTEGER NOT NULL,
                imei TEXT UNIQUE NOT NULL,
                status TEXT DEFAULT 'ready',
                pembelian_id INTEGER,
                penjualan_id INTEGER,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (barang_id) REFERENCES barang(id)
            )
            """,
        ]
        for t in tables:
            self.cursor.execute(t)
        self.connection.commit()

    def _init_schema_mysql(self):
        tables = [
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
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
            )
            """,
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
            """
            CREATE TABLE IF NOT EXISTS kas (
                id INT AUTO_INCREMENT PRIMARY KEY,
                kode VARCHAR(50) UNIQUE NOT NULL,
                nama VARCHAR(255) NOT NULL,
                saldo DECIMAL(15,2) DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """,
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
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """,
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
                kas_id INT,
                operator VARCHAR(50),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS penjualan_detail (
                id INT AUTO_INCREMENT PRIMARY KEY,
                penjualan_id INT NOT NULL,
                barang_id INT NOT NULL,
                qty INT NOT NULL,
                harga DECIMAL(15,2) NOT NULL,
                subtotal DECIMAL(15,2) NOT NULL,
                FOREIGN KEY (penjualan_id) REFERENCES penjualan(id) ON DELETE CASCADE,
                FOREIGN KEY (barang_id) REFERENCES barang(id)
            )
            """,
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
            """,
            """
            CREATE TABLE IF NOT EXISTS imei (
                id INT AUTO_INCREMENT PRIMARY KEY,
                barang_id INT NOT NULL,
                imei VARCHAR(50) UNIQUE NOT NULL,
                status ENUM('ready','sold','return') DEFAULT 'ready',
                pembelian_id INT,
                penjualan_id INT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (barang_id) REFERENCES barang(id)
            )
            """,
        ]
        for t in tables:
            self.cursor.execute(t)
        self.connection.commit()


# Singleton
db = Database()
