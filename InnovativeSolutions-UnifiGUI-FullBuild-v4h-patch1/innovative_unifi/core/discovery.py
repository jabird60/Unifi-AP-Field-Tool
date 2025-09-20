import socket, time, ipaddress, psutil

def _parse_tlvs(buf: bytes):
    out = {}
    i = 0
    if len(buf) >= 4 and buf[0:4] == b"\x01\x00\x00\x00":
        i = 4
    while i + 3 <= len(buf):
        t = buf[i]
        l = int.from_bytes(buf[i+1:i+3], 'big')
        i += 3
        if i + l > len(buf):
            break
        v = buf[i:i+l]
        i += l
        out.setdefault(t, []).append(v)
    return out

def _first_str(tlvs, tcode):
    vals = tlvs.get(tcode, [])
    if not vals: return None
    try:
        return vals[0].decode('utf-8', errors='ignore').strip('\x00').strip()
    except Exception:
        return None

def _first_bytes(tlvs, tcode):
    vals = tlvs.get(tcode, [])
    return vals[0] if vals else None

def _broadcast_targets():
    targets = {"255.255.255.255"}
    for ifname, addrs in psutil.net_if_addrs().items():
        for a in addrs:
            if a.family == socket.AF_INET:
                ip = a.address
                netmask = a.netmask or "255.255.255.0"
                try:
                    net = ipaddress.IPv4Network(f"{ip}/{netmask}", strict=False)
                    targets.add(str(net.broadcast_address))
                except Exception:
                    pass
    return list(targets)

def discover_unifi_devices(timeout=6, attempts=3):
    # Return list of dicts: {ip, mac, model, hostname}.
    # Sends UDP/10001 discovery to each interface broadcast and 255.255.255.255.
    message = b"\x01\x00\x00\x00"
    found = {}
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.settimeout(1.25)

    targets = _broadcast_targets()
    end = time.time() + timeout
    try:
        while attempts > 0 and time.time() < end:
            attempts -= 1
            for dst in targets:
                try:
                    sock.sendto(message, (dst, 10001))
                except Exception:
                    continue
            t_end = time.time() + 1.25
            while time.time() < t_end:
                try:
                    data, addr = sock.recvfrom(8192)
                except socket.timeout:
                    break
                ip = addr[0]
                tlvs = _parse_tlvs(data)
                mac_b = _first_bytes(tlvs, 0x01)
                mac = ":".join(f"{b:02x}" for b in mac_b) if mac_b else ""
                model = _first_str(tlvs, 0x0b) or _first_str(tlvs, 0x0c) or "Unknown"
                ip_b = _first_bytes(tlvs, 0x02)
                if ip_b and len(ip_b) == 4:
                    try:
                        ip = socket.inet_ntoa(ip_b)
                    except Exception:
                        pass
                host = _first_str(tlvs, 0x0a) or ""
                key = mac or ip
                if key and key not in found:
                    found[key] = {"ip": ip, "mac": mac, "model": model, "hostname": host}
    finally:
        try: sock.close()
        except Exception: pass

    return list(found.values())