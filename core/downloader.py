import hashlib
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from core.rules_db import APP_NAME, APP_VERSION

GAME_DOMAIN = "reddeadredemption2"
V3_BASE = "https://api.nexusmods.com/v3"
V1_BASE = "https://api.nexusmods.com/v1"
UA = f"RDR2ModStudio/{APP_VERSION.lstrip('v')} (Windows)"

class NexusApiError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status

GITHUB_TOOLS = [
    {
        "id": "ultimate_asi_loader",
        "name": "Ultimate ASI Loader (dinput8.dll)",
        "repo": "ThirteenAG/Ultimate-ASI-Loader",
        "match": "Ultimate-ASI-Loader_x64.zip",
        "target": "root_dinput8",
        "desc": "Carregador moderno de arquivos .asi (alternativa atualizada ao version.dll)."
    },
    {
        "id": "scripthook_dotnet_v2",
        "name": "ScriptHookRDR2DotNet V2",
        "repo": "Halen84/ScriptHookRDR2DotNet-V2",
        "match": ".zip",
        "target": "root_zip",
        "desc": "Suporte opcional para mods escritos em .NET/C#."
    },
]

CURATED_NEXUS_MODS = [
    ("ScriptHookRDR2 V2", 1472, "Base obrigatoria"),
    ("Longer Days", 41, "Ciclo dia/noite"),
    ("Stash That Lantern", 333, "Lanterna no cinto"),
    ("Gun Metal Rework", 648, "Visual de armas"),
    ("Gun Tricks", 818, "Giros de revolver"),
    ("Remove Speed Limits", 975, "Correr em cidades"),
    ("Map Redesign Dark", 1027, "Mapa escuro"),
    ("WhyEm's BloodCrave / BloodLust", 1154, "Sangue realista"),
    ("A Modest Memory Pool Booster", 1504, "Pool de memória"),
    ("PlayerCleaner", 1513, "Limpar personagem"),
    ("Improved Hitmarkers V2", 1517, "Mira discreta"),
    ("Kick NPCs", 1698, "Chutar NPCs"),
    ("Shove NPCs", 1703, "Empurrar NPCs"),
    ("Disable Horse Holstering", 1857, "Não guardar arma"),
    ("Immersive Scenarios", 1889, "Animacoes de NPC"),
    ("Colorful Weapon Icons", 1985, "Icones coloridos"),
    ("Bandit Hideouts", 2213, "140+ esconderijos"),
    ("Remove Satchel", 2235, "Remover bolsa"),
    ("Smoking Complete", 2827, "Fumar livremente"),
    ("Interaction Target Marker", 5311, "Seta em NPCs"),
    ("Stable Cam", 5410, "Camera estavel"),
    ("Ped Damage Overhaul Reloaded", 6635, "Fisica de tiros"),
    ("Clear Dead Eye", 7955, "Dead-Eye limpo"),
    ("Masked (No Bounty)", 8287, "Mascara funcional"),
    ("Fearless Horses", 9137, "Cavalo corajoso"),
    ("Immersive Duels", 10787, "Duelos classicos"),
]

def _safe_filename(name: str) -> str:
    return re.sub(r'[<>:"/\\|?*]', "_", str(name)).strip() or "mod_download.zip"

def _nexus_headers(api_key: str = "") -> dict:
    h = {
        "User-Agent": UA,
        "Accept": "application/json",
        "Application-Name": APP_NAME,
        "Application-Version": APP_VERSION.lstrip("v"),
    }
    if api_key and api_key.strip():
        h["apikey"] = api_key.strip()
    return h

