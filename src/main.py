import sys
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QIcon
from src.ui.main_window import MainWindow
from src.database import db

def main():
    app = QApplication(sys.argv)
    app.setApplicationName("BGAP POS")
    app.setStyle('Fusion')  # Modern look
    
    # Check database connection
    try:
        window = MainWindow()
        window.show()
        sys.exit(app.exec_())
    except Exception as e:
        print(f"Error starting application: {e}")
        sys.exit(1)
    finally:
        db.close()

if __name__ == "__main__":
    main()
