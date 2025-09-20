import sys, urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
from PySide6 import QtWidgets
from innovative_unifi.ui.main_window import MainWindow
from innovative_unifi.ui.theme import apply_theme
from innovative_unifi.core.settings_store import SettingsStore

def main():
    app = QtWidgets.QApplication(sys.argv)
    w = MainWindow()
    dark = bool(SettingsStore().get('dark_theme', True))
    apply_theme(app, dark)
    w.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
