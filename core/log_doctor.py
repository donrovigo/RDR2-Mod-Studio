import re
import shutil
from pathlib import Path
from core.detector import get_settings_dir
from core.rules_db import CONFLICT_GROUPS
from core.installer import register_lml_mod, unregister_lml_mod

HIGH_RISK = {"BountiesExpansion.asi", "DogComapnion.asi", "Seasons.asi", "Seasons", "red_dead_offline", "TPU.asi", "NPCDespawnSolvedReworked.asi", "crime_law"}
MED_RISK  = {"EnemyHealing.asi", "RealisticNPCBehavior.asi", "AutoLooting2027.asi", "HuntingService.asi", "Kaptain's GameConfig"}

def get_active_mods(game_dir: str):
    g = Path(game_dir)
    asis = sorted([p.name for p in g.glob("*.asi")]) if g.exists() else []
    lml_dir = g / "lml"
    lmls = sorted([p.name for p in lml_dir.iterdir() if p.is_dir()]) if lml_dir.exists() else []
    return asis, lmls

def list_quarantine_items(quarantine_root: str):
    q = Path(quarantine_root)
    if not q.exists(): return []
    items = []
    for f in q.glob("*.asi"):
        r = "HIGH" if f.name in HIGH_RISK else ("MED" if f.name in MED_RISK else "LOW")
        items.append({"name": f.name, "type": "ASI", "path": str(f), "risk": r})
    lq = q / "LML"
    if lq.exists():
        for d in lq.iterdir():
            if d.is_dir():
                r = "HIGH" if d.name in HIGH_RISK else ("MED" if d.name in MED_RISK else "LOW")
                items.append({"name": d.name, "type": "LML", "path": str(d), "risk": r})
    return items

def restore_quarantine_item(item_path: str, game_dir: str):
    src, g = Path(item_path), Path(game_dir)
    if not src.exists(): return False, "Item não encontrado na quarentena."
    if src.is_file():
        for sib in src.parent.glob(f"{src.stem}.*"):
            shutil.move(str(sib), str(g / sib.name))
        return True, f"'{src.name}' restaurado na raiz!"
    if src.is_dir():
        dest = g / "lml" / src.name
        if dest.exists(): shutil.rmtree(dest, ignore_errors=True)
        shutil.move(str(src), str(dest))
        register_lml_mod(g / "lml", src.name)
        return True, f"Pasta LML '{src.name}' restaurada e registrada no mods.xml!"
    return False, "Tipo desconhecido."

def quarantine_path(src: str, quarantine_root: str):
    s, q = Path(src), Path(quarantine_root)
    q.mkdir(parents=True, exist_ok=True)
    if s.is_file():
        moved = []
        for f in s.parent.glob(f"{s.stem}.*"):
            d = q / f.name
            if d.exists(): d.unlink()
            shutil.move(str(f), str(d)); moved.append(f.name)
        return f"Isolado: {', '.join(moved)}"
    if s.is_dir():
        if s.parent.name.lower() == "lml":
            unregister_lml_mod(s.parent, s.name)
        d = q / "LML" / s.name; d.parent.mkdir(parents=True, exist_ok=True)
        if d.exists(): shutil.rmtree(d, ignore_errors=True)
        shutil.move(str(s), str(d))
        return f"Pasta LML '{s.name}' isolada e removida do mods.xml."
    return "Nada movido."

def analyze_system(game_dir: str, quarantine_dir: str):
    issues, g = [], Path(game_dir)
    if not g.exists():
        return [{"level": "ERR", "title": "Pasta do jogo não encontrada", "detail": "Selecione onde fica RDR2.exe.", "fix": None}]
    for bad_q in ("_Quarentena", "Quarentena", "_Disabled"):
        if (g / bad_q).exists():
            issues.append({"level": "ERR", "title": f"Quarentena interna perigosa ({bad_q})", "detail": "O ScriptHook V2 lê subpastas! Mova para fora da pasta do jogo.", "fix": ("quarantine_folder", str(g / bad_q))})
    lml_dir = g / "lml"
    if lml_dir.exists():
        for h in lml_dir.rglob("*.asi"):
            issues.append({"level": "WARN", "title": f"ASI oculto em LML: {h.parent.name}/{h.name}", "detail": "ScriptHook carrega esse .asi mesmo desmarcado no ModManager.", "fix": ("quarantine_folder", str(h.parent))})
        if (lml_dir / "stream").exists():
            issues.append({"level": "ERR", "title": "Pasta solta 'lml/stream'", "detail": "Pode travar o carregamento da interface.", "fix": ("quarantine_folder", str(lml_dir / "stream"))})
    sh_log = g / "ScriptHookRDR2.log"
    if sh_log.exists():
        txt = sh_log.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"\[Error\]\s*\[SCRIPT\]\s*(.+?)\s+caused an error!", txt):
            ap = Path(m.group(1).strip())
            if ap.exists():
                issues.append({"level": "ERR", "title": f"Erro de script: {ap.name}", "detail": "Acusado no ScriptHookRDR2.log.", "fix": ("quarantine_file", str(ap))})
    asis, lmls = get_active_mods(game_dir)
    all_active = set(asis) | set(lmls)
    for grp in CONFLICT_GROUPS:
        found = [x for x in grp["items"] if x in all_active]
        if len(found) >= 2:
            issues.append({"level": "WARN", "title": f"Conflito/Peso: {grp['name']}", "detail": f"Ativos juntos: {', '.join(found)}. {grp['msg']}", "fix": None})
    sga = list(get_settings_dir().glob("sga_*")) if get_settings_dir().exists() else []
    if sga:
        issues.append({"level": "INFO", "title": f"{len(sga)} arquivo(s) de shader (sga_*)", "detail": "Cache da GPU. Limpar destrava loading sem tocar em saves.", "fix": ("clean_shaders", "")})
    if not issues:
        issues.append({"level": "OK", "title": "Tudo limpo!", "detail": f"{len(asis)} scripts .asi e {len(lmls)} mods LML saudáveis.", "fix": None})
    return issues

def clean_shaders():
    sdir = get_settings_dir()
    if not sdir.exists(): return 0
    n = 0
    for f in sdir.glob("sga_*"):
        try: f.unlink(); n += 1
        except Exception: pass
    return n
