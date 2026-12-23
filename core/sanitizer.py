"""
Sanitizer Universal & Cofre de Saves - RDR2 Mod Studio
- Whitelist rigorosa de arquivos originais da Rockstar
- Reconhece e organiza Raiz, LML, scripts/, stream e ModManager
- Protege pastas de dados auxiliares (RampageFiles, PDOR Presets, HuntingService)
- Faz backup dos Saves em Meus Documentos antes de qualquer alteracao
"""

import os
import shutil
import zipfile
import datetime
import xml.etree.ElementTree as ET
from pathlib import Path
from core.settings import get_data_dir

# 1. ARQUIVOS ORIGINAIS DA ROCKSTAR (NUNCA MOVER OU ALTERAR)
VANILLA_FOLDERS = {"12on7", "redistributables", "x64"}
VANILLA_EXES = {"rdr2.exe", "playrdr2.exe"}
VANILLA_DLLS = {
    "amd_ags_x64.dll", "bink2w64.dll", "dxilconv7.dll", "oo2core_5_win64.dll",
    "nvlowlatencyvk.dll", "nvngx_dlss.dll", "vulkan-1.dll"
}

# 2. PASTAS DE DADOS DE MODS NA RAIZ (DEVEM PERMANECER NA RAIZ)
MOD_DATA_FOLDERS = {
    "rampagefiles", "pdor presets", "huntingservice", "modmanager", "scripts", "lml"
}

# 3. EXTENSOES CLASSIFICADAS
EXT_ROOT_SCRIPTS = {".asi"}
EXT_CONFIGS = {".ini", ".dat"}
EXT_STREAM_MODELS = {".ytd", ".ydr", ".ydd", ".yft", ".ymt", ".pso"}
EXT_AUDIO = {".awc"}
EXT_DOTNET = {".cs", ".vb"}
EXT_ARCHIVES = {".zip", ".rar", ".7z"}

HOOK_DLLS = {"dinput8.dll", "version.dll", "scripthookrdr2.dll"}


def get_vault_dir() -> Path:
    vault = get_data_dir() / "vault"
    vault.mkdir(parents=True, exist_ok=True)
    return vault


def find_rdr2_documents_dir() -> Path:
    user_docs = Path(os.environ.get("USERPROFILE", "")) / "Documents" / "Rockstar Games" / "Red Dead Redemption 2"
    if user_docs.exists():
        return user_docs
    onedrive_docs = Path(os.environ.get("USERPROFILE", "")) / "OneDrive" / "Documentos" / "Rockstar Games" / "Red Dead Redemption 2"
    if onedrive_docs.exists():
        return onedrive_docs
    return None


def backup_full_vault(game_dir: Path) -> tuple[bool, str]:
    """Salva backup preventivo dos saves e da configuracao de mods."""
    try:
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        target_vault = get_vault_dir() / f"backup_{timestamp}"
        target_vault.mkdir(parents=True, exist_ok=True)

        docs = find_rdr2_documents_dir()
        if docs:
            prof = docs / "Profiles"
            if prof.exists():
                shutil.copytree(prof, target_vault / "Saves_Profiles", dirs_exist_ok=True)
            sys_xml = docs / "Settings" / "system.xml"
            if sys_xml.exists():
                shutil.copy2(sys_xml, target_vault / "system.xml")

        mods_xml = game_dir / "lml" / "mods.xml"
        if mods_xml.exists():
            shutil.copy2(mods_xml, target_vault / "mods.xml")

        return True, str(target_vault)
    except Exception as e:
        return False, str(e)


