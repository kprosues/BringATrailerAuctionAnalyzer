"""Main application entry point."""
import sys
import os
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt

from src.gui.main_window import MainWindow


def main():
    """Run the application."""
    # Suppress Chromium/WebEngine console errors on Windows
    # These are non-fatal errors related to DirectComposition API
    if sys.platform == 'win32':
        os.environ['QT_LOGGING_RULES'] = '*.debug=false'
        # Suppress Chromium console errors
        os.environ['QTWEBENGINE_CHROMIUM_FLAGS'] = '--disable-logging --disable-gpu-logging'
    
    # Enable high DPI scaling (PyQt6 has high DPI scaling enabled by default)
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    
    app = QApplication(sys.argv)
    app.setApplicationName("BringATrailer Auction Analyzer")
    
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
