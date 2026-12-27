import json
import os
import sys
import winreg
from pathlib import Path

def get_app_install_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent

def get_data_dir() -> Path:
    base = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "RDR2ModStudio"
    for sub in ("", "profiles", "reports", "downloads"):
        (base / sub).mkdir(parents=True, exist_ok=True)
    return base

def get_settings_path() -> Path:
    return get_data_dir() / "settings.json"

def load_settings() -> dict:
    p = get_settings_path()
    defaults = {
        "game_dir": "",
        "mods_dir": str(Path(r"D:\MODS") if Path(r"D:\MODS").exists() else (get_data_dir() / "downloads")),
        "quarantine_dir": "",
        "nexus_api_key": "",
        "auto_arm_on_map": False,
        "auto_off_on_close": True,
        "live_mode": True,
    }
    if p.exists():
        try:
            defaults.update(json.loads(p.read_text(encoding="utf-8")))
        except Exception:
            pass
    if not defaults["quarantine_dir"]:
        defaults["quarantine_dir"] = str(Path(defaults["mods_dir"]) / "_Quarentena")
    return defaults

def save_settings(data: dict):
    get_settings_path().write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

def find_rockstar_launcher() -> str:
    for reg_path in (
        r"SOFTWARE\WOW6432Node\Rockstar Games\Launcher",
        r"SOFTWARE\Rockstar Games\Launcher",
    ):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, reg_path) as k:
                folder, _ = winreg.QueryValueEx(k, "InstallFolder")
                exe = Path(folder) / "Launcher.exe"
                if exe.exists():
                    return str(exe)
        except OSError:
            pass
    fallback = Path(r"C:\Program Files\Rockstar Games\Launcher\Launcher.exe")
    return str(fallback) if fallback.exists() else ""

def find_social_club_helper() -> str:
    for c in (
        Path(r"C:\Program Files\Social Club\SocialClubHelper.exe"),
        Path(r"C:\Program Files\Rockstar Games\Social Club\SocialClubHelper.exe"),
    ):
        if c.exists():
            return str(c)
    return r"C:\Program Files\Social Club\SocialClubHelper.exe"
