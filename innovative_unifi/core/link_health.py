def fmt_mbps(v):
    if v is None: return ""
    try:
        v = int(v)
    except Exception:
        return str(v)
    if v >= 1000:
        return f"{v//1000} G"
    return f"{v} M"

def status_emoji(cur, exp):
    if cur is None or exp is None:
        return "⚪"
    try:
        cur = int(cur); exp = int(exp)
    except Exception:
        return "⚪"
    if cur + 10 < exp: return "🟠"
    return "🟢"

def _uplink_port_entry(device: dict):
    # try device['uplink'] first
    upl = device.get("uplink") or {}
    if upl.get("uplink_mac") or upl.get("name") or upl.get("speed"):
        return upl
    # switches: look in 'port_table'
    for p in device.get("port_table") or []:
        if p.get("is_uplink") or p.get("media") in ("SFP","SFP+"):
            return p
    return None

def get_current_link_mbps(device: dict, prefer_uplink_only: bool=False):
    e = _uplink_port_entry(device) or {}
    spd = e.get("speed") or e.get("port_speed") or device.get("uplink_depth") or None
    if isinstance(spd, str) and spd.endswith("000"):
        try: spd = int(spd)//1000
        except Exception: pass
    return spd

# conservative caps
AP_CAPS = {
    "U6-Lite": 1000, "U6-LR": 1000, "U6-Pro": 2500, "U6-Mesh": 1000, "U6-Enterprise": 2500,
}
SW_CAPS = {
    "USW-Enterprise-8-PoE": 10000, "USW-Enterprise-24": 10000, "USW-24": 1000, "USW-48": 1000,
    "USW-EnterpriseXG-24": 100000, "USW-Aggregation": 10000, "USW-Enterprise-48-PoE": 10000,
}

def infer_ap_max_mbps(model: str):
    for k,v in AP_CAPS.items():
        if k.lower() in (model or "").lower(): return v
    return 1000

def infer_switch_uplink_max_mbps(device: dict):
    model = device.get("model") or ""
    for k,v in SW_CAPS.items():
        if k.lower() in model.lower(): return v
    # if we see an SFP+ uplink, assume 10G
    upl = _uplink_port_entry(device) or {}
    if (upl.get("media") or "").upper().startswith("SFP+"):
        return 10000
    return 1000
