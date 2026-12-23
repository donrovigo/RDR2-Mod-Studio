import json
import shutil
import tempfile
import subprocess
import webbrowser
import urllib.request
from pathlib import Path
from datetime import datetime
from core.shield import CREATE_NO_WINDOW

TARGET_CLASSES = {
    "DISPLAY": ("Placa de Video (GPU)", 60),
    "SYSTEM": ("Chipset & Placa-Mae", 240),
    "USB": ("Controlador USB / Chipset", 240),
    "NET": ("Placa de Rede / Wi-Fi", 180),
    "MEDIA": ("Audio & Streaming", 180),
    "SCSIADAPTER": ("Controlador NVMe / SSD", 365),
}

SKIP_KEYWORDS = [
    "wan miniport", "bluetooth", "virtual", "microsoft kernel debug",
    "tunnelbear", "tap-windows", "openvpn", "wireguard", "hamachi", "radmin",
    "microsoft streaming", "loopback", "vjoy", "kinect",
    "acpi", "high precision event", "programmable interrupt", "system timer",
    "direct memory access", "numeric data processor", "motherboard resources",
    "microsoft hyper-v", "composite bus", "umbus", "plug and play", "volume manager",
    "ndis", "ras async", "microsoft basic"
]

CHIPSET_ALLOW = ["amd", "intel", "asus", "asmedia", "ryzen", "smbus", "psp", "gpio", "chipset", "pci express", "xhci", "usb 3."]

def scan_gameplay_drivers():
    ps_cmd = (
        "Get-CimInstance Win32_PnPSignedDriver | "
        "Where-Object { $_.DeviceClass -in @('DISPLAY','SYSTEM','USB','NET','MEDIA','SCSIADAPTER') -and $_.DriverVersion -and $_.DriverDate } | "
        "ForEach-Object { "
        "$dt = if ($_.DriverDate) { $_.DriverDate.ToString('yyyy-MM-dd') } else { '' }; "
        "\"$($_.DeviceClass)|$($_.DeviceName)|$($_.Manufacturer)|$($_.DriverVersion)|$dt\" "
        "}"
    )
    results = []
    seen = set()
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            capture_output=True, text=True, errors="ignore", creationflags=CREATE_NO_WINDOW
        )
        now = datetime.now()
        for line in r.stdout.splitlines():
            parts = line.split("|")
            if len(parts) != 5:
                continue
            cls, name, mfg, ver, date_str = [p.strip() for p in parts]
            if not name or not date_str:
                continue

            nl = name.lower()
            ml = mfg.lower()

            if any(skip in nl for skip in SKIP_KEYWORDS):
                continue

            is_win_inbox_2006 = date_str.startswith("2006-")
            is_nvme_or_sata = (cls == "SCSIADAPTER") or ("nvme" in nl) or ("nvm express" in nl) or ("ahci" in nl)

            # Ignora drivers genericos de 2006 exceto controladores NVMe/AHCI nativos
            if is_win_inbox_2006 and not is_nvme_or_sata:
                continue

            if cls in ("SYSTEM", "USB"):
                if not any(ok in nl or ok in ml for ok in CHIPSET_ALLOW):
                    continue
                if "microsoft" in ml and not any(b in nl for b in ["amd", "intel", "asus", "asmedia"]):
                    continue

            key = (cls, name)
            if key in seen:
                continue
            seen.add(key)

            try:
                dt = datetime.strptime(date_str, "%Y-%m-%d")
                age_days = (now - dt).days
            except Exception:
                age_days = 0

            label, max_age = TARGET_CLASSES.get(cls, ("Dispositivo", 180))
            native_ok = (is_win_inbox_2006 and is_nvme_or_sata)
            outdated = False if native_ok else (age_days > max_age)

            if cls == "DISPLAY":
                impact = "Impacta FPS direto, shaders Vulkan/DX12 e prevencao de crash FFFFFFFF."
            elif cls in ("SYSTEM", "USB"):
                impact = "Gerencia comunicacao CPU <-> GPU/RAM/PCIe e reduz micro-stutters no RDR2."
            elif cls == "NET":
                impact = "Reduz perda de pacotes (jitter) no OBS e estabiliza transmissao."
            elif cls == "MEDIA":
                impact = "Evita chiados no microfone/audio e travamentos no buffer de captura."
            else:
                impact = "Controlador de armazenamento SSD/NVMe — acelera carregamento de texturas 4K."

            results.append({
                "class": cls,
                "category": label,
                "name": name,
                "manufacturer": mfg or "Padrao",
                "version": ver,
                "date": date_str,
                "age_days": age_days,
                "native_ok": native_ok,
                "outdated": outdated,
                "impact": impact,
            })
    except Exception:
        pass

    order = {"DISPLAY": 0, "SYSTEM": 1, "SCSIADAPTER": 2, "USB": 3, "NET": 4, "MEDIA": 5}
    results.sort(key=lambda x: (order.get(x["class"], 9), not x["outdated"], -x["age_days"]))
    return results

