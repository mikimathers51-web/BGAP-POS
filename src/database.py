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
    """Folder aplikasi (untuk config), bukan lokasi database pengguna."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _get_data_dir():
    """Lokasi data yang writable dan tidak berada di Program Files."""
    if os.name == "nt":
        root = os.environ.get("APPDATA") or os.path.expanduser("~")
        path = os.path.join(root, "BGAP-POS")
    else:
        path = os.path.join(os.path.expanduser("~"), ".local", "share", "bgap-pos")
    os.makedirs(path, exist_ok=True)
    return path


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
        self._in_transaction = False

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
        db_path = os.path.join(_get_data_dir(), "bgap_pos.db")
        # Migrasi otomatis database v5 lama dari folder aplikasi, tanpa menimpa data v6.
        legacy_path = os.path.join(base, "bgap_pos.db")
        if not os.path.exists(db_path) and os.path.isfile(legacy_path):
            import shutil
            shutil.copy2(legacy_path, db_path)
        self.connection = sqlite3.connect(db_path, check_same_thread=False, timeout=30)
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("PRAGMA busy_timeout=30000")
        self.connection.row_factory = sqlite3.Row
        self.cursor = self.connection.cursor()
        self.cursor.execute("PRAGMA foreign_keys = ON")
        print(f"[OK] Connected to SQLite: {db_path}")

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
        print(f"[OK] Connected to MySQL database: {db_name}")

    def _adapt_sql(self, sql: str) -> str:
        if self.engine == "sqlite":
            return sql.replace("%s", "?")
        return sql

    def execute(self, query, params=None, commit=True):
        """Jalankan query. Pakai commit=False di dalam transaksi multi-langkah,
        lalu panggil db.commit() / db.rollback() sendiri."""
        sql = self._adapt_sql(query)
        self.cursor.execute(sql, params or ())
        if commit and not self._in_transaction:
            self.connection.commit()
        return self.cursor

    def commit(self):
        self.connection.commit()

    def rollback(self):
        try:
            self.connection.rollback()
        except Exception:
            pass

    @property
    def rowcount(self):
        return self.cursor.rowcount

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

        self._migrate()
        self._init_v6_tables()
        self._init_v65_tables()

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
        print("[OK] Database schema initialized")

    # (tabel, kolom, tipe_sqlite, tipe_mysql)
    _MIGRATIONS = [
        ("barang", "garansi_bulan", "INTEGER DEFAULT 0", "INT DEFAULT 0"),
        ("penjualan", "metode_bayar", "TEXT DEFAULT 'tunai'", "VARCHAR(30) DEFAULT 'tunai'"),
        ("penjualan", "status", "TEXT DEFAULT 'lunas'", "VARCHAR(20) DEFAULT 'lunas'"),
        ("penjualan", "jatuh_tempo", "TEXT", "DATE NULL"),
        ("penjualan", "catatan", "TEXT", "TEXT"),
        ("penjualan_detail", "harga_beli", "REAL DEFAULT 0", "DECIMAL(15,2) DEFAULT 0"),
        ("imei", "harga_jual", "REAL DEFAULT 0", "DECIMAL(15,2) DEFAULT 0"),
        ("imei", "tgl_jual", "TEXT", "DATETIME NULL"),
        ("imei", "garansi_sampai", "TEXT", "DATE NULL"),
        ("imei", "imei2", "TEXT", "VARCHAR(50) NULL"),
        ("imei", "serial_number", "TEXT", "VARCHAR(100) NULL"),
        ("barang", "brand", "TEXT", "VARCHAR(100) NULL"),
        ("barang", "model", "TEXT", "VARCHAR(150) NULL"),
        ("barang", "ram", "TEXT", "VARCHAR(30) NULL"),
        ("barang", "rom", "TEXT", "VARCHAR(30) NULL"),
        ("barang", "warna", "TEXT", "VARCHAR(50) NULL"),
        ("imei", "unit_cost", "REAL DEFAULT 0", "DECIMAL(15,2) DEFAULT 0"),
        ("imei", "supplier_id", "INTEGER", "INT NULL"),
        ("imei", "garansi_mulai", "TEXT", "DATE NULL"),
        ("imei", "lokasi", "TEXT DEFAULT 'Toko Utama'", "VARCHAR(100) DEFAULT 'Toko Utama'"),
        ("imei", "catatan_unit", "TEXT", "TEXT"),
    ]

    def _column_exists(self, table, column):
        if self.engine == "sqlite":
            cols = self.cursor.execute(f"PRAGMA table_info({table})").fetchall()
            return any(c[1] == column for c in cols)
        self.cursor.execute(
            "SELECT COUNT(*) AS cnt FROM information_schema.columns "
            "WHERE table_schema = DATABASE() AND table_name = %s AND column_name = %s",
            (table, column),
        )
        row = self.cursor.fetchone()
        return int(row["cnt"]) > 0

    def _migrate(self):
        """Tambah kolom baru ke database lama tanpa menghapus data."""
        for table, column, t_sqlite, t_mysql in self._MIGRATIONS:
            try:
                if not self._column_exists(table, column):
                    ddl = t_sqlite if self.engine == "sqlite" else t_mysql
                    self.cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")
            except Exception as e:
                print(f"Migrasi {table}.{column} dilewati: {e}")
        self.connection.commit()

    def _init_v6_tables(self):
        """Tabel ledger pembayaran dan audit; saldo lama tetap dipertahankan."""
        pk = "INTEGER PRIMARY KEY AUTOINCREMENT" if self.engine == "sqlite" else "INT AUTO_INCREMENT PRIMARY KEY"
        statements = [
            f"""CREATE TABLE IF NOT EXISTS pembayaran_hutang (
                id {pk}, supplier_id INTEGER NOT NULL, tanggal DATETIME DEFAULT CURRENT_TIMESTAMP,
                jumlah DECIMAL(15,2) NOT NULL, kas_id INTEGER, metode VARCHAR(30) DEFAULT 'tunai',
                referensi VARCHAR(100), catatan TEXT, operator VARCHAR(100), created_at DATETIME DEFAULT CURRENT_TIMESTAMP)""",
            f"""CREATE TABLE IF NOT EXISTS pembayaran_piutang (
                id {pk}, pelanggan_id INTEGER NOT NULL, tanggal DATETIME DEFAULT CURRENT_TIMESTAMP,
                jumlah DECIMAL(15,2) NOT NULL, kas_id INTEGER, metode VARCHAR(30) DEFAULT 'tunai',
                referensi VARCHAR(100), catatan TEXT, operator VARCHAR(100), created_at DATETIME DEFAULT CURRENT_TIMESTAMP)""",
            f"""CREATE TABLE IF NOT EXISTS kas_mutasi (
                id {pk}, tanggal DATETIME DEFAULT CURRENT_TIMESTAMP, kas_id INTEGER NOT NULL,
                tipe VARCHAR(20) NOT NULL, jumlah DECIMAL(15,2) NOT NULL,
                referensi VARCHAR(100), keterangan TEXT, operator VARCHAR(100))""",
            f"""CREATE TABLE IF NOT EXISTS audit_log (
                id {pk}, tanggal DATETIME DEFAULT CURRENT_TIMESTAMP, username VARCHAR(100),
                aksi VARCHAR(50) NOT NULL, modul VARCHAR(50), referensi VARCHAR(100), detail TEXT)""",
            f"""CREATE TABLE IF NOT EXISTS biaya_operasional (
                id {pk}, tanggal DATETIME DEFAULT CURRENT_TIMESTAMP, kategori VARCHAR(100) NOT NULL,
                keterangan TEXT NOT NULL, jumlah DECIMAL(15,2) NOT NULL, kas_id INTEGER NOT NULL,
                metode VARCHAR(30) DEFAULT 'tunai', referensi VARCHAR(100), operator VARCHAR(100))""",
        ]
        for sql in statements:
            self.cursor.execute(sql)
        self.connection.commit()

    def _init_v65_tables(self):
        """Tabel tambahan v6.5: unit HP, riwayat modal, PO, opname, garansi, sync outbox."""
        pk = "INTEGER PRIMARY KEY AUTOINCREMENT" if self.engine == "sqlite" else "BIGINT AUTO_INCREMENT PRIMARY KEY"
        statements = [
            f"""CREATE TABLE IF NOT EXISTS unit_cost_history (
                id {pk}, imei_id INTEGER NOT NULL, tanggal DATETIME DEFAULT CURRENT_TIMESTAMP,
                modal DECIMAL(15,2) NOT NULL, sumber VARCHAR(30), referensi VARCHAR(100),
                supplier_id INTEGER, catatan TEXT, operator VARCHAR(100))""",
            f"""CREATE TABLE IF NOT EXISTS purchase_order (
                id {pk}, no_po VARCHAR(50) UNIQUE NOT NULL, tanggal DATETIME DEFAULT CURRENT_TIMESTAMP,
                supplier_id INTEGER NOT NULL, status VARCHAR(20) DEFAULT 'draft', subtotal DECIMAL(15,2) DEFAULT 0,
                catatan TEXT, operator VARCHAR(100), approved_at DATETIME, received_at DATETIME)""",
            f"""CREATE TABLE IF NOT EXISTS purchase_order_detail (
                id {pk}, po_id INTEGER NOT NULL, barang_id INTEGER NOT NULL, qty INTEGER NOT NULL,
                harga DECIMAL(15,2) NOT NULL, diterima INTEGER DEFAULT 0, catatan TEXT)""",
            f"""CREATE TABLE IF NOT EXISTS stock_opname (
                id {pk}, no_opname VARCHAR(50) UNIQUE NOT NULL, tanggal DATETIME DEFAULT CURRENT_TIMESTAMP,
                status VARCHAR(20) DEFAULT 'draft', catatan TEXT, operator VARCHAR(100), closed_at DATETIME)""",
            f"""CREATE TABLE IF NOT EXISTS stock_opname_detail (
                id {pk}, opname_id INTEGER NOT NULL, barang_id INTEGER NOT NULL,
                stok_sistem INTEGER NOT NULL, stok_fisik INTEGER NOT NULL, selisih INTEGER NOT NULL,
                imei VARCHAR(50), catatan TEXT)""",
            f"""CREATE TABLE IF NOT EXISTS warranty_claim (
                id {pk}, no_klaim VARCHAR(50) UNIQUE NOT NULL, imei_id INTEGER NOT NULL,
                tanggal DATETIME DEFAULT CURRENT_TIMESTAMP, jenis VARCHAR(30) DEFAULT 'toko',
                keluhan TEXT NOT NULL, status VARCHAR(30) DEFAULT 'diajukan', status_sebelum VARCHAR(20),
                supplier_id INTEGER, tanggal_kirim DATETIME, tanggal_selesai DATETIME,
                hasil TEXT, biaya DECIMAL(15,2) DEFAULT 0, operator VARCHAR(100))""",
            f"""CREATE TABLE IF NOT EXISTS sync_outbox (
                id {pk}, entity VARCHAR(80) NOT NULL, entity_id VARCHAR(100) NOT NULL,
                operation VARCHAR(20) NOT NULL, payload TEXT NOT NULL,
                status VARCHAR(20) DEFAULT 'pending', created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                synced_at DATETIME, error TEXT)""",
            f"""CREATE TABLE IF NOT EXISTS sync_device (
                id {pk}, device_uuid VARCHAR(100) UNIQUE NOT NULL, device_name VARCHAR(150),
                platform VARCHAR(50), last_seen DATETIME, active VARCHAR(5) DEFAULT 'Y')""",
        ]
        for sql in statements:
            self.cursor.execute(sql)
        if self.engine == "mysql":
            # Status warranty memerlukan nilai tambahan di luar ENUM versi lama.
            self.cursor.execute("ALTER TABLE imei MODIFY status VARCHAR(20) DEFAULT 'ready'")
        self.connection.commit()

    def transaction(self):
        """Context manager transaksi atomik. Contoh: with db.transaction(): db.execute(..., commit=False)"""
        return _DatabaseTransaction(self)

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
            """
            CREATE TABLE IF NOT EXISTS retur_penjualan (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                no_retur TEXT UNIQUE NOT NULL,
                tanggal TEXT DEFAULT CURRENT_TIMESTAMP,
                penjualan_id INTEGER NOT NULL,
                barang_id INTEGER NOT NULL,
                imei_id INTEGER,
                imei TEXT,
                qty INTEGER NOT NULL,
                nilai REAL DEFAULT 0,
                modal REAL DEFAULT 0,
                alasan TEXT,
                kondisi TEXT,
                penyelesaian TEXT,
                uang_keluar REAL DEFAULT 0,
                piutang_dikurangi REAL DEFAULT 0,
                nilai_kredit REAL DEFAULT 0,
                kas_id INTEGER,
                catatan TEXT,
                operator TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (penjualan_id) REFERENCES penjualan(id),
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
            """
            CREATE TABLE IF NOT EXISTS retur_penjualan (
                id INT AUTO_INCREMENT PRIMARY KEY,
                no_retur VARCHAR(50) UNIQUE NOT NULL,
                tanggal DATETIME DEFAULT CURRENT_TIMESTAMP,
                penjualan_id INT NOT NULL,
                barang_id INT NOT NULL,
                imei_id INT NULL,
                imei VARCHAR(50) NULL,
                qty INT NOT NULL,
                nilai DECIMAL(15,2) DEFAULT 0,
                modal DECIMAL(15,2) DEFAULT 0,
                alasan VARCHAR(30),
                kondisi VARCHAR(20),
                penyelesaian VARCHAR(20),
                uang_keluar DECIMAL(15,2) DEFAULT 0,
                piutang_dikurangi DECIMAL(15,2) DEFAULT 0,
                nilai_kredit DECIMAL(15,2) DEFAULT 0,
                kas_id INT NULL,
                catatan TEXT,
                operator VARCHAR(50),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (penjualan_id) REFERENCES penjualan(id),
                FOREIGN KEY (barang_id) REFERENCES barang(id)
            )
            """,
        ]
        for t in tables:
            self.cursor.execute(t)
        self.connection.commit()


class _DatabaseTransaction:
    def __init__(self, database): self.database = database
    def __enter__(self):
        if self.database.engine == "mysql":
            self.database.connection.start_transaction()
        else:
            self.database.connection.execute("BEGIN")
        self.database._in_transaction = True
        return self.database
    def __exit__(self, exc_type, exc, tb):
        try:
            if exc_type is None: self.database.commit()
            else: self.database.rollback()
        finally:
            self.database._in_transaction = False
        return False


# Singleton
db = Database()
