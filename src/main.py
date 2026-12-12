import sys
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from PyQt5.QtWidgets import QApplication, QMessageBox
from src.ui.login_dialog import LoginDialog
from src.ui.main_window import MainWindow
from src.database import db
from src import session


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("BGAP POS")
    app.setStyle("Fusion")

    try:
        # Init DB early (creates tables + default admin)
        _ = db

        login = LoginDialog()
        if login.exec_() != login.Accepted:
            sys.exit(0)

        window = MainWindow()
        window.show()
        sys.exit(app.exec_())
    except Exception as e:
        try:
            QMessageBox.critical(None, "BGAP POS - Error", f"Gagal menjalankan aplikasi:\n\n{e}")
        except Exception:
            print(f"Error starting application: {e}")
        sys.exit(1)
    finally:
        try:
            db.close()
        except Exception:
            pass
        session.clear()


if __name__ == "__main__":
    main()