def _http_error_ptbr(status: int, detail: str = "") -> str:
    msgs = {
        400: "Chave de download invalida (400). Gere um novo link nxm:// no site.",
        401: "API Key inválida ou ausente (401). Verifique sua chave do Nexus Mods.",
        403: "Download direto bloqueado (403): conta Free precisa usar 'Mod Manager Download' (nxm://) no site, ou o arquivo está em quarentena/moderação.",
        404: "Mod ou arquivo não encontrado na API do Nexus (404).",
        410: "Link de download expirado (410). Clique novamente no site para gerar outro.",
        422: "Parâmetro inválido enviado para a API do Nexus (422).",
        451: "Mod marcado como conteúdo adulto (451). Verifique a idade na sua conta do Nexus.",
    }
    base = msgs.get(status, f"Erro HTTP {status} na API do Nexus.")
    return f"{base} {detail}".strip()

def _request_json(url: str, api_key: str = "", timeout: int = 15):
    req = urllib.request.Request(url, headers=_nexus_headers(api_key))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise NexusApiError(e.code, _http_error_ptbr(e.code)) from e

def _unwrap_data(payload):
    if isinstance(payload, dict) and "data" in payload:
        return payload["data"]
    return payload

def _extract_cdn_uri(links_payload):
    data = _unwrap_data(links_payload)
    if isinstance(data, list) and data:
        first = data[0]
        if isinstance(first, dict):
            return first.get("URI") or first.get("url") or first.get("uri") or ""
        if isinstance(first, str):
            return first
    if isinstance(data, dict):
        return data.get("URI") or data.get("url") or data.get("uri") or ""
    return ""

