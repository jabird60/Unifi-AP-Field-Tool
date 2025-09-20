from PySide6 import QtWidgets, QtCore, QtGui
from .devices_view import DevicesView
from ..core.workers import Worker, run_in_thread
from .wizard_page import WizardPage
from .settings_dialog import SettingsDialog
from ..core.controller import ControllerClient
from ..core.settings_store import SettingsStore

class MainWindow(QtWidgets.QMainWindow):
    def _add_update_menu(self):
        bar = self.menuBar()
        help_menu = None
        for m in bar.actions():
            if m.text().lower().strip('&') in ('help','?'):
                help_menu = bar.addMenu(m)
                break
        if help_menu is None:
            help_menu = bar.addMenu('Help')
        act = QtGui.QAction('Check for Updates…', self)
        act.triggered.connect(self.check_for_updates)
        help_menu.addAction(act)

    def __init__(self):
        super().__init__()
        self._add_update_menu()
        self.setWindowTitle("Innovative Solutions – UniFi AP Field Tool")
        self.resize(1100, 700)
        self.store = SettingsStore()
        self.ctrl = ControllerClient(self.store)

        self.nav = QtWidgets.QListWidget()
        self.nav.addItems(["Wizard","Devices","Logs"])
        self.nav.setMaximumWidth(180)

        self.stack = QtWidgets.QStackedWidget()
        self.wizard_page = WizardPage(self.ctrl, self.store)
        self.devices_view = DevicesView(self.ctrl, self.store)
        self.logs = QtWidgets.QPlainTextEdit(); self.logs.setReadOnly(True)

        self.stack.addWidget(self.wizard_page)  # 0
        self.stack.addWidget(self.devices_view) # 1
        self.stack.addWidget(self.logs)         # 2

        central = QtWidgets.QWidget()
        lay = QtWidgets.QHBoxLayout(central)
        lay.addWidget(self.nav); lay.addWidget(self.stack,1)
        self.setCentralWidget(central)

        tb = self.addToolBar("Top")
        self.site_combo = QtWidgets.QComboBox(); tb.addWidget(QtWidgets.QLabel("Site: ")); tb.addWidget(self.site_combo)
        self.btn_settings = QtWidgets.QPushButton("Settings"); tb.addWidget(self.btn_settings)
        self.btn_refresh_sites = QtWidgets.QPushButton("Reload Sites"); tb.addWidget(self.btn_refresh_sites)

        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.btn_settings.clicked.connect(self.open_settings)
        self.btn_refresh_sites.clicked.connect(self.reload_sites)
        self.site_combo.currentIndexChanged.connect(self._site_changed)

        self.reload_sites()

    def _site_changed(self, idx):
        key = self.site_combo.itemData(idx)
        if key:
            self.devices_view.set_site(key)
            self.wizard_page.set_site(key)

    def reload_sites(self):
        self.site_combo.clear()
        if not self.ctrl.login():
            self.site_combo.addItem(f"Login failed – {self.ctrl.last_error or 'check Settings'}")
            return
        try:
            sites = self.ctrl.get_sites()
        except Exception as e:
            self.site_combo.addItem(f"Site load error: {e}")
            return
        for s in sites:
            label = s.get("desc") or s.get("name") or "Site"
            self.site_combo.addItem(label, s.get("name"))

    def open_settings(self):
        dlg = SettingsDialog(self.store, self)
        if dlg.exec():
            # re-init controller
            self.ctrl = ControllerClient(self.store)
            self.wizard_page.set_controller(self.ctrl)
            self.devices_view.set_controller(self.ctrl)
            self.reload_sites()


def check_for_updates(self):
    dlg = QtWidgets.QProgressDialog("Updating…", None, 0, 0, self)
    dlg.setWindowTitle("Check for Updates")
    dlg.setCancelButton(None)
    dlg.setWindowModality(QtCore.Qt.WindowModal)
    dlg.show()

    import sys, subprocess, platform, shutil

    def do_update():
        try:
            project_root = Path(__file__).resolve().parents[2]
            tools_dir = project_root / "tools"
            ok = True
            out = ""
            if platform.system().lower().startswith("win"):
                ps1 = tools_dir / "update.ps1"
                if ps1.exists():
                    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps1)]
                    p = subprocess.run(cmd, cwd=str(project_root), capture_output=True, text=True)
                    ok = (p.returncode == 0)
                    out = (p.stdout or "") + "\n" + (p.stderr or "")
                else:
                    # Fallback: git + pip inline
                    cmds = [
                        ["git", "fetch", "--all", "--prune"],
                        ["git", "pull", "--rebase", "origin", "main"],
                        ["git", "fetch", "upstream"],
                        ["git", "merge", "upstream/main"],
                        [sys.executable, "-m", "pip", "install", "-r", "requirements.txt"]
                    ]
                    logs = []
                    for c in cmds:
                        try:
                            p = subprocess.run(c, cwd=str(project_root), capture_output=True, text=True)
                            logs.append(f"$ {' '.join(c)}\n{p.stdout}{p.stderr}")
                        except Exception as e:
                            logs.append(f"$ {' '.join(c)}\nERROR: {e}")
                    out = "\n".join(logs)
                    ok = True
            else:
                sh = tools_dir / "update.sh"
                if sh.exists():
                    cmd = ["bash", str(sh)]
                    p = subprocess.run(cmd, cwd=str(project_root), capture_output=True, text=True)
                    ok = (p.returncode == 0)
                    out = (p.stdout or "") + "\n" + (p.stderr or "")
                else:
                    cmds = [
                        ["git", "fetch", "--all", "--prune"],
                        ["git", "pull", "--rebase", "origin", "main"],
                        ["git", "fetch", "upstream"],
                        ["git", "merge", "upstream/main"],
                        [sys.executable, "-m", "pip", "install", "-r", "requirements.txt"]
                    ]
                    logs = []
                    for c in cmds:
                        try:
                            p = subprocess.run(c, cwd=str(project_root), capture_output=True, text=True)
                            logs.append(f"$ {' '.join(c)}\n{p.stdout}{p.stderr}")
                        except Exception as e:
                            logs.append(f"$ {' '.join(c)}\nERROR: {e}")
                    out = "\n".join(logs)
                    ok = True
            return ok, out
        except Exception as e:
            return False, f"Updater crashed: {e}"

    def done(res):
        dlg.close()
        ok, out = res if isinstance(res, tuple) else (False, str(res))
        if ok:
            QtWidgets.QMessageBox.information(self, "Updates", "✅ Update complete. Restart the app to use the latest code.")
        else:
            # Show a scrollable error dialog
            m = QtWidgets.QMessageBox(self)
            m.setWindowTitle("Update failed")
            m.setIcon(QtWidgets.QMessageBox.Critical)
            m.setText("Update failed. See details below.")
            te = QtWidgets.QPlainTextEdit()
            te.setPlainText(out)
            te.setReadOnly(True)
            te.setMinimumSize(600, 300)
            m.layout().addWidget(te, 1, 0, 1, m.layout().columnCount())
            m.exec()

    w = Worker(do_update)
    w.signals.result.connect(done)
    self.threadpool.start(w)
