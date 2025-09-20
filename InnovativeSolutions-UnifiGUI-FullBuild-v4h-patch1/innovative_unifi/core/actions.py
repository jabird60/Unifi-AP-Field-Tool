import paramiko, socket

def set_inform(host: str, ssh_user: str, ssh_pass: str, inform_url: str, timeout: int = 10):
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(hostname=host, username=ssh_user, password=ssh_pass, timeout=timeout, banner_timeout=timeout, auth_timeout=timeout)
        cmd = f"mca-cli-op set-inform {inform_url}"
        stdin, stdout, stderr = client.exec_command(cmd, timeout=timeout)
        rc = stdout.channel.recv_exit_status()
        if rc != 0:
            err = stderr.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"set-inform failed rc={rc}: {err[:160]}")
    except (paramiko.ssh_exception.SSHException, socket.error) as e:
        raise RuntimeError(f"SSH error: {e}")
    finally:
        try: client.close()
        except Exception: pass

import re
import paramiko

def _ssh_run(ip, user, pw, cmd, timeout=12):
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(ip, username=user, password=pw, timeout=timeout, look_for_keys=False, allow_agent=False)
    try:
        _, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
        out = stdout.read().decode("utf-8", "ignore")
        err = stderr.read().decode("utf-8", "ignore")
        return out, err
    finally:
        try: ssh.close()
        except Exception: pass

def get_ap_identity(ip, user, pw):
    """
    Returns dict with best-effort identity: {'mac': 'xx:xx:..', 'model': 'U6-Lite'}
    Tries mca-cli-op info, then sysfs, then ip link parsing.
    """
    # Try mca-cli-op info (common on UniFi APs)
    try:
        out, _ = _ssh_run(ip, user, pw, "mca-cli-op info || ubntbox mca-cli-op info || true")
        mac = None
        model = None
        m = re.search(r'"mac"\s*:\s*"([0-9a-f:]{12,17})"', out, re.I)
        if m: mac = m.group(1).lower()
        m2 = re.search(r'"model"\s*:\s*"([^"]+)"', out, re.I)
        if m2: model = m2.group(1)
        if not mac:
            # Sometimes shown as "primary" or similar
            m3 = re.search(r'(?:primary|board|eth0).*?([0-9a-f]{2}(?::[0-9a-f]{2}){5})', out, re.I|re.S)
            if m3: mac = m3.group(1).lower()
        if mac or model:
            return {"mac": mac or "", "model": model or ""}
    except Exception:
        pass

    # Try sysfs
    for iface in ("eth0","eth1","br0"):
        try:
            out, _ = _ssh_run(ip, user, pw, f"cat /sys/class/net/{iface}/address || true")
            mac = (out or "").strip().lower()
            if re.match(r'^[0-9a-f]{2}(?::[0-9a-f]{2}){5}$', mac):
                return {"mac": mac, "model": ""}
        except Exception:
            continue

    # Fallback to ip link parse
    try:
        out, _ = _ssh_run(ip, user, pw, "ip link | sed -n 's/.*link\/ether \([0-9a-f:]*\).*/\1/p' | head -n1 || true")
        mac = (out or "").strip().lower()
        if re.match(r'^[0-9a-f]{2}(?::[0-9a-f]{2}){5}$', mac):
            return {"mac": mac, "model": ""}
    except Exception:
        pass

    return {"mac": "", "model": ""}