def download_file_with_progress(url: str, dest_path: Path, expected_md5: str = "", progress_cb=None) -> Path:
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    part = dest_path.with_suffix(dest_path.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    md5 = hashlib.md5()
    downloaded = 0
    with urllib.request.urlopen(req, timeout=45) as resp:
        total = int(resp.headers.get("Content-Length") or 0)
        with open(part, "wb") as f:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                f.write(chunk)
                md5.update(chunk)
                downloaded += len(chunk)
                if progress_cb:
                    pct = (downloaded / total * 100.0) if total > 0 else 0.0
                    progress_cb(downloaded, total, pct)
    if expected_md5 and md5.hexdigest().lower() != expected_md5.lower():
        part.unlink(missing_ok=True)
        raise ValueError("O MD5 não confere! Download corrompido.")
    if dest_path.exists():
        dest_path.unlink()
    part.rename(dest_path)
    return dest_path

def download_github_release_asset(repo: str, name_contains: str, dest_dir: Path, progress_cb=None):
    api_url = f"https://api.github.com/repos/{repo}/releases/latest"
    req = urllib.request.Request(api_url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    tag = data.get("tag_name", "latest")
    assets = data.get("assets", [])
    chosen = next((a for a in assets if name_contains.lower() in a.get("name", "").lower()), None)
    if not chosen and assets:
        chosen = next((a for a in assets if a.get("name", "").lower().endswith(".zip")), assets[0])
    if not chosen:
        raise RuntimeError(f"Nenhum arquivo compatível em {repo} ({tag}).")
    dest = dest_dir / _safe_filename(chosen["name"])
    download_file_with_progress(chosen["browser_download_url"], dest, progress_cb=progress_cb)
    return dest, tag

# ==================== NEXUS API v3 (PUBLICO + AUTENTICADO) ====================
def _normalize_mod(m: dict) -> dict:
    stats = m.get("stats") or {}
    author = m.get("author")
    if isinstance(author, dict):
        author = author.get("name") or author.get("username") or ""
    mfv = m.get("main_file_version") or {}
    if not isinstance(mfv, dict):
        mfv = {}
    return {
        "global_id": str(m.get("id") or ""),
        "game_scoped_id": int(m.get("game_scoped_id") or m.get("mod_id") or 0),
        "name": str(m.get("name") or "Sem nome"),
        "summary": str(m.get("summary") or m.get("description") or ""),
        "version": str(m.get("version") or mfv.get("version") or "?"),
        "author": str(author or ""),
        "downloads": stats.get("downloads") or m.get("mod_downloads") or 0,
        "endorsements": stats.get("endorsements") or m.get("endorsement_count") or 0,
        "main_file_id": mfv.get("game_scoped_id") or mfv.get("file_id") or mfv.get("id"),
        "scan_status": str(mfv.get("security_scan_status") or ""),
    }

def nexus_v3_trending(api_key: str = "", game: str = GAME_DOMAIN):
    payload = _request_json(f"{V3_BASE}/games/{game}/trending-mods", api_key=api_key)
    data = _unwrap_data(payload)
    items = data if isinstance(data, list) else (data.get("mods") or data.get("items") or [])
    out = []
    for m in items:
        if not isinstance(m, dict):
            continue
        nm = _normalize_mod(m)
        if not nm.get("game_scoped_id"):
            mp_url = str(m.get("mod_page_url") or nm.get("mod_page_url") or "")
            mm = re.search(r"/mods/(\d+)", mp_url)
            if mm:
                nm["game_scoped_id"] = int(mm.group(1))
        out.append(nm)
    return out

def nexus_v3_get_mod(mod_id: int, api_key: str = "", game: str = GAME_DOMAIN):
    payload = _request_json(f"{V3_BASE}/games/{game}/mods/{int(mod_id)}", api_key=api_key)
    data = _unwrap_data(payload)
    return _normalize_mod(data if isinstance(data, dict) else {})

def nexus_v3_changelogs(game_scoped_mod_id: int, api_key: str = "", game: str = GAME_DOMAIN):
    info = nexus_v3_get_mod(game_scoped_mod_id, api_key=api_key, game=game)
    global_id = info.get("global_id")
    if not global_id:
        return info, []
    try:
        payload = _request_json(f"{V3_BASE}/mods/{urllib.parse.quote(global_id)}/changelogs", api_key=api_key)
        data = _unwrap_data(payload)
        items = data if isinstance(data, list) else (data.get("changelogs") or data.get("items") or [])
        return info, items
    except NexusApiError:
        return info, []

def nexus_v3_file_info(file_game_scoped_id: int, api_key: str = "", game: str = GAME_DOMAIN):
    payload = _request_json(f"{V3_BASE}/games/{game}/mod-file-versions/{int(file_game_scoped_id)}", api_key=api_key)
    data = _unwrap_data(payload)
    return data if isinstance(data, dict) else {}

# ==================== VALIDACAO / NXM / DOWNLOAD (v3 + FALLBACK v1) ====================
def parse_nxm_url(nxm_url: str):
    if not nxm_url.lower().startswith("nxm://"):
        return None
    u = urllib.parse.urlparse(nxm_url)
    m = re.match(r"^/mods/(\d+)/files/(\d+)", u.path)
    if not m:
        return None
    qs = urllib.parse.parse_qs(u.query)
    return {
        "game": u.netloc.lower(),
        "mod_id": int(m.group(1)),
        "file_id": int(m.group(2)),
        "key": (qs.get("key") or [None])[0],
        "expires": (qs.get("expires") or [None])[0],
    }

def nexus_validate_key(api_key: str):
    if not api_key or not api_key.strip():
        return False, False, "Sem API Key"
    data = _request_json(f"{V1_BASE}/users/validate.json", api_key=api_key)
    return True, bool(data.get("is_premium", False)), data.get("name", "Usuário")

def nexus_get_download_link_hybrid(mod_id: int, file_id: int, api_key: str,
                                   nxm_key: str = None, nxm_expires: str = None,
                                   game: str = GAME_DOMAIN) -> str:
    qs = ""
    if nxm_key and nxm_expires:
        qs = f"?key={urllib.parse.quote(str(nxm_key))}&expires={urllib.parse.quote(str(nxm_expires))}"

    # 1) Tenta API v3 oficial primeiro (suporta Premium, Direct Download e arquivos oficiais)
    try:
        links_v3 = _request_json(f"{V3_BASE}/games/{game}/mod-file-versions/{int(file_id)}/download-link{qs}", api_key=api_key)
        uri = _extract_cdn_uri(links_v3)
        if uri:
            return uri
    except NexusApiError as e:
        if e.status in (400, 401, 403, 410, 451):
            raise

    # 2) Fallback automatico para API v1 estavel
    links_v1 = _request_json(f"{V1_BASE}/games/{game}/mods/{int(mod_id)}/files/{int(file_id)}/download_link.json{qs}", api_key=api_key)
    uri = _extract_cdn_uri(links_v1)
    if not uri:
        raise NexusApiError(403, _http_error_ptbr(403))
    return uri

def nexus_download_file(mod_id: int, file_id: int, api_key: str, dest_dir: Path,
                        nxm_key: str = None, nxm_expires: str = None,
                        game: str = GAME_DOMAIN, progress_cb=None):
    scan_status = ""
    fname = f"mod_{mod_id}_{file_id}.zip"
    try:
        finfo = nexus_v3_file_info(file_id, api_key=api_key, game=game)
        scan_status = str(finfo.get("security_scan_status") or "").lower()
        if scan_status in ("quarantined", "infected", "suspicious"):
            raise NexusApiError(403, f"Arquivo bloqueado pelo antivírus do Nexus ({scan_status}).")
        fname = _safe_filename(finfo.get("file_name") or finfo.get("name") or fname)
        if not fname.lower().endswith((".zip", ".rar", ".7z")):
            fname += ".zip"
    except NexusApiError as e:
        if e.status == 403 and "antivirus" in str(e).lower():
            raise

    cdn_url = nexus_get_download_link_hybrid(mod_id, file_id, api_key, nxm_key=nxm_key, nxm_expires=nxm_expires, game=game)
    if fname.startswith("mod_") and "." in urllib.parse.urlparse(cdn_url).path:
        url_name = Path(urllib.parse.urlparse(cdn_url).path).name
        if url_name.lower().endswith((".zip", ".rar", ".7z")):
            fname = _safe_filename(url_name)
    dest = dest_dir / fname
    download_file_with_progress(cdn_url, dest, progress_cb=progress_cb)
    return dest

def nexus_direct_download_main(mod_id: int, api_key: str, dest_dir: Path,
                               game: str = GAME_DOMAIN, progress_cb=None):
    """Baixa o arquivo MAIN de um mod direto via API v3 (com fallback v1)."""
    file_id = None
    version = "?"
    scan_status = ""

    try:
        minfo = nexus_v3_get_mod(mod_id, api_key=api_key, game=game)
        version = minfo.get("version") or "?"
        scan_status = (minfo.get("scan_status") or "").lower()
        if minfo.get("main_file_id"):
            file_id = int(minfo["main_file_id"])
    except NexusApiError as e:
        if e.status == 451:
            raise

    if not file_id:
        v1_files = _request_json(f"{V1_BASE}/games/{game}/mods/{int(mod_id)}/files.json", api_key=api_key)
        all_f = v1_files.get("files", [])
        mains = [f for f in all_f if f.get("category_name") == "MAIN"] or all_f
        if not mains:
            raise NexusApiError(404, "Nenhum arquivo MAIN encontrado para este mod.")
        mains.sort(key=lambda x: x.get("uploaded_timestamp", 0), reverse=True)
        file_id = int(mains[0]["file_id"])
        version = mains[0].get("version", version)

    if scan_status in ("quarantined", "infected", "suspicious"):
        raise NexusApiError(403, f"Arquivo bloqueado pelo antivírus do Nexus ({scan_status}).")

    dest = nexus_download_file(mod_id, file_id, api_key, dest_dir, game=game, progress_cb=progress_cb)
    return dest, version, (scan_status or "ok")

def nexus_mod_files_page(mod_id: int, game: str = GAME_DOMAIN) -> str:
    return f"https://www.nexusmods.com/{game}/mods/{int(mod_id)}?tab=files"