from PySide6 import QtWidgets
import os

def apply_theme(app: QtWidgets.QApplication, dark: bool):
    if not dark:
        app.setStyleSheet("")
        return
    qss_path = os.path.join(os.path.dirname(__file__), "..", "assets", "style.qss")
    qss_path = os.path.abspath(qss_path)
    try:
        with open(qss_path, "r") as f:
            app.setStyleSheet(f.read())
    except Exception:
        pass
