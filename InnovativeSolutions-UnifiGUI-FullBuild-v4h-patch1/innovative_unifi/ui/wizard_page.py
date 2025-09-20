from typing import Optional
from PySide6 import QtWidgets, QtCore
from ..core.controller import ControllerClient
from ..core.discovery import discover_unifi_devices
from ..core.settings_store import SettingsStore
from ..core.actions import set_inform, get_ap_identity
import time

class SiteSelectDialog(QtWidgets.QDialog):
    def __init__(self, ctrl, current_site_key=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Choose or Create Site")
        self.ctrl = ctrl
        self.selected_site_key = current_site_key
        self.created_site_key = None

        self.ed_filter = QtWidgets.QLineEdit()
        self.ed_filter.setPlaceholderText("Search sites…")
        self.list = QtWidgets.QListWidget()
        self.ed_new = QtWidgets.QLineEdit()
        self.ed_new.setPlaceholderText("New site name…")
        self.btn_create = QtWidgets.QPushButton("Create New Site")
        self.btn_create.setEnabled(False)

        lay = QtWidgets.QVBoxLayout(self)
        lay.addWidget(QtWidgets.QLabel("Existing Sites:"))
        lay.addWidget(self.ed_filter)
        lay.addWidget(self.list)
        lay.addWidget(QtWidgets.QLabel("Or create:"))
        lay.addWidget(self.ed_new)
        lay.addWidget(self.btn_create)
        self.btns = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        lay.addWidget(self.btns)

        self._all_sites = []
        self.reload_sites()

        self.ed_filter.textChanged.connect(self.apply_filter)
        self.btn_create.clicked.connect(self.on_create)
        self.ed_new.textChanged.connect(lambda t: self.btn_create.setEnabled(bool(t.strip())))
        self.btns.accepted.connect(self.accept)
        self.btns.rejected.connect(self.reject)
        self.list.itemDoubleClicked.connect(lambda _: self.accept())

    def reload_sites(self):
        try:
            if self.ctrl.login():
                self._all_sites = self.ctrl.get_sites()
        except Exception:
            self._all_sites = []
        self.apply_filter("")

    def apply_filter(self, text):
        self.list.clear()
        text = (text or "").lower()
        for s in self._all_sites:
            label = f"{s.get('desc') or s.get('name')} ({s.get('name')})"
            if text and text not in label.lower():
                continue
            item = QtWidgets.QListWidgetItem(label)
            item.setData(QtCore.Qt.UserRole, s)
            self.list.addItem(item)
        if self.list.count():
            self.list.setCurrentRow(0)

    def on_create(self):
        name = self.ed_new.text().strip()
        if not name:
            return
        key = self.ctrl.create_site(name)
        self.created_site_key = key
        self.selected_site_key = key
        QtWidgets.QMessageBox.information(self, "Site created", f"Created site '{name}' (key: {key}).")
        self.accept()

    def accept(self):
        item = self.list.currentItem()
        if item:
            data = item.data(QtCore.Qt.UserRole)
            if isinstance(data, dict):
                self.selected_site_key = data.get("name")
        super().accept()

class WizardPage(QtWidgets.QWidget):
    def __init__(self, ctrl: ControllerClient, store: SettingsStore):
        super().__init__()
        self.ctrl = ctrl
        self.store = store
        self.site_key: Optional[str] = None

        self.log = QtWidgets.QTextEdit()
        self.log.setReadOnly(True)

        self.btn_run = QtWidgets.QPushButton("Run New Network Setup")
        self.btn_run.clicked.connect(self.run_wizard)

        lay = QtWidgets.QVBoxLayout(self)
        lay.addWidget(self.btn_run)
        lay.addWidget(self.log)

    def set_controller(self, ctrl: ControllerClient):
        self.ctrl = ctrl

    def set_site(self, site_key: Optional[str]):
        self.site_key = site_key

    def append(self, text):
        self.log.append(text)

    def run_wizard(self):
        cfg = self.store.load()
        if not self.ctrl.login():
            self.append("❌ Login failed – check Settings.")
            return

        # Choose or create site first
        dlg = SiteSelectDialog(self.ctrl, self.site_key, self)
        if dlg.exec():
            self.site_key = dlg.selected_site_key or dlg.created_site_key or self.site_key
        if not self.site_key:
            self.append("❌ No site selected.")
            return
        self.append(f"✅ Logged in. Using site: {self.site_key}")

        # Discover
        self.append("📡 Discovering APs (L2 broadcast per-interface)…")
        found = discover_unifi_devices(timeout=6, attempts=3)
        self.append(f"Found {len(found)} device(s).")

        # Manual IPs fallback
        if not found:
            self.append("No devices found via L2 broadcast. Some networks block broadcasts.")
            text, ok = QtWidgets.QInputDialog.getMultiLineText(
                self, "Manual IPs", "Enter AP IPv4 addresses (comma or newline separated):"
            )
            if not ok or not text.strip():
                self.append("Aborting: no devices to inform.")
                return
            found = []
            for token in text.replace("\n", ",").split(","):
                ip = token.strip()
                if ip:
                    found.append({"ip": ip, "mac": "", "model": "AP", "hostname": ""})

        # Enrich unknown MACs via SSH (get MAC/model) so we can poll controller precisely
            for d in found:
                if not d.get('mac') and d.get('ip'):
                    try:
                        ident = get_ap_identity(d['ip'], cfg.get('ssh_user','ubnt'), cfg.get('ssh_pass','ubnt'))
                        if ident.get('mac'): d['mac'] = ident['mac']
                        if ident.get('model') and not d.get('model'): d['model'] = ident['model']
                    except Exception:
                        pass

            # set-inform
        for d in found:
            ip = d.get("ip")
            model = d.get("model") or "AP"
            self.append(f"⚙️ set-inform on {model} @ {ip} → {cfg.get('inform_url')}")
            try:
                set_inform(ip, cfg.get('ssh_user','ubnt'), cfg.get('ssh_pass','ubnt'), cfg.get('inform_url'))
                self.append("  ✓ set-inform sent")
            except Exception as e:
                self.append(f"  ✗ set-inform failed: {e}")
                QtWidgets.QMessageBox.critical(self, "set-inform failed", f"{model} @ {ip}\n{e}")
                return

        time.sleep(2.5)
        self.append("🔗 Fetching controller devices…")
        try:
            devs = self.ctrl.get_devices(self.site_key)
        except Exception as e:
            self.append(f"✗ Could not load devices: {e}")
            return

        mac_set = set([(d.get("mac") or "").lower() for d in found if d.get("mac")])
        # If discovery had no MACs (manual entry), adopt any non-adopted device we can see.
        adopt_candidates = [d for d in devs if not d.get("adopted")]
        if mac_set:
            adopt_candidates = [d for d in devs if (d.get("mac") or "").lower() in mac_set and not d.get("adopted")]

        for dev in adopt_candidates:
            mac = (dev.get("mac") or "").lower()
            name = dev.get("name") or dev.get("model") or "AP"
            ip = dev.get("ip") or "unknown"
            self.append(f"📥 Adopting {name} ({mac}) @ {ip}")
            ok = self.ctrl.adopt_device(self.site_key, mac)
            if not ok:
                self.append("  ✗ adoption failed. Check inform reachability.")
                QtWidgets.QMessageBox.warning(self, "Adoption failed", f"{name} ({ip})")
                return
            # locate while naming
            try:
                self.ctrl.set_locate(self.site_key, mac, True)
            except Exception:
                pass
            alias, ok2 = QtWidgets.QInputDialog.getText(self, "Name AP", f"Enter location/name for {name} @ {ip}:")
            try:
                self.ctrl.set_locate(self.site_key, mac, False)
            except Exception:
                pass
            if ok2 and alias.strip():
                time.sleep(1.0)
                devs2 = self.ctrl.get_devices(self.site_key)
                target = next((x for x in devs2 if (x.get("mac") or "").lower()==mac and x.get("_id")), None)
                if target and target.get("_id"):
                    if self.ctrl.set_alias(self.site_key, target["_id"], alias.strip()):
                        self.append(f"  ✓ aliased as {alias.strip()}")
                    else:
                        self.append("  ✗ failed to set alias")
            else:
                self.append("  (kept default name)")

        # Optional firmware + WLAN
        devs = self.ctrl.get_devices(self.site_key)
        upgs = [d for d in devs if d.get("upgradable")]
        if upgs:
            yn = QtWidgets.QMessageBox.question(self, "Firmware", f"{len(upgs)} device(s) upgradable. Upgrade now?")
            if yn == QtWidgets.QMessageBox.Yes:
                for d in upgs:
                    self.ctrl.upgrade_device(self.site_key, d.get("mac"))

        ssid, ok = QtWidgets.QInputDialog.getText(self, "WLAN", "SSID name:")
        if ok and ssid.strip():
            pw, ok2 = QtWidgets.QInputDialog.getText(self, "WLAN", "WPA2 passphrase:")
            if ok2 and pw:
                if self.ctrl.create_wlan(self.site_key, ssid.strip(), pw):
                    self.append(f"📶 WLAN '{ssid.strip()}' created.")
                else:
                    self.append("✗ Failed to create WLAN.")
        self.append("🎉 Wizard finished.")