def audit_and_sanitize(game_dir_str: str) -> dict:
    """Executa a sanitizacao inteligente em todas as pastas do jogo."""
    game_dir = Path(game_dir_str)
    if not game_dir.exists():
        return {"success": False, "msg": "Pasta do jogo nao encontrada."}

    ok_vault, vault_path = backup_full_vault(game_dir)

    actions = []
    warnings = []

    lml_dir = game_dir / "lml"
    lml_dir.mkdir(parents=True, exist_ok=True)
    lml_stream = lml_dir / "stream"
    lml_stream.mkdir(parents=True, exist_ok=True)

    scripts_dir = game_dir / "scripts"
    scripts_dir.mkdir(parents=True, exist_ok=True)

    # 1. Alerta de conflito de dinput8 vs version.dll
    if (game_dir / "dinput8.dll").exists() and (game_dir / "version.dll").exists():
        warnings.append("Detectado 'dinput8.dll' E 'version.dll' juntos. Isso costuma gerar crash ou tela preta.")

    # 2. Varrer pasta LML
    for item in list(lml_dir.iterdir()):
        if item.is_file():
            ext = item.suffix.lower()
            name_low = item.name.lower()

            # ASI ou Hook DLL jogado dentro de LML -> Mover para a Raiz
            if ext in EXT_ROOT_SCRIPTS or name_low in HOOK_DLLS:
                dest = game_dir / item.name
                shutil.move(str(item), str(dest))
                actions.append(f"Movido '{item.name}' de LML para a Raiz do jogo.")

            # Textura solta jogada na pasta LML sem subpasta -> Mover para stream/
            elif ext in EXT_STREAM_MODELS or ext in EXT_AUDIO:
                dest = lml_stream / item.name
                shutil.move(str(item), str(dest))
                actions.append(f"Organizada textura '{item.name}' para lml/stream/.")

            # Script .NET jogado em LML -> Mover para scripts/
            elif ext in EXT_DOTNET:
                dest = scripts_dir / item.name
                shutil.move(str(item), str(dest))
                actions.append(f"Movido script .NET '{item.name}' para scripts/.")

    # 3. Varrer pasta scripts/
    for item in list(scripts_dir.iterdir()):
        if item.is_file():
            ext = item.suffix.lower()
            name_low = item.name.lower()

            # ASI jogado dentro de scripts/ -> Mover para Raiz
            if ext in EXT_ROOT_SCRIPTS or name_low in HOOK_DLLS:
                dest = game_dir / item.name
                shutil.move(str(item), str(dest))
                actions.append(f"Movido script ASI '{item.name}' de scripts/ para a Raiz.")

    # 4. Varrer a Raiz do jogo
    for item in list(game_dir.iterdir()):
        name_low = item.name.lower()

        # Pular arquivos originais protegidos
        if name_low in VANILLA_FOLDERS or name_low in VANILLA_EXES or name_low in VANILLA_DLLS:
            continue
        if name_low.endswith(".rpf") or name_low.startswith("ffx_fsr2"):
            continue

        if item.is_dir():
            # Se for pasta de dados de mod permitida na raiz, nao mexer
            if name_low in MOD_DATA_FOLDERS:
                continue

            # Se for pasta com install.xml jogada na raiz -> Mover para lml/
            if (item / "install.xml").exists():
                dest = lml_dir / item.name
                shutil.move(str(item), str(dest))
                actions.append(f"Movido mod LML '{item.name}' da Raiz para lml/{item.name}/.")
                _register_in_mods_xml(lml_dir, item.name)

        elif item.is_file():
            ext = item.suffix.lower()

            # Texturas soltas jogadas na raiz -> Mover para lml/stream/
            if ext in EXT_STREAM_MODELS:
                dest = lml_stream / item.name
                shutil.move(str(item), str(dest))
                actions.append(f"Movida textura '{item.name}' da Raiz para lml/stream/.")

            # Scripts C# (.cs) soltos na raiz -> Mover para scripts/
            elif ext in EXT_DOTNET:
                dest = scripts_dir / item.name
                shutil.move(str(item), str(dest))
                actions.append(f"Movido script .NET '{item.name}' da Raiz para scripts/.")

            # Zips esquecidos na raiz -> Extrair e organizar
            elif ext in EXT_ARCHIVES and ext == ".zip":
                if _extract_and_sort_zip(item, game_dir, lml_dir, lml_stream, scripts_dir):
                    actions.append(f"Descompactado e distribuido arquivos do pacote esquecido: '{item.name}'.")
                    try: os.remove(item)
                    except Exception: pass

    return {
        "success": True,
        "actions": actions,
        "warnings": warnings,
        "vault_path": vault_path
    }


def _extract_and_sort_zip(zip_path: Path, game_dir: Path, lml_dir: Path, lml_stream: Path, scripts_dir: Path) -> bool:
    try:
        with zipfile.ZipFile(zip_path, 'r') as z:
            for member in z.infolist():
                if member.is_dir(): continue
                fname = Path(member.filename).name
                ext = Path(fname).suffix.lower()
                name_low = fname.lower()

                if ext in EXT_ROOT_SCRIPTS or ext in EXT_CONFIGS or name_low in HOOK_DLLS:
                    target = game_dir / fname
                elif ext in EXT_STREAM_MODELS or ext in EXT_AUDIO:
                    target = lml_stream / fname
                elif ext in EXT_DOTNET:
                    target = scripts_dir / fname
                else:
                    target = lml_stream / fname

                with z.open(member) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst)
        return True
    except Exception:
        return False


def _register_in_mods_xml(lml_dir: Path, mod_folder_name: str):
    xml_path = lml_dir / "mods.xml"
    if not xml_path.exists():
        root = ET.Element("Mods")
        tree = ET.ElementTree(root)
    else:
        try:
            tree = ET.parse(xml_path)
            root = tree.getroot()
        except Exception:
            root = ET.Element("Mods")
            tree = ET.ElementTree(root)

    exists = any(m.text and m.text.strip().lower() == mod_folder_name.lower() for m in root.findall("Mod"))
    if not exists:
        new_mod = ET.SubElement(root, "Mod")
        new_mod.text = mod_folder_name
        ET.indent(tree, space="  ", level=0)
        tree.write(xml_path, encoding="utf-8", xml_declaration=True)
