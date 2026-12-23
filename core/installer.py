import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from core.rules_db import BASE_SKIP_EXTRACT, CATEGORIES, LIVE_UNSAFE_PREFIXES
from core.settings import get_app_install_dir

CREATE_NO_WINDOW = 0x08000000

def register_lml_mod(lml_dir: Path, folder_name: str):
    mods_xml = lml_dir / "mods.xml"
    if not mods_xml.exists(): return
    try:
        tree = ET.parse(mods_xml); root = tree.getroot()
        mods_el, lo_el = root.find("Mods"), root.find("LoadOrder")
        if mods_el is None or lo_el is None: return
        if not any(m.get("folder") == folder_name for m in mods_el.findall("Mod")):
            m = ET.SubElement(mods_el, "Mod", {"folder": folder_name})
            ET.SubElement(m, "Name").text = folder_name
            ET.SubElement(m, "Enabled").text = "true"
            ET.SubElement(m, "Overwrite").text = "false"
            ET.SubElement(m, "DisabledGroups")
            lo = ET.SubElement(lo_el, "Mod"); lo.text = folder_name
            ET.indent(tree, space="  ")
            tree.write(mods_xml, encoding="utf-8", xml_declaration=True)
    except Exception: pass

def unregister_lml_mod(lml_dir: Path, folder_name: str):
    mods_xml = lml_dir / "mods.xml"
    if not mods_xml.exists(): return
    try:
        tree = ET.parse(mods_xml); root = tree.getroot()
        mods_el, lo_el = root.find("Mods"), root.find("LoadOrder")
        if mods_el is not None:
            for m in list(mods_el.findall("Mod")):
                if m.get("folder") == folder_name: mods_el.remove(m)
        if lo_el is not None:
            for lo in list(lo_el.findall("Mod")):
                if lo.text == folder_name: lo_el.remove(lo)
        ET.indent(tree, space="  ")
        tree.write(mods_xml, encoding="utf-8", xml_declaration=True)
    except Exception: pass

def find_extractor():
    meipass = Path(getattr(sys, "_MEIPASS", "")) if hasattr(sys, "_MEIPASS") else None
    candidates = []
    if meipass: candidates.append(("7z", str(meipass / "tools" / "7z.exe")))
    candidates.append(("7z", str(get_app_install_dir() / "tools" / "7z.exe")))
    candidates.append(("7z", r"C:\Program Files\7-Zip\7z.exe"))
    candidates.append(("7z", r"C:\Program Files (x86)\7-Zip\7z.exe"))
    candidates.append(("winrar", r"C:\Program Files\WinRAR\WinRAR.exe"))
    candidates.append(("winrar", r"C:\Program Files (x86)\WinRAR\WinRAR.exe"))
    for kind, p in candidates:
        if Path(p).exists(): return kind, p
    return None, None

