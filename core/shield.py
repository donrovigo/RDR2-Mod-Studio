import sys
import ctypes
from ctypes import wintypes
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw
from core.settings import find_rockstar_launcher, find_social_club_helper

CREATE_NO_WINDOW = 0x08000000
TH32CS_SNAPPROCESS = 0x00000002

class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", wintypes.LONG),
        ("dwFlags", wintypes.DWORD), ("szExeFile", wintypes.WCHAR * 260)
    ]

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

def is_shield_active() -> bool:
    try:
        r = subprocess.run(["netsh", "advfirewall", "firewall", "show", "rule", "name=Blindagem_RDR2"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW)
        return r.returncode == 0
    except Exception: return False

def enable_shield(game_dir: str):
    rdr2 = str(Path(game_dir) / "RDR2.exe")
    launcher = find_rockstar_launcher() or r"C:\Program Files\Rockstar Games\Launcher\Launcher.exe"
    social = find_social_club_helper()
    disable_shield(kill_launcher=False)
    for name, prog in [("Blindagem_RDR2", rdr2), ("Blindagem_Launcher", launcher), ("Blindagem_Social", social)]:
        if prog and Path(prog).exists():
            subprocess.run(["netsh", "advfirewall", "firewall", "add", "rule", f"name={name}", "dir=out", "action=block", f"program={prog}", "enable=yes"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW)

def disable_shield(kill_launcher: bool = True):
    for name in ["Blindagem_RDR2", "Blindagem_Launcher", "Blindagem_Social"]:
        subprocess.run(["netsh", "advfirewall", "firewall", "delete", "rule", f"name={name}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW)
    if kill_launcher and not is_process_running("RDR2.exe"):
        for proc in ["Launcher.exe", "LauncherPatcher.exe", "SocialClubHelper.exe"]:
            subprocess.run(["taskkill", "/f", "/im", proc], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW)

def open_launcher_free():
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
