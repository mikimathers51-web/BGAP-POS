"""Setting toko, manajemen user, backup database."""
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from src.database import db
from src.security import hash_password, _get_base_dir
from src import session
import configparser
import os
import shutil
from datetime import datetime


def load_toko_config():
    cfg = configparser.ConfigParser()
    base = _get_base_dir()
    path = os.path.join(base, "config.ini")
    if not os.path.exists(path):
        path = "config.ini"
    cfg.read(path)
    if not cfg.has_section("toko"):
        cfg.add_section("toko")
        cfg.set("toko", "nama", "BGAP POS")
        cfg.set("toko", "alamat", "")
        cfg.set("toko", "telepon", "")
        cfg.set("toko", "footer", "Terima kasih")
    return cfg, path


def get_toko_info():
    cfg, _ = load_toko_config()
    return {
        "nama": cfg.get("toko", "nama", fallback="BGAP POS"),
        "alamat": cfg.get("toko", "alamat", fallback=""),
        "telepon": cfg.get("toko", "telepon", fallback=""),
        "footer": cfg.get("toko", "footer", fallback="Terima kasih"),
    }


class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Pengaturan")
        self.setMinimumSize(560, 420)
        self.setModal(True)

        layout = QVBoxLayout(self)
        tabs = QTabWidget()
        layout.addWidget(tabs)

        tabs.addTab(self._tab_toko(), "Toko / Struk")
        tabs.addTab(self._tab_user(), "User / Kasir")
        tabs.addTab(self._tab_backup(), "Backup")

        btn_close = QPushButton("Tutup")
        btn_close.clicked.connect(self.accept)
        layout.addWidget(btn_close)

    # ----- Toko -----
    def _tab_toko(self):
        w = QWidget()
        form = QFormLayout(w)
        info = get_toko_info()

        self.txt_nama_toko = QLineEdit(info["nama"])
        self.txt_alamat = QLineEdit(info["alamat"])
        self.txt_telepon = QLineEdit(info["telepon"])
        self.txt_footer = QLineEdit(info["footer"])

        form.addRow("Nama Toko", self.txt_nama_toko)
        form.addRow("Alamat", self.txt_alamat)
        form.addRow("Telepon / WA", self.txt_telepon)
        form.addRow("Footer struk", self.txt_footer)

        btn = QPushButton("Simpan Setting Toko")
        btn.setStyleSheet("background:#27ae60;color:white;padding:8px;")
        btn.clicked.connect(self.save_toko)
        form.addRow(btn)
        return w

    def save_toko(self):
        cfg, path = load_toko_config()
        if not cfg.has_section("toko"):
            cfg.add_section("toko")
        cfg.set("toko", "nama", self.txt_nama_toko.text().strip() or "BGAP POS")
        cfg.set("toko", "alamat", self.txt_alamat.text().strip())
        cfg.set("toko", "telepon", self.txt_telepon.text().strip())
        cfg.set("toko", "footer", self.txt_footer.text().strip() or "Terima kasih")
        with open(path, "w", encoding="utf-8") as f:
            cfg.write(f)
        QMessageBox.information(self, "Setting", "Setting toko disimpan.")

    # ----- User -----
    def _tab_user(self):
        w = QWidget()
        layout = QVBoxLayout(w)

        if not session.is_admin():
            layout.addWidget(QLabel("Hanya admin yang bisa mengelola user."))
            return w

        form = QGridLayout()
        self.u_username = QLineEdit()
        self.u_password = QLineEdit()
        self.u_password.setEchoMode(QLineEdit.Password)
        self.u_nama = QLineEdit()
        self.u_level = QComboBox()
        self.u_level.addItems(["admin", "kasir", "gudang"])

        form.addWidget(QLabel("Username"), 0, 0)
        form.addWidget(self.u_username, 0, 1)
        form.addWidget(QLabel("Password"), 0, 2)
        form.addWidget(self.u_password, 0, 3)
        form.addWidget(QLabel("Nama"), 1, 0)
        form.addWidget(self.u_nama, 1, 1)
        form.addWidget(QLabel("Level"), 1, 2)
        form.addWidget(self.u_level, 1, 3)
        layout.addLayout(form)

        btn_row = QHBoxLayout()
        btn_add = QPushButton("Tambah / Update User")
        btn_add.setStyleSheet("background:#27ae60;color:white;")
        btn_add.clicked.connect(self.save_user)
        btn_del = QPushButton("Nonaktifkan User Terpilih")
        btn_del.clicked.connect(self.deactivate_user)
        btn_row.addWidget(btn_add)
        btn_row.addWidget(btn_del)
        layout.addLayout(btn_row)

        self.user_table = QTableWidget()
        self.user_table.setColumnCount(5)
        self.user_table.setHorizontalHeaderLabels(
            ["ID", "Username", "Nama", "Level", "Aktif"]
        )
        self.user_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.user_table.itemClicked.connect(self.load_user_row)
        layout.addWidget(self.user_table)
        self.reload_users()
        return w

    def reload_users(self):
        rows = db.fetchall(
            "SELECT id, username, nama, level, aktif FROM kasir ORDER BY id"
        )
        self.user_table.setRowCount(len(rows))
        self._user_ids = []
        for i, r in enumerate(rows):
            self._user_ids.append(r["id"])
            self.user_table.setItem(i, 0, QTableWidgetItem(str(r["id"])))
            self.user_table.setItem(i, 1, QTableWidgetItem(r["username"]))
            self.user_table.setItem(i, 2, QTableWidgetItem(r["nama"]))
            self.user_table.setItem(i, 3, QTableWidgetItem(r["level"]))
            self.user_table.setItem(i, 4, QTableWidgetItem(r["aktif"]))

    def load_user_row(self, item):
        row = item.row()
        self.u_username.setText(self.user_table.item(row, 1).text())
        self.u_nama.setText(self.user_table.item(row, 2).text())
        level = self.user_table.item(row, 3).text()
        idx = self.u_level.findText(level)
        if idx >= 0:
            self.u_level.setCurrentIndex(idx)
        self.u_password.clear()

    def save_user(self):
        username = self.u_username.text().strip()
        password = self.u_password.text()
        nama = self.u_nama.text().strip()
        level = self.u_level.currentText()
        if not username or not nama:
            QMessageBox.warning(self, "User", "Username dan nama wajib.")
            return

        existing = db.fetchone(
            "SELECT id FROM kasir WHERE username = %s", (username,)
        )
        if existing:
            if password:
                try:
                    password_hash = hash_password(password)
                except ValueError as exc:
                    QMessageBox.warning(self, "Password", str(exc))
                    return
                db.execute(
                    "UPDATE kasir SET password=%s, nama=%s, level=%s, aktif='Y' WHERE username=%s",
                    (password_hash, nama, level, username),
                )
            else:
                db.execute(
                    "UPDATE kasir SET nama=%s, level=%s, aktif='Y' WHERE username=%s",
                    (nama, level, username),
                )
            QMessageBox.information(self, "User", f"User {username} diupdate.")
        else:
            if not password:
                QMessageBox.warning(self, "User", "Password wajib untuk user baru.")
                return
            try:
                password_hash = hash_password(password)
            except ValueError as exc:
                QMessageBox.warning(self, "Password", str(exc))
                return
            db.execute(
                "INSERT INTO kasir (username, password, nama, level) VALUES (%s,%s,%s,%s)",
                (username, password_hash, nama, level),
            )
            QMessageBox.information(self, "User", f"User {username} ditambahkan.")
        self.reload_users()

    def deactivate_user(self):
        row = self.user_table.currentRow()
        if row < 0:
            return
        username = self.user_table.item(row, 1).text()
        if username == "admin":
            QMessageBox.warning(self, "User", "User admin tidak bisa dinonaktifkan.")
            return
        if username == session.get_username():
            QMessageBox.warning(self, "User", "Tidak bisa menonaktifkan diri sendiri.")
            return
        db.execute(
            "UPDATE kasir SET aktif='N' WHERE username=%s", (username,)
        )
        QMessageBox.information(self, "User", f"User {username} dinonaktifkan.")
        self.reload_users()

    # ----- Backup -----
    def _tab_backup(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.addWidget(QLabel(
            "Backup menyalin file database SQLite (bgap_pos.db).\n"
            "Simpan file backup di lokasi aman."
        ))

        btn_backup = QPushButton("Backup Database Sekarang")
        btn_backup.setStyleSheet("background:#2980b9;color:white;padding:12px;")
        btn_backup.clicked.connect(self.do_backup)
        layout.addWidget(btn_backup)

        btn_restore = QPushButton("Restore dari File Backup")
        btn_restore.setStyleSheet("background:#c0392b;color:white;padding:12px;")
        btn_restore.clicked.connect(self.do_restore)
        layout.addWidget(btn_restore)

        layout.addStretch()
        return w

    def do_backup(self):
        base = _get_base_dir()
        src = os.path.join(base, "bgap_pos.db")
        if not os.path.exists(src):
            QMessageBox.warning(self, "Backup", "File database tidak ditemukan.")
            return
        default_name = f"bgap_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
        path, _ = QFileDialog.getSaveFileName(
            self, "Simpan Backup", default_name, "SQLite DB (*.db)"
        )
        if path:
            shutil.copy2(src, path)
            QMessageBox.information(self, "Backup", f"Backup berhasil:\n{path}")

    def do_restore(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Pilih File Backup", "", "SQLite DB (*.db)"
        )
        if not path:
            return
        reply = QMessageBox.question(
            self,
            "Restore",
            "Restore akan menimpa database saat ini.\nLanjutkan?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        base = _get_base_dir()
        dst = os.path.join(base, "bgap_pos.db")
        try:
            db.close()
        except Exception:
            pass
        shutil.copy2(path, dst)
        QMessageBox.information(
            self,
            "Restore",
            "Restore selesai.\nTutup dan buka ulang aplikasi agar data termuat.",
        )
