import requests

class ControllerClient:
    def __init__(self, store):
        self.store = store
        self.sess = requests.Session()
        self.sess.verify = bool(store.get("verify_ssl", False))
        self.sess.headers.update({"Accept":"application/json"})
        self.url = (store.get("controller_url") or "").rstrip("/")
        self.user = store.get("controller_user") or ""
        self.pw = store.get("controller_pass") or ""
        self.api_base = None
        self.last_error = ""

    def _set_csrf_header(self):
        for k in ("csrf_token","X-CSRF-Token","TOKEN"):
            if k in self.sess.cookies:
                self.sess.headers["X-CSRF-Token"] = self.sess.cookies.get(k)
                break

    def login(self):
        self.last_error = ""
        if not self.url or not self.user or not self.pw:
            self.last_error = "Missing URL/username/password"
            return False
        payload = {"username": self.user, "password": self.pw, "remember": True}
        tries = [
            (f"{self.url}/api/auth/login", "os-root", f"{self.url}/proxy/network"),
            (f"{self.url}/proxy/network/api/auth/login", "os-proxy", f"{self.url}/proxy/network"),
            (f"{self.url}/api/login", "legacy", self.url),
        ]
        for endpoint, mode, api_base in tries:
            try:
                r = self.sess.post(endpoint, json=payload, timeout=20)
                if r.status_code == 200:
                    self.api_base = api_base
                    self._set_csrf_header()
                    return True
                else:
                    self.last_error = f"{mode} HTTP {r.status_code}: {r.text[:160]}"
            except Exception as e:
                self.last_error = f"{mode} error: {e}"
        return False

    def logout(self):
        for base in filter(None, [self.api_base, self.url]):
            for path in ("/api/auth/logout", "/api/logout"):
                try:
                    self.sess.post(f"{base}{path}", timeout=10)
                except Exception:
                    pass

    def _base(self):
        return self.api_base or self.url

    def get_sites(self):
        r = self.sess.get(f"{self._base()}/api/self/sites", timeout=25)
        r.raise_for_status()
        return r.json().get("data", [])

    def get_devices(self, site_key: str):
        r = self.sess.get(f"{self._base()}/api/s/{site_key}/stat/device", timeout=30)
        r.raise_for_status()
        return r.json().get("data", [])

    def adopt_device(self, site_key: str, mac: str) -> bool:
        r = self.sess.post(f"{self._base()}/api/s/{site_key}/cmd/devmgr",
                           json={"cmd":"adopt","mac":mac}, timeout=30)
        return r.status_code == 200

    def set_alias(self, site_key: str, device_id: str, alias: str) -> bool:
        r = self.sess.put(f"{self._base()}/api/s/{site_key}/rest/device/{device_id}",
                          json={"name": alias}, timeout=30)
        return r.status_code in (200,201)

    def set_locate(self, site_key: str, mac: str, enable: bool=True) -> bool:
        r = self.sess.post(f"{self._base()}/api/s/{site_key}/cmd/devmgr",
                           json={"cmd":"set-locate","mac":mac,"locate":enable}, timeout=30)
        return r.status_code == 200

    def upgrade_device(self, site_key: str, mac: str) -> bool:
        r = self.sess.post(f"{self._base()}/api/s/{site_key}/cmd/devmgr",
                           json={"cmd":"upgrade","mac":mac}, timeout=60)
        return r.status_code == 200

    def create_wlan(self, site_key: str, ssid: str, password: str) -> bool:
        payload = {
            "name": ssid,
            "x_passphrase": password,
            "security": "wpapsk",
            "wpa_mode": "wpa2",
            "wpa_enc": "ccmp",
            "bandsteering_mode": "off",
            "fast_roaming_enabled": True,
            "enabled": True,
            "is_guest": False,
            "wlangroup_id": "default"
        }
        r = self.sess.post(f"{self._base()}/api/s/{site_key}/rest/wlanconf",
                           json=payload, timeout=30)
        return r.status_code in (200,201)

    def create_site(self, desc: str):
        r = self.sess.post(f"{self._base()}/api/s/default/rest/site", json={"desc": desc}, timeout=30)
        if r.status_code not in (200,201):
            raise RuntimeError(f"Create site failed: {r.status_code} {r.text[:120]}")
        data = r.json().get("data", [])
        if not data:
            raise RuntimeError("Create site failed: empty response")
        return data[0].get("name")
