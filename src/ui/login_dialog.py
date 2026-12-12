"""Dialog login BGAP POS."""
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from src.database import db
from src import session
from src.security import verify_password, hash_password, needs_rehash


class LoginDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("BGAP POS — Login")
        self.setFixedSize(380, 280)
        self.setModal(True)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(30, 25, 30, 25)

        title = QLabel("BGAP POS")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet(
            "font-size: 22px; font-weight: bold; color: #2c3e50; padding-bottom: 4px;"
        )
        layout.addWidget(title)

        subtitle = QLabel("Point of Sale System")
        subtitle.setAlignment(Qt.AlignCenter)
        subtitle.setStyleSheet("color: #7f8c8d; margin-bottom: 10px;")
        layout.addWidget(subtitle)

        form = QFormLayout()
        form.setSpacing(10)

        self.txt_user = QLineEdit()
        self.txt_user.setPlaceholderText("Username")
        self.txt_user.setText("admin")
        form.addRow("Username", self.txt_user)

        self.txt_pass = QLineEdit()
        self.txt_pass.setPlaceholderText("Password")
        self.txt_pass.setEchoMode(QLineEdit.Password)
        self.txt_pass.clear()
        self.txt_pass.returnPressed.connect(self.do_login)
        form.addRow("Password", self.txt_pass)

        layout.addLayout(form)

        self.lbl_error = QLabel("")
        self.lbl_error.setStyleSheet("color: #e74c3c;")
        self.lbl_error.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.lbl_error)

        btn = QPushButton("Masuk")
        btn.setStyleSheet(
            "background:#27ae60;color:white;padding:10px;font-size:14px;font-weight:bold;"
        )
        btn.clicked.connect(self.do_login)
        layout.addWidget(btn)

        hint = QLabel("Instalasi baru: admin / admin — segera ganti password.")
        hint.setAlignment(Qt.AlignCenter)
        hint.setStyleSheet("color:#95a5a6;font-size:11px;")
        layout.addWidget(hint)

        self.txt_user.setFocus()
        self.txt_user.selectAll()

    def do_login(self):
        username = self.txt_user.text().strip()
        password = self.txt_pass.text()

        if not username or not password:
            self.lbl_error.setText("Username dan password wajib diisi.")
            return

        user = db.fetchone(
            "SELECT id, username, password, nama, level, aktif FROM kasir WHERE username = %s",
            (username,),
        )

        if not user:
            self.lbl_error.setText("Username tidak ditemukan.")
            return

        if (user.get("aktif") or "Y") != "Y":
            self.lbl_error.setText("Akun nonaktif.")
            return

        if not verify_password(password, user.get("password")):
            self.lbl_error.setText("Password salah.")
            return
        if needs_rehash(user.get("password")):
            db.execute("UPDATE kasir SET password=%s WHERE id=%s", (hash_password(password), user["id"]))

        session.set_user(
            {
                "id": user["id"],
                "username": user["username"],
                "nama": user["nama"],
                "level": user["level"],
            }
        )
        self.accept()
