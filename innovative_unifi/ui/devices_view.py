from typing import Optional, List
from PySide6 import QtWidgets, QtCore
from ..core.controller import ControllerClient
from ..core.settings_store import SettingsStore
from ..core.workers import Worker, run_in_thread
from ..core.link_health import get_current_link_mbps, infer_ap_max_mbps, infer_switch_uplink_max_mbps, fmt_mbps, status_emoji
from ..core.inventory import scan_inventory

class DevicesView(QtWidgets.QWidget):
    def __init__(self, ctrl: ControllerClient, store: SettingsStore):
        super().__init__()
        self.ctrl = ctrl; self.store = store
        self.site_key: Optional[str] = None
        self.pool = QtCore.QThreadPool.globalInstance()
        self.devices: List[dict] = []

        self.table = QtWidgets.QTableWidget(0,7)
        self.table.setHorizontalHeaderLabels(["Name","Model","IP","Link","Cap","State","MAC"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)

        top = QtWidgets.QHBoxLayout()
        self.btn_refresh = QtWidgets.QPushButton("Refresh")
        self.auto_chk = QtWidgets.QCheckBox("Auto Refresh")
        self.interval_spin = QtWidgets.QSpinBox(); self.interval_spin.setRange(3,120); self.interval_spin.setValue(10); self.interval_spin.setSuffix(" s")
        self.timer = QtCore.QTimer(self)

        self.btn_locate = QtWidgets.QPushButton("Locate ON")
        self.btn_locate_off = QtWidgets.QPushButton("Locate OFF")
        self.btn_adopt = QtWidgets.QPushButton("Adopt")
        self.btn_rename = QtWidgets.QPushButton("Rename")
        self.btn_upgrade = QtWidgets.QPushButton("Upgrade")
        self.btn_bulk_upg = QtWidgets.QPushButton("Bulk Upgrade Upgradable")
        self.btn_bulk_loc_on = QtWidgets.QPushButton("Bulk Locate ON")
        self.btn_bulk_loc_off = QtWidgets.QPushButton("Bulk Locate OFF")

        for b in (self.btn_refresh,self.btn_locate,self.btn_locate_off,self.btn_adopt,self.btn_rename,self.btn_upgrade,self.btn_bulk_upg,self.btn_bulk_loc_on,self.btn_bulk_loc_off):
            top.addWidget(b)
        top.addWidget(self.auto_chk); top.addWidget(self.interval_spin); top.addStretch(1)

        self.btn_refresh.clicked.connect(self.refresh)
        self.btn_locate.clicked.connect(self.locate_on)
        self.btn_locate_off.clicked.connect(self.locate_off)
        self.btn_adopt.clicked.connect(self.adopt_selected)
        self.btn_rename.clicked.connect(self.rename_selected)
        self.btn_upgrade.clicked.connect(self.upgrade_selected)
        self.btn_bulk_upg.clicked.connect(self.bulk_upgrade)
        self.btn_bulk_loc_on.clicked.connect(self.bulk_locate_on)
        self.btn_bulk_loc_off.clicked.connect(self.bulk_locate_off)
        self.auto_chk.toggled.connect(self._toggle_auto)
        self.interval_spin.valueChanged.connect(self._interval_changed)
        self.timer.timeout.connect(self.refresh)

        lay = QtWidgets.QVBoxLayout(self); lay.addLayout(top); lay.addWidget(self.table)

    def set_controller(self, ctrl: ControllerClient):
        self.ctrl = ctrl
    def set_site(self, site_key: Optional[str]):
        self.site_key = site_key; self.refresh()

    def _toggle_auto(self, on: bool):
        if on: self.timer.start(self.interval_spin.value()*1000)
        else: self.timer.stop()
    def _interval_changed(self, v: int):
        if self.timer.isActive(): self.timer.start(v*1000)

    def _selected_device(self):
        rows = self.table.selectionModel().selectedRows()
        if not rows: return None, None
        r = rows[0].row()
        d = self.table.item(r,0).data(QtCore.Qt.UserRole)
        return r, d
    def _selected_devices(self):
        rows = self.table.selectionModel().selectedRows()
        out = []
        for r in rows:
            d = self.table.item(r.row(),0).data(QtCore.Qt.UserRole)
            if d: out.append(d)
        return out

    def _set_row(self, row: int, dev: dict):
        name = dev.get("name") or dev.get("model") or "Device"
        model = dev.get("model") or ""
        ip = dev.get("ip") or ""
        src = dev.get("source")
        state = "L2 only" if src=="l2" else ("Adopted" if dev.get("adopted") else "Discovered")
        is_switch = "usw" in (model or "").lower() or (dev.get("type") or "").lower()=="usw"
        cur = get_current_link_mbps(dev.get("device_raw") or dev, prefer_uplink_only=is_switch)
        cap = infer_switch_uplink_max_mbps(dev.get("device_raw") or dev) if is_switch else infer_ap_max_mbps(model)
        link_txt = fmt_mbps(cur) if cur else "unknown"
        cap_txt = fmt_mbps(cap) if cap else "unknown"
        badge = status_emoji(cur, cap)
        vals = [f"{badge} {name}", model, ip, link_txt, cap_txt, state, dev.get("mac","")]
        for c,v in enumerate(vals):
            it = QtWidgets.QTableWidgetItem(str(v))
            if c==0: it.setData(QtCore.Qt.UserRole, dev)
            self.table.setItem(row,c,it)

    def refresh(self):
        site_key = self.site_key
        if not site_key: return
        btns = [self.btn_refresh,self.btn_locate,self.btn_locate_off,self.btn_adopt,self.btn_rename,self.btn_upgrade,self.btn_bulk_upg,self.btn_bulk_loc_on,self.btn_bulk_loc_off]
        for b in btns: b.setEnabled(False)
        self.table.setRowCount(0); self.devices = []
        def gather():
            if not self.ctrl.login(): raise RuntimeError(f"Login failed: {self.ctrl.last_error}")
            return scan_inventory(self.ctrl, site_key, include_l2=True)
        w = Worker(gather)
        def on_result(inv):
            self.devices = inv or []
            self.table.setRowCount(0)
            for d in self.devices:
                r = self.table.rowCount(); self.table.insertRow(r); self._set_row(r,d)
            for b in btns: b.setEnabled(True)
        def on_error(msg): 
            QtWidgets.QMessageBox.warning(self, "Refresh failed", msg)
            for b in btns: b.setEnabled(True)
        w.signals.result.connect(on_result); w.signals.error.connect(on_error); w.signals.finished.connect(lambda:None)
        QtCore.QThreadPool.globalInstance().start(w)

    def locate_on(self):
        if not self.site_key: return
        _, d = self._selected_device()
        if not d: return
        mac = d.get("mac")
        run_in_thread(self.pool, self.ctrl.set_locate, self.site_key, mac, True)

    def locate_off(self):
        if not self.site_key: return
        _, d = self._selected_device()
        if not d: return
        mac = d.get("mac")
        run_in_thread(self.pool, self.ctrl.set_locate, self.site_key, mac, False)

    def adopt_selected(self):
        if not self.site_key: return
        _, d = self._selected_device()
        if not d: return
        if d.get("source") == "l2":
            QtWidgets.QMessageBox.information(self, "Adopt", "Use the Wizard to set-inform L2-only devices first.")
            return
        if d.get("adopted"):
            QtWidgets.QMessageBox.information(self, "Adopt", "Device already adopted."); return
        run_in_thread(self.pool, self.ctrl.adopt_device, self.site_key, d.get("mac")).signals.finished.connect(self.refresh)

    def rename_selected(self):
        if not self.site_key: return
        _, d = self._selected_device()
        if not d or not d.get("adopted") or not d.get("_id"):
            QtWidgets.QMessageBox.information(self, "Rename", "Adopt the device first."); return
        text, ok = QtWidgets.QInputDialog.getText(self, "Rename", "New alias:", text=d.get("name") or "")
        if not ok or not text.strip(): return
        run_in_thread(self.pool, self.ctrl.set_alias, self.site_key, d.get("_id"), text.strip()).signals.finished.connect(self.refresh)

    def upgrade_selected(self):
        if not self.site_key: return
        _, d = self._selected_device()
        if not d or not d.get("upgradable"):
            QtWidgets.QMessageBox.information(self, "Upgrade", "No upgrade available."); return
        run_in_thread(self.pool, self.ctrl.upgrade_device, self.site_key, d.get("mac")).signals.finished.connect(self.refresh)

    def bulk_upgrade(self):
        if not self.site_key: return
        upgs = [d for d in self.devices if d.get("upgradable")]
        if not upgs: QtWidgets.QMessageBox.information(self, "Bulk Upgrade", "No devices require upgrade."); return
        if QtWidgets.QMessageBox.question(self, "Bulk Upgrade", f"Send upgrade to {len(upgs)} device(s)?") != QtWidgets.QMessageBox.Yes: return
        for d in upgs: run_in_thread(self.pool, self.ctrl.upgrade_device, self.site_key, d.get("mac"))
        QtWidgets.QMessageBox.information(self, "Bulk Upgrade", "Upgrade commands sent.")

    def bulk_locate_on(self):
        if not self.site_key: return
        devs = self._selected_devices()
        if not devs: QtWidgets.QMessageBox.information(self, "Bulk Locate", "Select one or more devices."); return
        for d in devs: run_in_thread(self.pool, self.ctrl.set_locate, self.site_key, d.get("mac"), True)
        QtWidgets.QMessageBox.information(self, "Bulk Locate", f"Locate ON sent to {len(devs)} device(s).")

    def bulk_locate_off(self):
        if not self.site_key: return
        devs = self._selected_devices()
        if not devs: QtWidgets.QMessageBox.information(self, "Bulk Locate", "Select one or more devices."); return
        for d in devs: run_in_thread(self.pool, self.ctrl.set_locate, self.site_key, d.get("mac"), False)
        QtWidgets.QMessageBox.information(self, "Bulk Locate", f"Locate OFF sent to {len(devs)} device(s).")