def _format_nv_version(win_ver: str) -> str:
    digits = "".join(c for c in win_ver if c.isdigit())
    if len(digits) >= 5:
        last5 = digits[-5:]
        return f"{last5[:3]}.{last5[3:]}"
    return win_ver

def check_nvidia_official_update():
    drivers = scan_gameplay_drivers()
    nv_gpu = next((d for d in drivers if d["class"] == "DISPLAY" and "nvidia" in d["name"].lower()), None)
    if not nv_gpu:
        return {"has_nvidia": False, "msg": "Nenhuma GPU NVIDIA detectada."}

    installed = _format_nv_version(nv_gpu["version"])
    url = (
        "https://gfwsl.geforce.com/services_toolkit/services/com/nvidia/services/AjaxDriverService.php"
        "?func=DriverManualLookup&psid=120&pfid=929&osID=57&languageCode=1033&isWHQL=1&dch=1&sort1=0&numberOfResults=1"
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        info = data["IDS"][0]["downloadInfo"]
        latest = str(info.get("Version", "")).strip()
        dl_url = str(info.get("DownloadURL", "")).strip()
        size_txt = str(info.get("DownloadURLFileSize", "")).strip()
        rel_date = str(info.get("ReleaseDateTime", "")).strip()

        try:
            needs_update = float(latest) > float(installed)
        except Exception:
            needs_update = (latest != installed)

        return {
            "has_nvidia": True,
            "gpu_name": nv_gpu["name"],
            "installed": installed,
            "latest": latest,
            "download_url": dl_url,
            "size": size_txt,
            "date": rel_date,
            "update_available": needs_update,
        }
    except Exception as e:
        return {"has_nvidia": True, "gpu_name": nv_gpu["name"], "installed": installed, "error": str(e)}

def download_install_nvidia_and_clean(download_url: str, log_cb=None):
    tmp_dir = Path(tempfile.gettempdir()) / "RDR2ModStudio_DriverUpd"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    exe_path = tmp_dir / "NVIDIA_GameReady_Official.exe"

    try:
        if log_cb:
            log_cb("Conectando aos servidores oficiais da NVIDIA...")
        req = urllib.request.Request(download_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            total = int(resp.headers.get("Content-Length", 0))
            downloaded = 0
            last_pct = -5
            with open(exe_path, "wb") as f:
                while True:
                    chunk = resp.read(1024 * 512)
                    if not chunk:
                        break
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total > 0:
                        pct = int(downloaded * 100 / total)
                        if pct >= last_pct + 10:
                            last_pct = pct
                            mb_d = downloaded / (1024 * 1024)
                            mb_t = total / (1024 * 1024)
                            if log_cb:
                                log_cb(f"Baixando driver oficial: {mb_d:.0f} MB / {mb_t:.0f} MB ({pct}%)")

        if log_cb:
            log_cb("Download concluido! Executando instalador oficial da NVIDIA...")
        subprocess.run([str(exe_path)], check=False)

        if log_cb:
            log_cb("Limpando arquivos temporarios e pasta C:\\NVIDIA...")
        freed_mb = clean_driver_residue()
        if log_cb:
            log_cb(f"[CONCLUIDO] Residuos limpos! Espaco recuperado: {freed_mb:.1f} MB.")
        return True
    except Exception as e:
        if log_cb:
            log_cb(f"[ERRO] Falha no download/instalacao: {e}")
        return False
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

def update_windows_drivers_official(log_cb=None, filter_keyword: str = ""):
    kw_safe = filter_keyword.replace('"', "").replace("'", "").strip().lower()
    ps_script = f'''
    $Filter = "{kw_safe}"
    $Session = New-Object -ComObject Microsoft.Update.Session
    $Searcher = $Session.CreateUpdateSearcher()
    $SearchResult = $Searcher.Search("IsInstalled=0 and Type='Driver' and IsHidden=0")
    $Updates = $SearchResult.Updates
    $Coll = New-Object -ComObject Microsoft.Update.UpdateColl
    foreach ($u in $Updates) {{
        $t = $u.Title.ToLower()
        if ($Filter -eq "" -or $t.Contains($Filter)) {{
            Write-Output ("ENCONTRADO: " + $u.Title)
            [void]$Coll.Add($u)
        }}
    }}
    if ($Coll.Count -eq 0) {{
        Write-Output "NO_MATCH"
        exit 0
    }}
    $Downloader = $Session.CreateUpdateDownloader()
    $Downloader.Updates = $Coll
    [void]$Downloader.Download()
    $ToInstall = New-Object -ComObject Microsoft.Update.UpdateColl
    foreach ($u in $Coll) {{
        if ($u.IsDownloaded) {{ [void]$ToInstall.Add($u) }}
    }}
    if ($ToInstall.Count -gt 0) {{
        $Installer = $Session.CreateUpdateInstaller()
        $Installer.Updates = $ToInstall
        $Res = $Installer.Install()
        Write-Output ("INSTALADOS: " + $ToInstall.Count + " | REINICIO: " + $Res.RebootRequired)
    }}
    '''
    if log_cb:
        alvo = f"'{filter_keyword}'" if filter_keyword else "todos os dispositivos"
        log_cb(f"Consultando Microsoft Windows Update para {alvo}...")
    r = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_script],
        capture_output=True, text=True, errors="ignore", creationflags=CREATE_NO_WINDOW
    )
    out = r.stdout.strip()
    if "NO_MATCH" in out or not out:
        if log_cb:
            if filter_keyword:
                log_cb(f"Nenhuma atualizacao pendente no Microsoft Update para '{filter_keyword}'.")
            else:
                log_cb("Todos os seus drivers do catalogo Microsoft Update ja estao atualizados!")
        return False
    for line in out.splitlines():
        if log_cb:
            log_cb(line)
    return True

