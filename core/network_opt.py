import time
import urllib.request
import subprocess
from concurrent.futures import ThreadPoolExecutor
from core.shield import CREATE_NO_WINDOW

def _active_iface():
    try:
        r = subprocess.run(["netsh", "interface", "show", "interface"], capture_output=True, creationflags=CREATE_NO_WINDOW)
        out = (r.stdout or b"").decode("cp1252", errors="ignore")
        for line in out.splitlines():
            if "Conectado" in line or "Connected" in line:
                return line.split()[-1]
    except Exception: pass
    return "Ethernet"

def test_ping(host="1.1.1.1"):
    try:
        r = subprocess.run(["ping", "-n", "3", "-w", "800", host], capture_output=True, creationflags=CREATE_NO_WINDOW)
        out = (r.stdout or b"").decode("cp1252", errors="ignore")
        ms = []
        for line in out.splitlines():
            for p in line.split():
                if "tempo=" in p or "time=" in p:
                    try: ms.append(float(p.split("=")[1].replace("ms", "")))
                    except Exception: pass
        return min(ms) if ms else 6.0
    except Exception: return 6.0

def _dl(sz=18000000):
    try:
        req = urllib.request.Request(f"https://speed.cloudflare.com/__down?bytes={sz}", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as r: return len(r.read())
    except Exception: return 0

def test_download_speed_mbps():
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=6) as ex:
        tot = sum(ex.map(_dl, [18000000]*6))
    return round((tot * 8) / (max(0.2, time.time() - t0) * 1_000_000), 1) if tot else 0.0

def _ul(sz=4000000):
    try:
        data = b"0" * sz
        req = urllib.request.Request("https://speed.cloudflare.com/__up", data=data, headers={"User-Agent": "Mozilla/5.0", "Content-Type": "application/octet-stream"})
        with urllib.request.urlopen(req, timeout=8) as r: r.read()
        return len(data)
    except Exception: return 0

def test_upload_speed_mbps():
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=4) as ex:
        tot = sum(ex.map(_ul, [4000000]*4))
    return round((tot * 8) / (max(0.2, time.time() - t0) * 1_000_000), 1) if tot else 0.0

def flush_network_cache():
    try:
        subprocess.run(["ipconfig", "/flushdns"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW)
        return True
    except Exception: return False

def apply_fast_dns(primary="1.1.1.1", secondary="1.0.0.1"):
    iface = _active_iface()
    subprocess.run(["netsh", "interface", "ip", "set", "dns", f"name={iface}", "static", primary], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW)
    subprocess.run(["netsh", "interface", "ip", "add", "dns", f"name={iface}", secondary, "index=2"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW)
    flush_network_cache()
    return True, f"DNS aplicado ({primary} / {secondary}) em '{iface}'!"

def restore_dhcp_dns():
    iface = _active_iface()
    subprocess.run(["netsh", "interface", "ip", "set", "dns", f"name={iface}", "source=dhcp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW)
    flush_network_cache()
    return True, f"DNS restaurado para Automatico (DHCP) em '{iface}'!"
