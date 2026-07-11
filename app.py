"""Budget Tracker — application entry point.

Run with: python app.py
Source lives in src/, organized by component:
  src/data/  - SQLite storage and models
  src/ai/    - LLM provider abstraction, chatbot, and insights
  src/ui/    - PySide6 widgets, tabs, theme, and main window
"""

import os
import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from src.data.database import Database
from src.ui import theme
from src.ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")  # consistent base for the stylesheet on all platforms
    font = app.font()
    font.setPointSize(10)
    app.setFont(font)
    app.setStyleSheet(theme.APP_STYLESHEET)

    icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icon.png")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    db = Database()
    window = MainWindow(db)
    window.show()
    exit_code = app.exec()
    db.close()
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