def update_single_driver(drv: dict, nv_info: dict, log_cb=None):
    name_l = drv["name"].lower()
    mfg_l = drv["manufacturer"].lower()

    if drv["class"] == "DISPLAY" and "nvidia" in name_l:
        if nv_info and nv_info.get("download_url"):
            download_install_nvidia_and_clean(nv_info["download_url"], log_cb)
        else:
            if log_cb:
                log_cb("Abrindo pagina oficial de drivers da NVIDIA...")
            webbrowser.open("https://www.nvidia.com/pt-br/geforce/drivers/")
        return

    kw = "realtek" if "realtek" in name_l or "realtek" in mfg_l else (
         "amd" if "amd" in name_l or "amd" in mfg_l or "advanced micro" in mfg_l else (
         "asus" if "asus" in name_l or "asus" in mfg_l else (
         "intel" if "intel" in name_l or "intel" in mfg_l else drv["name"].split()[0])))

    found = update_windows_drivers_official(log_cb, filter_keyword=kw)
    if not found:
        if "amd" in kw:
            if log_cb:
                log_cb("Abrindo pagina oficial AMD Chipset / Adrenalin...")
            webbrowser.open("https://www.amd.com/pt/support/download/drivers.html")
        elif "intel" in kw:
            if log_cb:
                log_cb("Abrindo assistente oficial Intel Driver & Support...")
            webbrowser.open("https://www.intel.com.br/content/www/br/pt/support/detect.html")
        elif "asus" in kw:
            if log_cb:
                log_cb("Abrindo suporte oficial ASUS para placa-mae...")
            webbrowser.open("https://www.asus.com/br/support/")

def _dir_size_bytes(path: Path) -> int:
    total = 0
    try:
        for f in path.rglob("*"):
            if f.is_file():
                total += f.stat().st_size
    except Exception:
        pass
    return total

def clean_driver_residue() -> float:
    targets = [
        Path(r"C:\NVIDIA"),
        Path(r"C:\AMD"),
        Path(r"C:\Intel"),
        Path(tempfile.gettempdir()) / "RDR2ModStudio_DriverUpd",
    ]
    nv_dl = Path(r"C:\ProgramData\NVIDIA Corporation\Downloader")
    if nv_dl.exists():
        for sub in nv_dl.iterdir():
            if sub.is_dir() and sub.name.lower() not in ("config",):
                targets.append(sub)

    freed_bytes = 0
    for p in targets:
        if p.exists():
            freed_bytes += _dir_size_bytes(p)
            shutil.rmtree(p, ignore_errors=True)
    return round(freed_bytes / (1024 * 1024), 1)
