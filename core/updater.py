import json
import re
import shutil
import subprocess
import sys
import threading
import urllib.request
import webbrowser
from pathlib import Path
from core.rules_db import GITHUB_REPO, APP_VERSION
from core.settings import get_data_dir

UA = f"RDR2ModStudio-Updater/{APP_VERSION}"

def _parse_ver(tag: str):
    nums = [int(x) for x in re.findall(r"\d+", tag or "0")]
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums[:3])

def check_for_updates(callback):
    """Consulta a Release mais recente no GitHub em segundo plano."""
    def worker():
        if not GITHUB_REPO or "seu-usuario" in GITHUB_REPO:
            callback(False, "", "", "", "", "", 0)
            return
        url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/vnd.github+json"})
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    latest_tag = data.get("tag_name", "").strip()
                    html_url = data.get("html_url", "")
                    notes = data.get("body", "Melhorias de estabilidade e novos recursos.")
                    assets = data.get("assets", [])

                    chosen = None
                    for a in assets:
                        n = a.get("name", "").lower()
                        if "setup" in n and n.endswith(".exe"):
                            chosen = a; break
                    if not chosen:
                        for a in assets:
                            if a.get("name", "").lower().endswith(".exe"):
                                chosen = a; break

                    a_name = chosen.get("name", "") if chosen else ""
                    a_url = chosen.get("browser_download_url", "") if chosen else ""
                    a_size = int(chosen.get("size", 0)) if chosen else 0

                    has_upd = bool(latest_tag) and (_parse_ver(latest_tag) > _parse_ver(APP_VERSION))
                    callback(has_upd, latest_tag, html_url, notes, a_name, a_url, a_size)
                    return
        except Exception:
            pass
        callback(False, "", "", "", "", "", 0)

    threading.Thread(target=worker, daemon=True).start()

def backup_current_build():
    bak_dir = get_data_dir() / "rollback"
    bak_dir.mkdir(parents=True, exist_ok=True)
    if getattr(sys, "frozen", False):
        cur_exe = Path(sys.executable)
        shutil.copy2(cur_exe, bak_dir / "RDR2_ModStudio_prev.exe")
    else:
        root = Path(__file__).resolve().parent.parent
        for py in root.glob("*.py"):
            shutil.copy2(py, bak_dir / py.name)
    return True

def restore_rollback_build():
    bak_dir = get_data_dir() / "rollback"
    if not bak_dir.exists():
        return False, "Nenhum backup de versao anterior encontrado."
    if getattr(sys, "frozen", False):
        prev = bak_dir / "RDR2_ModStudio_prev.exe"
        if prev.exists():
            subprocess.Popen(["explorer", "/select,", str(prev)])
            return True, f"Backup anterior localizado em:\n{prev}\n\nSubstitua o executavel atual por ele caso queira reverter."
        return False, "Backup do executavel anterior nao encontrado."
    root = Path(__file__).resolve().parent.parent
    restored = 0
    for py in bak_dir.glob("*.py"):
        shutil.copy2(py, root / py.name)
        restored += 1
    if restored:
        return True, "Codigo da versao anterior restaurado! Reinicie o programa."
    return False, "Nenhum arquivo de rollback disponivel."

def download_update_asset(asset_url: str, asset_name: str, progress_cb=None) -> Path:
    upd_dir = get_data_dir() / "updates"
    upd_dir.mkdir(parents=True, exist_ok=True)
    dest = upd_dir / asset_name
    part = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(asset_url, headers={"User-Agent": UA})
    downloaded = 0
    with urllib.request.urlopen(req, timeout=30) as resp:
        total = int(resp.headers.get("Content-Length") or 0)
        with open(part, "wb") as f:
            while True:
                chunk = resp.read(65536)
                if not chunk: break
                f.write(chunk)
                downloaded += len(chunk)
                if progress_cb and total > 0:
                    progress_cb(downloaded / total)
    if dest.exists(): dest.unlink()
    part.rename(dest)
    return dest

def launch_update_installer(installer_path: Path):
    backup_current_build()
    if "setup" in installer_path.name.lower():
        subprocess.Popen([str(installer_path), "/SILENT", "/CLOSEAPPLICATIONS", "/FORCECLOSEAPPLICATIONS"])
    else:
        subprocess.Popen([str(installer_path)])

def open_release_page(url: str):
    if url: webbrowser.open(url)