def extract_archive(pkg: Path, dest: Path):
    if pkg.suffix.lower() == ".zip":
        with zipfile.ZipFile(pkg, "r") as z: z.extractall(dest)
        return True
    kind, tool = find_extractor()
    if kind == "7z":
        subprocess.run([tool, "x", str(pkg), f"-o{dest}", "-y"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW)
        return True
    if kind == "winrar":
        subprocess.run([tool, "x", "-ibck", "-y", str(pkg), f"{dest}\\"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW)
        return True
    return False

def install_single_archive(pkg: Path, game_dir: str, live_mode: bool = True):
    g = Path(game_dir); lml_dir = g / "lml"; lml_dir.mkdir(exist_ok=True)
    results = []
    if live_mode and any(x.lower() in pkg.name.lower() for x in LIVE_UNSAFE_PREFIXES):
        return [f"[PULADO MODO LIVE] {pkg.name}"]
    with tempfile.TemporaryDirectory() as tmp:
        sub = Path(tmp) / "pkg"; sub.mkdir(parents=True, exist_ok=True)
        if not extract_archive(pkg, sub):
            return [f"[SEM EXTRATOR .RAR/.7Z] {pkg.name}"]
        for f in sub.rglob("*"):
            if f.is_file() and f.suffix.lower() in {".asi", ".ini", ".dat"}:
                if "\\lml\\" in str(f).lower() or "/lml/" in str(f).lower(): continue
                if f.name in BASE_SKIP_EXTRACT: continue
                if live_mode and f.name.startswith(LIVE_UNSAFE_PREFIXES): continue
                shutil.copy2(f, g / f.name); results.append(f"[RAIZ] {f.name}")
        for xml in sub.rglob("install.xml"):
            mf = xml.parent
            if mf.name.lower() == "stream":
                results.append(f"[BLOQUEADO] 'stream' solto ignorado"); continue
            if "red_dead_offline" in mf.name.lower() and live_mode:
                results.append(f"[PULADO MODO LIVE] {mf.name}"); continue
            shutil.copytree(mf, lml_dir / mf.name, dirs_exist_ok=True)
            register_lml_mod(lml_dir, mf.name)
            results.append(f"[LML + MODS.XML] {mf.name}")
    return results

def pre_scan_conflicts(mods_dir: str, game_dir: str):
    m, g = Path(mods_dir), Path(game_dir)
    installed_lml = {p.name.lower() for p in (g / "lml").iterdir() if p.is_dir()} if (g / "lml").exists() else set()
    pkgs = [p for p in m.rglob("*") if p.is_file() and p.suffix.lower() in {".zip", ".rar", ".7z"} and "_Quarentena" not in str(p)]
    warnings, safe = [], []
    names = " ".join([p.name.lower() for p in pkgs])
    if ("beautiful" in names or "-fuck that's beautiful-" in installed_lml) and ("seasons" in names or "seasons" in installed_lml):
        warnings.append("⚠️ Conflito Grafico: -Fuck That's Beautiful- e Seasons juntos!")
    if "bloodlust" in names and "bloodcrave" in names:
        warnings.append("⚠️ Conflito de Sangue: BloodLust 1.4 e BloodCrave 1.2 juntos!")
    if "catalogue" in names and "red_dead_offline" not in installed_lml:
        warnings.append("ℹ️ Dependencia: Catalogue Improvements exige Red Dead Offline.")
    for p in pkgs:
        if any(x in p.name.lower() for x in ["seasons", "bloodlust-1154", "red_dead_offline", "bountiesexpansion", "dogcompanion", "crime"]):
            warnings.append(f"• Alerta: {p.name}")
        else:
            safe.append(f"• Seguro: {p.name}")
    return warnings, safe

def deduplicate_and_organize(mods_dir: str):
    m = Path(mods_dir)
    if not m.exists(): return []
    logs = []
    for f in list(m.iterdir()):
        if f.is_file() and re.search(r"\(\d+\)", f.stem):
            clean = re.sub(r"\s*\(\d+\)", "", f.stem) + f.suffix
            if (m / clean).exists(): f.unlink(); logs.append(f"[DUPLICADO REMOVIDO] {f.name}")
            else: logs.append(f"[PRIORIDADE MANTIDA] {f.name}")
    for cat in CATEGORIES: (m / cat).mkdir(exist_ok=True)
    for f in list(m.iterdir()):
        if not f.is_file() or f.suffix.lower() not in {".zip", ".rar", ".7z"}: continue
        moved = False
        for cat, kws in CATEGORIES.items():
            if any(k.lower() in f.name.lower() for k in kws):
                dest = m / cat / f.name
                if dest.exists(): dest.unlink()
                shutil.move(str(f), str(dest)); logs.append(f"[ORGANIZADO] {f.name} -> {cat}"); moved = True; break
        if not moved:
            other = m / "06 - Outros Mods"; other.mkdir(exist_ok=True)
            shutil.move(str(f), str(other / f.name)); logs.append(f"[ORGANIZADO] {f.name} -> 06 - Outros Mods")
    return logs

def smart_install_folder(mods_dir: str, game_dir: str, live_mode: bool = True, progress_cb=None):
    m = Path(mods_dir)
    archives = [p for p in m.rglob("*") if p.is_file() and p.suffix.lower() in {".zip", ".rar", ".7z"} and "_Quarentena" not in str(p) and "MODS RDR2" not in str(p)]
    results = []
    for idx, pkg in enumerate(archives, 1):
        if progress_cb: progress_cb(f"Processando ({idx}/{len(archives)}): {pkg.name}")
        results.extend(install_single_archive(pkg, game_dir, live_mode=live_mode))
    return results
