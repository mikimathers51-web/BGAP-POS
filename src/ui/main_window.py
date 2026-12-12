from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from .master_dialog import MasterBarangDialog, MasterSupplierDialog, MasterPelangganDialog
from .pembelian_dialog import PembelianDialog
from .penjualan_dialog import PenjualanDialog
from .imei_dialog import ImeiTrackingDialog
from .settings_dialog import SettingsDialog
from .piutang_dialog import HutangPiutangDialog
from .retur_dialog import ReturPenjualanDialog
from .biaya_dialog import BiayaOperasionalDialog
from .phone_operations_dialog import PhoneOperationsDialog
from src.database import db
from src import session
from datetime import datetime, timedelta
from .chart_widget import SalesChart
from src.finance_service import laba_bersih, arus_kas

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("BGAP POS v6.5 - Phone Store Management System")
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
        user = session.get_nama()
        level = session.get_level()
        self.statusBar().showMessage(
            f"Ready | DB: SQLite | User: {user} ({level})"
        )
        self.apply_role_permissions()
        self.refresh_dashboard_stats()
    
    def setup_dashboard_tab(self):
        widget = QWidget()
        layout = QVBoxLayout()
        
        # Quick stats
        stats_group = QGroupBox("Statistik Hari Ini")
        stats_layout = QHBoxLayout()
        
        self.lbl_penjualan = QLabel("Penjualan: Rp 0")
        self.lbl_pembelian = QLabel("Pembelian: Rp 0")
        self.lbl_transaksi = QLabel("Transaksi: 0")
        self.lbl_stok_minim = QLabel("Stok menipis: 0")
        
        for lbl in [self.lbl_penjualan, self.lbl_pembelian, self.lbl_transaksi, self.lbl_stok_minim]:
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

        chart_group = QGroupBox("Grafik Penjualan 7 Hari Terakhir")
        chart_layout = QVBoxLayout(chart_group)
        self.sales_chart = SalesChart()
        chart_layout.addWidget(self.sales_chart)
        layout.addWidget(chart_group)
        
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

        btn_retur = QPushButton("↩️ Retur Penjualan")
        btn_retur.setStyleSheet("padding: 20px; font-size: 16px;")
        btn_retur.clicked.connect(self.open_retur)
        layout.addWidget(btn_retur)

        btn_hp = QPushButton("💰 Hutang & Piutang")
        btn_hp.setStyleSheet("padding: 20px; font-size: 16px;")
        btn_hp.clicked.connect(self.open_hutang_piutang)
        layout.addWidget(btn_hp)

        btn_biaya = QPushButton("💸 Biaya Operasional")
        btn_biaya.setStyleSheet("padding: 20px; font-size: 16px;")
        btn_biaya.clicked.connect(self.open_biaya_operasional)
        layout.addWidget(btn_biaya)

        btn_hp_ops = QPushButton("📱 Operasional Unit HP / PO / Opname / Garansi")
        btn_hp_ops.setStyleSheet("padding: 20px; font-size: 16px;")
        btn_hp_ops.clicked.connect(self.open_phone_operations_info)
        layout.addWidget(btn_hp_ops)

        btn_set = QPushButton("⚙️ Pengaturan")
        btn_set.setStyleSheet("padding: 20px; font-size: 16px;")
        btn_set.clicked.connect(self.open_settings)
        layout.addWidget(btn_set)

        layout.addStretch()
        
        widget.setLayout(layout)
        self.tabs.addTab(widget, "💳 Transaksi")
    
    def setup_laporan_tab(self):
        widget = QWidget()
        layout = QVBoxLayout()

        filter_row = QHBoxLayout()
        filter_row.addWidget(QLabel("Dari:"))
        self.lap_dari = QDateEdit(QDate.currentDate().addDays(-7))
        self.lap_dari.setCalendarPopup(True)
        filter_row.addWidget(self.lap_dari)

        filter_row.addWidget(QLabel("Sampai:"))
        self.lap_sampai = QDateEdit(QDate.currentDate())
        self.lap_sampai.setCalendarPopup(True)
        filter_row.addWidget(self.lap_sampai)

        btn_gen = QPushButton("Tampilkan Laporan")
        btn_gen.setStyleSheet("background:#2980b9;color:white;padding:8px 14px;")
        btn_gen.clicked.connect(self.generate_laporan)
        filter_row.addWidget(btn_gen)
        filter_row.addStretch()
        layout.addLayout(filter_row)

        # Summary cards
        self.lap_summary = QLabel("Pilih rentang tanggal lalu klik Tampilkan Laporan.")
        self.lap_summary.setStyleSheet(
            "font-size:14px;padding:12px;background:#ecf0f1;border-radius:6px;"
        )
        self.lap_summary.setWordWrap(True)
        layout.addWidget(self.lap_summary)

        self.lap_table = QTableWidget()
        self.lap_table.setAlternatingRowColors(True)
        self.lap_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        layout.addWidget(self.lap_table)

        # Extra reports
        extra = QHBoxLayout()
        btn_stok = QPushButton("Laporan Stok")
        btn_stok.clicked.connect(self.laporan_stok)
        btn_imei = QPushButton("Ringkasan IMEI")
        btn_imei.clicked.connect(self.laporan_imei)
        btn_laba = QPushButton("Laba Kotor (periode)")
        btn_laba.clicked.connect(self.laporan_laba)
        btn_garansi = QPushButton("Garansi HP")
        btn_garansi.clicked.connect(self.laporan_garansi)
        btn_net = QPushButton("Laba Bersih")
        btn_net.clicked.connect(self.laporan_laba_bersih)
        btn_cash = QPushButton("Arus Kas")
        btn_cash.clicked.connect(self.laporan_arus_kas)
        btn_pdf = QPushButton("Ekspor PDF")
        btn_pdf.clicked.connect(lambda: self.export_laporan("pdf"))
        btn_xlsx = QPushButton("Ekspor Excel")
        btn_xlsx.clicked.connect(lambda: self.export_laporan("xlsx"))
        extra.addWidget(btn_stok)
        extra.addWidget(btn_imei)
        extra.addWidget(btn_laba)
        extra.addWidget(btn_garansi)
        extra.addWidget(btn_net)
        extra.addWidget(btn_cash)
        extra.addWidget(btn_pdf)
        extra.addWidget(btn_xlsx)
        extra.addStretch()
        layout.addLayout(extra)

        widget.setLayout(layout)
        self.tabs.addTab(widget, "📊 Laporan")

    def export_laporan(self, format_file):
        from PyQt5.QtWidgets import QFileDialog, QMessageBox
        from src.report_export import table_snapshot, export_pdf, export_xlsx
        headers, rows = table_snapshot(self.lap_table)
        if not headers or not rows:
            QMessageBox.information(self, "Ekspor laporan", "Tampilkan laporan terlebih dahulu.")
            return
        if format_file == "pdf":
            path, _ = QFileDialog.getSaveFileName(self, "Simpan laporan PDF", "laporan_bgap.pdf", "PDF (*.pdf)")
        else:
            path, _ = QFileDialog.getSaveFileName(self, "Simpan laporan Excel", "laporan_bgap.xlsx", "Excel (*.xlsx)")
        if not path: return
        try:
            title = "Laporan BGAP POS"
            (export_pdf if format_file == "pdf" else export_xlsx)(path, title, headers, rows)
            QMessageBox.information(self, "Ekspor berhasil", f"Laporan tersimpan:\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "Ekspor gagal", str(e))

    def refresh_dashboard_stats(self):
        today = datetime.now().strftime("%Y-%m-%d")
        try:
            jual = db.fetchone(
                """
                SELECT COALESCE(SUM(grand_total),0) as total, COUNT(*) as cnt
                FROM penjualan WHERE date(tanggal) = %s
                """,
                (today,),
            )
            beli = db.fetchone(
                """
                SELECT COALESCE(SUM(grand_total),0) as total
                FROM pembelian WHERE date(tanggal) = %s
                """,
                (today,),
            )
            retur = db.fetchone(
                "SELECT COALESCE(SUM(nilai),0) as total FROM retur_penjualan WHERE date(tanggal) = %s",
                (today,),
            )
            retur_total = float(retur["total"] or 0)
            bersih = float(jual['total'] or 0) - retur_total
            teks = f"Penjualan: Rp {bersih:,.0f}"
            if retur_total:
                teks += f"  (retur Rp {retur_total:,.0f})"
            self.lbl_penjualan.setText(teks)
            self.lbl_pembelian.setText(f"Pembelian: Rp {float(beli['total'] or 0):,.0f}")
            self.lbl_transaksi.setText(f"Transaksi: {int(jual['cnt'] or 0)}")
            low = db.fetchone("SELECT COUNT(*) AS cnt FROM barang WHERE COALESCE(stok,0) <= COALESCE(stok_minimal,0)")
            self.lbl_stok_minim.setText(f"Stok menipis: {int((low or {}).get('cnt') or 0)}")
            if self._db_is_sqlite():
                chart_sql = "SELECT date(tanggal) AS hari, COALESCE(SUM(grand_total),0) AS total FROM penjualan WHERE date(tanggal)>=date('now','-6 day') GROUP BY date(tanggal) ORDER BY hari"
            else:
                chart_sql = "SELECT DATE(tanggal) AS hari, COALESCE(SUM(grand_total),0) AS total FROM penjualan WHERE DATE(tanggal)>=DATE_SUB(CURDATE(), INTERVAL 6 DAY) GROUP BY DATE(tanggal) ORDER BY hari"
            chart_rows=db.fetchall(chart_sql)
            by_day={r['hari']:float(r['total'] or 0) for r in chart_rows}
            from datetime import date, timedelta
            self.sales_chart.set_values([((date.today()-timedelta(days=i)).strftime('%d/%m'),by_day.get((date.today()-timedelta(days=i)).strftime('%Y-%m-%d'),0)) for i in range(6,-1,-1)])
        except Exception:
            pass

    def generate_laporan(self):
        dari = self.lap_dari.date().toString("yyyy-MM-dd")
        sampai = self.lap_sampai.date().toString("yyyy-MM-dd")

        rows = db.fetchall(
            """
            SELECT no_faktur, tanggal, grand_total, tunai, kembali, operator
            FROM penjualan
            WHERE date(tanggal) BETWEEN %s AND %s
            ORDER BY tanggal DESC, id DESC
            """,
            (dari, sampai),
        )

        total = sum(float(r["grand_total"] or 0) for r in rows)
        retur = db.fetchone(
            "SELECT COALESCE(SUM(nilai),0) as t, COUNT(*) as c FROM retur_penjualan "
            "WHERE date(tanggal) BETWEEN %s AND %s", (dari, sampai))
        retur_total = float(retur["t"] or 0)
        teks = (f"Periode {dari} s/d {sampai} — {len(rows)} transaksi — "
                f"Total penjualan: Rp {total:,.0f}")
        if retur_total:
            teks += (f" − Retur ({int(retur['c'])}x): Rp {retur_total:,.0f}")
        teks += f" = <b>Penjualan bersih: Rp {total - retur_total:,.0f}</b>"
        self.lap_summary.setText(teks)

        self.lap_table.setColumnCount(6)
        self.lap_table.setHorizontalHeaderLabels(
            ["No Faktur", "Tanggal", "Total", "Tunai", "Kembali", "Kasir"]
        )
        self.lap_table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            self.lap_table.setItem(i, 0, QTableWidgetItem(r["no_faktur"] or ""))
            self.lap_table.setItem(i, 1, QTableWidgetItem(str(r["tanggal"] or "")[:19]))
            self.lap_table.setItem(i, 2, QTableWidgetItem(f"Rp {float(r['grand_total'] or 0):,.0f}"))
            self.lap_table.setItem(i, 3, QTableWidgetItem(f"Rp {float(r['tunai'] or 0):,.0f}"))
            self.lap_table.setItem(i, 4, QTableWidgetItem(f"Rp {float(r['kembali'] or 0):,.0f}"))
            self.lap_table.setItem(i, 5, QTableWidgetItem(r["operator"] or ""))
        self.lap_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)

    def laporan_stok(self):
        rows = db.fetchall(
            """
            SELECT kode, nama, kategori, stok, stok_minimal, harga_beli, harga_jual
            FROM barang ORDER BY nama
            """
        )
        self.lap_summary.setText(f"Laporan stok — {len(rows)} item")
        self.lap_table.setColumnCount(7)
        self.lap_table.setHorizontalHeaderLabels(
            ["Kode", "Nama", "Kategori", "Stok", "Min", "H.Beli", "H.Jual"]
        )
        self.lap_table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            self.lap_table.setItem(i, 0, QTableWidgetItem(r["kode"] or ""))
            self.lap_table.setItem(i, 1, QTableWidgetItem(r["nama"] or ""))
            self.lap_table.setItem(i, 2, QTableWidgetItem(r["kategori"] or "-"))
            stok_item = QTableWidgetItem(str(r["stok"] or 0))
            if (r["stok"] or 0) <= (r["stok_minimal"] or 0):
                stok_item.setForeground(QColor("#e74c3c"))
            self.lap_table.setItem(i, 3, stok_item)
            self.lap_table.setItem(i, 4, QTableWidgetItem(str(r["stok_minimal"] or 0)))
            self.lap_table.setItem(i, 5, QTableWidgetItem(f"Rp {float(r['harga_beli'] or 0):,.0f}"))
            self.lap_table.setItem(i, 6, QTableWidgetItem(f"Rp {float(r['harga_jual'] or 0):,.0f}"))
        self.lap_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)

    def laporan_imei(self):
        stats = db.fetchall("SELECT status, COUNT(*) as cnt FROM imei GROUP BY status")
        rows = db.fetchall(
            """
            SELECT i.imei, i.imei2, i.serial_number, i.status, b.kode, b.nama,
                   i.harga_jual, i.garansi_sampai, i.created_at
            FROM imei i JOIN barang b ON b.id = i.barang_id
            ORDER BY i.id DESC LIMIT 500
            """
        )
        parts = [f"{x['status']}: {x['cnt']}" for x in stats]
        self.lap_summary.setText("Ringkasan IMEI — " + (" | ".join(parts) if parts else "kosong"))
        headers = ["IMEI 1", "IMEI 2", "Serial Number", "Status", "Kode", "Nama", "Harga Jual", "Garansi Sampai", "Tgl Input"]
        self.lap_table.setColumnCount(len(headers))
        self.lap_table.setHorizontalHeaderLabels(headers)
        self.lap_table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            values = [r.get("imei"), r.get("imei2"), r.get("serial_number"), r.get("status"),
                      r.get("kode"), r.get("nama"), f"Rp {float(r.get('harga_jual') or 0):,.0f}",
                      r.get("garansi_sampai"), str(r.get("created_at") or "")[:19]]
            for j, value in enumerate(values):
                self.lap_table.setItem(i, j, QTableWidgetItem(str(value or "-")))
        self.lap_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.Stretch)

    def laporan_garansi(self):
        """Daftar unit yang masih bergaransi atau masa garansinya segera berakhir."""
        today = datetime.now().strftime("%Y-%m-%d")
        if self._db_is_sqlite():
            sql = """
                SELECT i.imei, i.imei2, i.serial_number, i.status, b.kode, b.nama,
                       i.tgl_jual, i.garansi_sampai,
                       CASE WHEN date(i.garansi_sampai) < date(?) THEN 'Kedaluwarsa'
                            WHEN date(i.garansi_sampai) <= date(?, '+30 day') THEN 'Segera berakhir'
                            ELSE 'Aktif' END AS status_garansi
                FROM imei i JOIN barang b ON b.id = i.barang_id
                WHERE i.tgl_jual IS NOT NULL AND i.garansi_sampai IS NOT NULL
                ORDER BY date(i.garansi_sampai) ASC LIMIT 1000
            """
        else:
            sql = """
                SELECT i.imei, i.imei2, i.serial_number, i.status, b.kode, b.nama,
                       i.tgl_jual, i.garansi_sampai,
                       CASE WHEN DATE(i.garansi_sampai) < DATE(%s) THEN 'Kedaluwarsa'
                            WHEN DATE(i.garansi_sampai) <= DATE_ADD(DATE(%s), INTERVAL 30 DAY) THEN 'Segera berakhir'
                            ELSE 'Aktif' END AS status_garansi
                FROM imei i JOIN barang b ON b.id = i.barang_id
                WHERE i.tgl_jual IS NOT NULL AND i.garansi_sampai IS NOT NULL
                ORDER BY DATE(i.garansi_sampai) ASC LIMIT 1000
            """
        rows = db.fetchall(sql, (today, today))
        expired = sum(1 for r in rows if r.get("status_garansi") == "Kedaluwarsa")
        soon = sum(1 for r in rows if r.get("status_garansi") == "Segera berakhir")
        self.lap_summary.setText(f"Garansi tercatat: {len(rows)} unit | Kedaluwarsa: {expired} | Segera berakhir (30 hari): {soon}")
        headers = ["IMEI 1", "IMEI 2", "Serial Number", "Status Unit", "Kode", "Nama HP", "Tgl Jual", "Garansi Sampai", "Status Garansi"]
        self.lap_table.setColumnCount(len(headers)); self.lap_table.setHorizontalHeaderLabels(headers)
        self.lap_table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            vals = [r.get("imei"), r.get("imei2"), r.get("serial_number"), r.get("status"), r.get("kode"),
                    r.get("nama"), r.get("tgl_jual"), r.get("garansi_sampai"), r.get("status_garansi")]
            for j, value in enumerate(vals):
                item = QTableWidgetItem(str(value or "-"))
                if j == 8 and value == "Kedaluwarsa": item.setForeground(QColor("#e74c3c"))
                elif j == 8 and value == "Segera berakhir": item.setForeground(QColor("#d68910"))
                self.lap_table.setItem(i, j, item)
        self.lap_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.Stretch)

    @staticmethod
    def _db_is_sqlite():
        return getattr(db, "engine", "sqlite") == "sqlite"

    def laporan_laba(self):
        dari = self.lap_dari.date().toString("yyyy-MM-dd")
        sampai = self.lap_sampai.date().toString("yyyy-MM-dd")
        rows = db.fetchall(
            """
            SELECT pd.barang_id, b.kode, b.nama,
                   SUM(pd.qty) as qty,
                   SUM(pd.subtotal) as penjualan,
                   SUM(pd.qty * CASE WHEN COALESCE(pd.harga_beli,0) > 0 THEN pd.harga_beli ELSE b.harga_beli END) as modal
            FROM penjualan_detail pd
            JOIN penjualan p ON p.id = pd.penjualan_id
            JOIN barang b ON b.id = pd.barang_id
            WHERE date(p.tanggal) BETWEEN %s AND %s
            GROUP BY pd.barang_id, b.kode, b.nama
            ORDER BY penjualan DESC
            """,
            (dari, sampai),
        )
        # koreksi retur pada periode yang sama
        retur_rows = db.fetchall(
            """
            SELECT r.barang_id, b.kode, b.nama, SUM(r.qty) as qty,
                   SUM(r.nilai) as nilai, SUM(r.modal) as modal
            FROM retur_penjualan r JOIN barang b ON b.id = r.barang_id
            WHERE date(r.tanggal) BETWEEN %s AND %s
            GROUP BY r.barang_id, b.kode, b.nama
            """,
            (dari, sampai),
        )
        by_id = {r["barang_id"]: dict(r) for r in rows}
        for rr in retur_rows:
            row = by_id.get(rr["barang_id"])
            if row is None:
                row = {"barang_id": rr["barang_id"], "kode": rr["kode"], "nama": rr["nama"],
                       "qty": 0, "penjualan": 0, "modal": 0}
                by_id[rr["barang_id"]] = row
            row["qty"] = float(row["qty"] or 0) - float(rr["qty"] or 0)
            row["penjualan"] = float(row["penjualan"] or 0) - float(rr["nilai"] or 0)
            row["modal"] = float(row["modal"] or 0) - float(rr["modal"] or 0)
        rows = sorted(by_id.values(), key=lambda r: float(r["penjualan"] or 0), reverse=True)

        total_jual = sum(float(r["penjualan"] or 0) for r in rows)
        total_modal = sum(float(r["modal"] or 0) for r in rows)
        laba = total_jual - total_modal
        self.lap_summary.setText(
            f"Laba kotor {dari} s/d {sampai} (sudah dikurangi retur) — "
            f"Penjualan Rp {total_jual:,.0f} − Modal Rp {total_modal:,.0f} = "
            f"<b>Laba Rp {laba:,.0f}</b>"
        )
        self.lap_table.setColumnCount(6)
        self.lap_table.setHorizontalHeaderLabels(
            ["Kode", "Nama", "Qty", "Penjualan", "Modal", "Laba"]
        )
        self.lap_table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            jual = float(r["penjualan"] or 0)
            modal = float(r["modal"] or 0)
            self.lap_table.setItem(i, 0, QTableWidgetItem(r["kode"] or ""))
            self.lap_table.setItem(i, 1, QTableWidgetItem(r["nama"] or ""))
            self.lap_table.setItem(i, 2, QTableWidgetItem(str(int(r["qty"] or 0))))
            self.lap_table.setItem(i, 3, QTableWidgetItem(f"Rp {jual:,.0f}"))
            self.lap_table.setItem(i, 4, QTableWidgetItem(f"Rp {modal:,.0f}"))
            self.lap_table.setItem(i, 5, QTableWidgetItem(f"Rp {jual - modal:,.0f}"))
        self.lap_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)

    def laporan_laba_bersih(self):
        dari=self.lap_dari.date().toString("yyyy-MM-dd"); sampai=self.lap_sampai.date().toString("yyyy-MM-dd")
        d=laba_bersih(dari,sampai)
        self.lap_summary.setText(f"Periode {dari} s/d {sampai} | Penjualan bersih Rp {d['penjualan_bersih']:,.0f} | HPP Rp {d['hpp_bersih']:,.0f} | Laba kotor Rp {d['laba_kotor']:,.0f} | Biaya Rp {d['biaya_operasional']:,.0f} | <b>LABA BERSIH Rp {d['laba_bersih']:,.0f}</b>")
        vals=[("Penjualan bersih",d['penjualan_bersih']),("HPP",d['hpp_bersih']),("Laba kotor",d['laba_kotor']),("Biaya operasional",d['biaya_operasional']),("Laba bersih",d['laba_bersih'])]
        self.lap_table.setColumnCount(2); self.lap_table.setHorizontalHeaderLabels(["Komponen","Jumlah"]); self.lap_table.setRowCount(len(vals))
        for i,(k,v) in enumerate(vals): self.lap_table.setItem(i,0,QTableWidgetItem(k)); self.lap_table.setItem(i,1,QTableWidgetItem(f"Rp {v:,.0f}"))
        self.lap_table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)

    def laporan_arus_kas(self):
        dari=self.lap_dari.date().toString("yyyy-MM-dd"); sampai=self.lap_sampai.date().toString("yyyy-MM-dd")
        d=arus_kas(dari,sampai)
        self.lap_summary.setText(f"Periode {dari} s/d {sampai} | Kas masuk Rp {d['masuk']:,.0f} | Kas keluar Rp {d['keluar']:,.0f} | <b>Arus kas bersih Rp {d['bersih']:,.0f}</b>")
        rows=d['rows']; headers=["Tanggal","Akun","Tipe","Jumlah","Referensi","Keterangan"]
        self.lap_table.setColumnCount(len(headers)); self.lap_table.setHorizontalHeaderLabels(headers); self.lap_table.setRowCount(len(rows))
        for i,r in enumerate(rows):
            vals=[str(r.get('tanggal') or '')[:19],r.get('akun') or '',r.get('tipe') or '',f"Rp {float(r.get('jumlah') or 0):,.0f}",r.get('referensi') or '',r.get('keterangan') or '']
            for j,v in enumerate(vals): self.lap_table.setItem(i,j,QTableWidgetItem(str(v)))
        self.lap_table.horizontalHeader().setSectionResizeMode(5,QHeaderView.Stretch)

    def apply_role_permissions(self):
        """Pembatasan antarmuka per peran; validasi aksi juga dilakukan di handler."""
        level=(session.get_level() or 'kasir').lower()
        # Tab index: dashboard=0, master=1, transaksi=2, laporan=3.
        if level == 'gudang':
            self.tabs.setTabEnabled(3, False)
            for b in self.findChildren(QPushButton):
                if b.text().strip() in ('🛒 Transaksi Penjualan (Kasir)','↩️ Retur Penjualan','💰 Hutang & Piutang','💸 Biaya Operasional','⚙️ Pengaturan','🛒 Penjualan Baru'):
                    b.setEnabled(False)
        elif level == 'kasir':
            # Kasir fokus transaksi penjualan; laporan keuangan dan master dibatasi.
            self.tabs.setTabEnabled(3, False)
            for b in self.findChildren(QPushButton):
                if b.text().strip() in ('Data Supplier','Data Barang','⚙️ Pengaturan','📝 Transaksi Pembelian','📦 Pembelian Baru','💸 Biaya Operasional','📋 Data Barang'):
                    b.setEnabled(False)
        elif level != 'admin':
            self.tabs.setTabEnabled(2,False); self.tabs.setTabEnabled(3,False)

    def load_barang_data(self):
        data = db.fetchall(
            "SELECT kode, nama, kategori, harga_beli, harga_jual, stok FROM barang ORDER BY id DESC LIMIT 100"
        )
        
        self.master_table.setRowCount(len(data))
        for i, row in enumerate(data):
            self.master_table.setItem(i, 0, QTableWidgetItem(row['kode']))
            self.master_table.setItem(i, 1, QTableWidgetItem(row['nama']))
            self.master_table.setItem(i, 2, QTableWidgetItem(row['kategori'] or '-'))
            self.master_table.setItem(i, 3, QTableWidgetItem(f"Rp {row['harga_beli']:,.0f}"))
            self.master_table.setItem(i, 4, QTableWidgetItem(f"Rp {row['harga_jual']:,.0f}"))
            self.master_table.setItem(i, 5, QTableWidgetItem(str(row['stok'])))
    
    def open_master(self, jenis):
        level=session.get_level()
        allowed={'admin':{'barang','supplier','pelanggan'}, 'kasir':{'pelanggan'}, 'gudang':{'barang'}}
        if jenis not in allowed.get(level,set()):
            QMessageBox.warning(self,"Akses ditolak","Peran pengguna tidak memiliki hak untuk menu master ini."); return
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
        if session.get_level() not in ('admin','gudang'):
            QMessageBox.warning(self,"Akses ditolak","Akun ini tidak memiliki hak pembelian."); return
        dialog = PembelianDialog(self)
        dialog.exec_()
        self.load_barang_data()

    def open_penjualan(self):
        if session.get_level() == 'gudang':
            QMessageBox.warning(self,"Akses ditolak","Akun gudang tidak memiliki hak penjualan."); return
        dialog = PenjualanDialog(self)
        dialog.exec_()
        self.load_barang_data()

    def open_imei_tracking(self):
        dialog = ImeiTrackingDialog(self)
        dialog.exec_()

    def open_settings(self):
        if not session.is_admin():
            QMessageBox.warning(self,"Akses ditolak","Hanya admin yang dapat membuka pengaturan."); return
        dialog = SettingsDialog(self)
        dialog.exec_()

    def open_retur(self):
        if session.get_level() != 'admin':
            QMessageBox.warning(self,"Akses ditolak","Hanya admin yang dapat memproses retur."); return
        dialog = ReturPenjualanDialog(self)
        dialog.exec_()
        self.load_barang_data()
        self.refresh_dashboard_stats()

    def open_hutang_piutang(self):
        if session.get_level() != 'admin':
            QMessageBox.warning(self,"Akses ditolak","Hanya admin yang dapat mengelola hutang/piutang."); return
        dialog = HutangPiutangDialog(self)
        dialog.exec_()

    def open_phone_operations_info(self):
        if session.get_level() not in ('admin', 'gudang'):
            QMessageBox.warning(self, "Akses ditolak", "Modul operasional unit HP hanya untuk admin dan gudang.")
            return
        dialog = PhoneOperationsDialog(self)
        dialog.exec_()
        self.load_barang_data()
        self.refresh_dashboard_stats()

    def open_biaya_operasional(self):
        if not session.is_admin():
            QMessageBox.warning(self,"Akses ditolak","Hanya admin yang dapat mencatat biaya operasional."); return
        dialog = BiayaOperasionalDialog(self)
        dialog.exec_()
        self.refresh_dashboard_stats()
