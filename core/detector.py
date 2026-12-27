import ctypes
import os
import re
import winreg
from pathlib import Path

class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]

def get_ram_info():
    stat = MEMORYSTATUSEX()
    stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
    total_gb = stat.ullTotalPhys / (1024 ** 3)
    avail_gb = stat.ullAvailPhys / (1024 ** 3)
    return round(total_gb, 1), round(avail_gb, 1), stat.dwMemoryLoad

def find_game_dir():
    candidates = []
    # 1. Registro Rockstar
    for reg_path in [
        r"SOFTWARE\WOW6432Node\Rockstar Games\Red Dead Redemption 2",
        r"SOFTWARE\Rockstar Games\Red Dead Redemption 2"
    ]:
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, reg_path) as k:
                val, _ = winreg.QueryValueEx(k, "InstallFolder")
                if val:
                    candidates.append(Path(val))
        except OSError:
            pass

    # 2. Discos locais C..Z
    for drv in "DEFGCH":
        candidates.append(Path(f"{drv}:/Red Dead Redemption 2"))
        candidates.append(Path(f"{drv}:/Jogos/Red Dead Redemption 2"))
        candidates.append(Path(f"{drv}:/Games/Red Dead Redemption 2"))
        candidates.append(Path(f"{drv}:/SteamLibrary/steamapps/common/Red Dead Redemption 2"))
        candidates.append(Path(f"{drv}:/Program Files/Rockstar Games/Red Dead Redemption 2"))
        candidates.append(Path(f"{drv}:/Program Files (x86)/Steam/steamapps/common/Red Dead Redemption 2"))

    for c in candidates:
        if (c / "RDR2.exe").exists():
            return str(c)
    return ""

def check_base_health(game_dir: str):
    if not game_dir or not Path(game_dir).exists():
        return {}
    g = Path(game_dir)
    return {
        "RDR2.exe": (g / "RDR2.exe").exists(),
        "ScriptHookRDR2.dll": (g / "ScriptHookRDR2.dll").exists(),
        "ASI Loader (version/dinput8)": (g / "version.dll").exists() or (g / "dinput8.dll").exists(),
        "LML (vfs.asi)": (g / "vfs.asi").exists(),
        "Pasta lml": (g / "lml").is_dir(),
        "Rampage.asi (F5)": (g / "Rampage.asi").exists(),
    }

def fix_modmanager_path(game_dir: str):
    mm_dir = Path(game_dir) / "ModManager"
    if not mm_dir.exists():
        return 0
    updated = 0
    for cfg in mm_dir.rglob("*.config"):
        try:
            txt = cfg.read_text(encoding="utf-8", errors="ignore")
            new_txt = re.sub(r"[A-Za-z]:\\[^<\"]+Red Dead[^<\"]*", game_dir, txt)
            if new_txt != txt:
                cfg.write_text(new_txt, encoding="utf-8")
                updated += 1
        except Exception:
            pass
    return updated

def get_settings_dir():
    return Path.home() / "Documents" / "Rockstar Games" / "Red Dead Redemption 2" / "Settings"

def read_system_xml_info():
    sxml = get_settings_dir() / "system.xml"
    if not sxml.exists():
        return {"exists": False, "api": "Desconhecido", "reflection": "Desconhecido"}
    txt = sxml.read_text(encoding="utf-8", errors="ignore")
    api = "DX12" if "kSettingAPI_DX12" in txt else ("Vulkan" if "kSettingAPI_Vulkan" in txt else "Padrao")
    m = re.search(r"<reflectionQuality>kSettingLevel_(\w+)</reflectionQuality>", txt)
    refl = m.group(1) if m else "?"
    return {"exists": True, "api": api, "reflection": refl}

def apply_vram_profile(vram_gb: int):
    sxml = get_settings_dir() / "system.xml"
    if not sxml.exists():
        return False, "O system.xml ainda não existe. Abra o jogo uma vez primeiro."
    bak = sxml.with_suffix(".xml.bak")
    txt = sxml.read_text(encoding="utf-8", errors="ignore")
    bak.write_text(txt, encoding="utf-8")

    if vram_gb <= 4:
        refl, vol, tex = "Low", "Low", "Medium"
    elif vram_gb <= 6:
        refl, vol, tex = "High", "Low", "High"
    elif vram_gb <= 8:
        refl, vol, tex = "High", "Medium", "Ultra"
    else:
        refl, vol, tex = "Ultra", "High", "Ultra"

    txt = re.sub(r"(<reflectionQuality>kSettingLevel_)\w+(</reflectionQuality>)", rf"\g<1>{refl}\g<2>", txt)
    txt = re.sub(r"(<volumetricsQuality>kSettingLevel_)\w+(</volumetricsQuality>)", rf"\g<1>{vol}\g<2>", txt)
    txt = re.sub(r"(<textureQuality>kSettingLevel_)\w+(</textureQuality>)", rf"\g<1>{tex}\g<2>", txt)
    sxml.write_text(txt, encoding="utf-8")
    return True, f"Perfil {vram_gb}GB aplicado (Reflexos: {refl}, Texturas: {tex}, Volumetria: {vol})."

def read_longer_days(game_dir: str):
    ini = Path(game_dir) / "longer_days.ini"
    if not ini.exists():
        return None
    txt = ini.read_text(encoding="utf-8", errors="ignore")
    def grab(key, default):
        m = re.search(rf"^{key}=([0-9.]+)", txt, re.M)
        return float(m.group(1)) if m else default
    return {
        "day_time": grab("day_time", 10.0),
        "night_time": grab("night_time", 3.0),
        "day_start": int(grab("day_start", 6)),
        "day_end": int(grab("day_end", 19)),
    }

def write_longer_days(game_dir: str, day_time: float, night_time: float, day_start: int = 6, day_end: int = 19):
    ini = Path(game_dir) / "longer_days.ini"
    if not ini.exists():
        return False
    txt = ini.read_text(encoding="utf-8", errors="ignore")
    txt = re.sub(r"^day_time=[0-9.]+", f"day_time={day_time:.1f}", txt, flags=re.M)
    txt = re.sub(r"^night_time=[0-9.]+", f"night_time={night_time:.1f}", txt, flags=re.M)
    txt = re.sub(r"^day_start=\d+", f"day_start={day_start}", txt, flags=re.M)
    txt = re.sub(r"^day_end=\d+", f"day_end={day_end}", txt, flags=re.M)
    ini.write_text(txt, encoding="utf-8")
    return True
