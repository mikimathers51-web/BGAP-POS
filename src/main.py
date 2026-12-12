import sys
import os

# Ensure project root is in path (important for PyInstaller and direct run)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from PyQt5.QtWidgets import QApplication, QMessageBox
from src.ui.main_window import MainWindow
from src.database import db

def main():
    app = QApplication(sys.argv)
    app.setApplicationName("BGAP POS")
    app.setStyle("Fusion")

    try:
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

if __name__ == "__main__":
    main()
