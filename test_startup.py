"""Тест запуска приложения"""
import sys
import traceback

try:
    print("Starting import...")
    from main import RadioPlayer
    print("Import successful")
    
    from PyQt5.QtWidgets import QApplication
    print("Creating QApplication...")
    app = QApplication(sys.argv)
    print("Creating RadioPlayer...")
    window = RadioPlayer()
    print("Showing window...")
    window.show()
    print("Starting event loop...")
    sys.exit(app.exec_())
except Exception as e:
    print(f"Error: {e}")
    traceback.print_exc()
    sys.exit(1)
