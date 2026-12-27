import sys
import time
import ctypes
from ctypes import wintypes
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw
from core.settings import find_rockstar_launcher, find_social_club_helper

CREATE_NO_WINDOW = 0x08000000
TH32CS_SNAPPROCESS = 0x00000002
NETSH_TIMEOUT = 5

_shield_cache_val = False
_shield_cache_ts = 0.0
_SHIELD_CACHE_TTL = 4.0

class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", wintypes.LONG),
        ("dwFlags", wintypes.DWORD), ("szExeFile", wintypes.WCHAR * 260)
    ]

def _run_hidden(cmd, timeout=NETSH_TIMEOUT):
    return subprocess.run(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=CREATE_NO_WINDOW,
        timeout=timeout,
    )

def is_admin():
    try: return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception: return False

def restart_as_admin(script_path: str):
    if getattr(sys, "frozen", False):
        ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, "", str(Path(sys.executable).parent), 1)
    else:
        ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, f'"{script_path}"', str(Path(script_path).parent), 1)

def is_process_running(exe_name: str) -> bool:
    exe_target = exe_name.lower()
    hSnap = ctypes.windll.kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if hSnap == -1: return False
    pe = PROCESSENTRY32W(); pe.dwSize = ctypes.sizeof(PROCESSENTRY32W)
    try:
        if ctypes.windll.kernel32.Process32FirstW(hSnap, ctypes.byref(pe)):
            while True:
                if pe.szExeFile.lower() == exe_target: return True
                if not ctypes.windll.kernel32.Process32NextW(hSnap, ctypes.byref(pe)): break
    finally:
        ctypes.windll.kernel32.CloseHandle(hSnap)
    return False

def is_shield_active(force: bool = False) -> bool:
    global _shield_cache_val, _shield_cache_ts
    now = time.monotonic()
    if (not force) and (now - _shield_cache_ts) < _SHIELD_CACHE_TTL:
        return _shield_cache_val
    try:
        r = _run_hidden(["netsh", "advfirewall", "firewall", "show", "rule", "name=Blindagem_RDR2"])
        _shield_cache_val = (r.returncode == 0)
    except Exception:
        pass
    _shield_cache_ts = now
    return _shield_cache_val

def get_shield_details() -> dict:
    out = {}
    for label, name in [("RDR2", "Blindagem_RDR2"), ("Launcher", "Blindagem_Launcher"), ("Social", "Blindagem_Social")]:
        try:
            r = _run_hidden(["netsh", "advfirewall", "firewall", "show", "rule", f"name={name}"])
            out[label] = (r.returncode == 0)
        except Exception:
            out[label] = False
    return out

def enable_shield(game_dir: str) -> bool:
    global _shield_cache_val, _shield_cache_ts
    rdr2 = str(Path(game_dir) / "RDR2.exe")
    launcher = find_rockstar_launcher() or r"C:\Program Files\Rockstar Games\Launcher\Launcher.exe"
    social = find_social_club_helper()
    disable_shield(kill_launcher=False)
    ok_rdr2 = False
    for name, prog in [("Blindagem_RDR2", rdr2), ("Blindagem_Launcher", launcher), ("Blindagem_Social", social)]:
        if prog and Path(prog).exists():
            try:
                r = _run_hidden([
                    "netsh", "advfirewall", "firewall", "add", "rule",
                    f"name={name}", "dir=out", "action=block",
                    f"program={prog}", "enable=yes",
                ])
                if name == "Blindagem_RDR2" and r.returncode == 0:
                    ok_rdr2 = True
            except Exception:
                pass
    _shield_cache_val = ok_rdr2
    _shield_cache_ts = time.monotonic()
    return ok_rdr2

def disable_shield(kill_launcher: bool = True):
    global _shield_cache_val, _shield_cache_ts
    for name in ["Blindagem_RDR2", "Blindagem_Launcher", "Blindagem_Social"]:
        try:
            _run_hidden(["netsh", "advfirewall", "firewall", "delete", "rule", f"name={name}"])
        except Exception:
            pass
    if kill_launcher and not is_process_running("RDR2.exe"):
        for proc in ["Launcher.exe", "LauncherPatcher.exe", "SocialClubHelper.exe"]:
            try:
                _run_hidden(["taskkill", "/f", "/im", proc])
            except Exception:
                pass
    _shield_cache_val = False
    _shield_cache_ts = time.monotonic()

def open_launcher_free() -> bool:
    disable_shield(kill_launcher=True)
    launcher = find_rockstar_launcher()
    if launcher and Path(launcher).exists():
        subprocess.Popen([launcher])
        return True
    return False

def make_tray_icon(color_rgb):
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pts = [(32, 4), (58, 14), (54, 40), (32, 60), (10, 40), (6, 14)]
    d.polygon(pts, fill=color_rgb, outline=(255, 255, 255, 255))
    return img
