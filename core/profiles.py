import json
from datetime import datetime
from pathlib import Path
from core.detector import get_settings_dir
from core.log_doctor import get_active_mods, quarantine_path, restore_quarantine_item
from core.settings import get_data_dir

def _prof_dir() -> Path:
    d = get_data_dir() / "profiles"
    d.mkdir(parents=True, exist_ok=True)
    return d

def list_profiles():
    return sorted([p.stem for p in _prof_dir().glob("*.json")])

def save_profile(name: str, game_dir: str):
    clean = "".join(c for c in name if c.isalnum() or c in (" ", "_", "-")).strip()
    if not clean: return False, "Nome invalido."
    asis, lmls = get_active_mods(game_dir)
    sxml = get_settings_dir() / "system.xml"
    sc = sxml.read_text(encoding="utf-8", errors="ignore") if sxml.exists() else ""
    data = {"name": clean, "saved_at": datetime.now().strftime("%d/%m/%Y %H:%M"), "asis": asis, "lmls": lmls, "system_xml": sc}
    (_prof_dir() / f"{clean}.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    return True, f"Perfil '{clean}' salvo ({len(asis)} ASI / {len(lmls)} LML)!"

def apply_profile(name: str, game_dir: str, quarantine_dir: str):
    pf = _prof_dir() / f"{name}.json"
    if not pf.exists(): return False, "Perfil nao encontrado."
    data = json.loads(pf.read_text(encoding="utf-8"))
    t_asi, t_lml = set(data.get("asis", [])), set(data.get("lmls", []))
    c_asi, c_lml = get_active_mods(game_dir)
    g, q = Path(game_dir), Path(quarantine_dir)
    for a in c_asi:
        if a not in t_asi: quarantine_path(str(g / a), quarantine_dir)
    for l in c_lml:
        if l not in t_lml: quarantine_path(str(g / "lml" / l), quarantine_dir)
    for a in t_asi:
        if not (g / a).exists() and (q / a).exists(): restore_quarantine_item(str(q / a), game_dir)
    for l in t_lml:
        if not (g / "lml" / l).exists() and (q / "LML" / l).exists(): restore_quarantine_item(str(q / "LML" / l), game_dir)
    if data.get("system_xml"):
        sxml = get_settings_dir() / "system.xml"; sxml.parent.mkdir(parents=True, exist_ok=True)
        sxml.write_text(data["system_xml"], encoding="utf-8")
    return True, f"Perfil '{name}' aplicado ({len(t_asi)} ASI / {len(t_lml)} LML)!"
