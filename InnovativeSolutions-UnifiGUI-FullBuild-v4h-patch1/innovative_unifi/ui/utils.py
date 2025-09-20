from PySide6 import QtWidgets

def show_error(parent, title, msg):
    QtWidgets.QMessageBox.critical(parent, title, msg)
