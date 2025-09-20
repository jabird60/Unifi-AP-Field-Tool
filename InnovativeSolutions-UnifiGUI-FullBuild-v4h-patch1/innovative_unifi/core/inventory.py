from typing import List, Dict, Optional
from .discovery import discover_unifi_devices

def _norm_mac(m: Optional[str]) -> str:
    return (m or "").lower()

def scan_inventory(ctrl, site_key: str, include_l2: bool=True) -> List[Dict]:
    out = []
    try:
        ctrl_devs = ctrl.get_devices(site_key)
    except Exception:
        ctrl_devs = []
    by_mac = {_norm_mac(d.get('mac')): d for d in ctrl_devs if d.get('mac')}

    l2 = []
    if include_l2:
        try:
            l2 = discover_unifi_devices(timeout=6, attempts=3)
        except Exception:
            l2 = []
    l2_by_mac = {_norm_mac(d.get('mac')): d for d in l2 if d.get('mac')}

    for mac, d in by_mac.items():
        merged = {
            "source": "controller",
            "adopted": bool(d.get("adopted")),
            "mac": d.get("mac"),
            "ip": d.get("ip"),
            "model": d.get("model"),
            "hostname": d.get("hostname"),
            "name": d.get("name") or d.get("model") or "Device",
            "_id": d.get("_id"),
            "device_raw": d,
            "upgradable": bool(d.get("upgradable")),
        }
        if mac in l2_by_mac:
            l2d = l2_by_mac[mac]
            merged["source"] = "merged"
            merged["ip"] = merged["ip"] or l2d.get("ip")
            merged["model"] = merged["model"] or l2d.get("model")
            merged["hostname"] = merged["hostname"] or l2d.get("hostname")
        out.append(merged)

    for mac, d in l2_by_mac.items():
        if mac in by_mac: continue
        out.append({
            "source": "l2",
            "adopted": False,
            "mac": d.get("mac"),
            "ip": d.get("ip"),
            "model": d.get("model"),
            "hostname": d.get("hostname"),
            "name": d.get("model") or "AP",
            "_id": None,
            "device_raw": d,
            "upgradable": False,
        })
    return out
