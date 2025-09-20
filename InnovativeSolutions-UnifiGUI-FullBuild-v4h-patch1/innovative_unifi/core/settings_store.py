import json, os
from typing import Any, Dict
try:
    from platformdirs import PlatformDirs  # type: ignore
except Exception:
    PlatformDirs = None  # fallback path used

APP_NAME = "InnovativeSolutions-UnifiGUI"
APP_AUTHOR = "InnovativeSolutions"

def _default_path() -> str:
    # Fallback to repo-local file if platformdirs is missing
    local = os.path.join(os.path.dirname(__file__), "..", "..", "settings.json")
    local = os.path.abspath(local)
    if PlatformDirs is None:
        return local
    # Use OS config dir so git pulls won't overwrite settings
    dirs = PlatformDirs(appname=APP_NAME, appauthor=APP_AUTHOR, roaming=True)
    cfg_dir = dirs.user_config_dir  # macOS: ~/Library/Application Support/... ; Win: %APPDATA% ; Linux: ~/.config
    os.makedirs(cfg_dir, exist_ok=True)
    return os.path.join(cfg_dir, "settings.json")

class SettingsStore:
    def __init__(self, path: str = None):
        self.path = path or _default_path()

    def load(self) -> Dict[str, Any]:
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def save(self, data: Dict[str, Any]) -> None:
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
