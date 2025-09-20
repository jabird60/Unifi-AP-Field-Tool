from PySide6 import QtWidgets
from ..core.settings_store import SettingsStore

class SettingsDialog(QtWidgets.QDialog):
    def __init__(self, store: SettingsStore, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.store = store
        self.ed_url = QtWidgets.QLineEdit(self.store.get("controller_url",""))
        self.ed_user = QtWidgets.QLineEdit(self.store.get("controller_user",""))
        self.ed_pass = QtWidgets.QLineEdit(self.store.get("controller_pass","")); self.ed_pass.setEchoMode(QtWidgets.QLineEdit.Password)
        self.ed_inform = QtWidgets.QLineEdit(self.store.get("inform_url","http://<controller>:8080/inform"))
        self.ed_ssh_user = QtWidgets.QLineEdit(self.store.get("ssh_user","ubnt"))
        self.ed_ssh_pass = QtWidgets.QLineEdit(self.store.get("ssh_pass","ubnt")); self.ed_ssh_pass.setEchoMode(QtWidgets.QLineEdit.Password)
        self.chk_verify = QtWidgets.QCheckBox("Verify SSL"); self.chk_verify.setChecked(bool(self.store.get("verify_ssl", False)))
        self.chk_dark = QtWidgets.QCheckBox("Dark Theme (beta)"); self.chk_dark.setChecked(bool(self.store.get("dark_theme", True)))

        form = QtWidgets.QFormLayout()
        form.addRow("Controller URL", self.ed_url)
        form.addRow("Username", self.ed_user)
        form.addRow("Password", self.ed_pass)
        form.addRow("Inform URL", self.ed_inform)
        form.addRow("SSH User", self.ed_ssh_user)
        form.addRow("SSH Pass", self.ed_ssh_pass)
        form.addRow("", self.chk_verify)
        form.addRow("", self.chk_dark)

        btns = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Save | QtWidgets.QDialogButtonBox.Cancel)
        btns.accepted.connect(self.accept); btns.rejected.connect(self.reject)

        lay = QtWidgets.QVBoxLayout(self); lay.addLayout(form); lay.addWidget(btns)

    def accept(self):
        cfg = {
            "controller_url": self.ed_url.text().strip(),
            "controller_user": self.ed_user.text().strip(),
            "controller_pass": self.ed_pass.text(),
            "inform_url": self.ed_inform.text().strip(),
            "ssh_user": self.ed_ssh_user.text().strip(),
            "ssh_pass": self.ed_ssh_pass.text(),
            "verify_ssl": self.chk_verify.isChecked(),
            "dark_theme": self.chk_dark.isChecked(),
        }
        self.store._data.update(cfg); self.store.save()
        super().accept()
