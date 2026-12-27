import os
import sys
import time
import io
import shutil
import winsound
import urllib.request
import urllib.parse
import threading
import subprocess
import webbrowser
import ctypes
import winreg
from pathlib import Path
from datetime import datetime
from tkinter import filedialog, messagebox
import customtkinter as ctk
from PIL import Image

from core.settings import get_data_dir, load_settings, save_settings

def resource_path(rel):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)

try:
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("donrovigo.rdr2modstudio.suite.v140")
except Exception:
    pass

# Se foi aberto via link nxm:// do Nexus Mods, passa o link para a janela ja aberta se existir!
_ARG_NXM = next((a for a in sys.argv[1:] if a.lower().startswith("nxm://")), None)
_MUTEX_HANDLE = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\RDR2_Mod_Studio_SingleInstance_v140")
if ctypes.windll.kernel32.GetLastError() == 183:
    if _ARG_NXM:
        with open(get_data_dir() / "pending_nxm.txt", "a", encoding="utf-8") as _nf:
            _nf.write(_ARG_NXM + "\n")
    else:
        ctypes.windll.user32.MessageBoxW(0, "O RDR2 Mod Studio já está aberto!\nConfira a barra de tarefas ou a área perto do relógio.", "RDR2 Mod Studio", 0x40)
    sys.exit(0)

try:
    import pystray
    HAS_TRAY = True
except Exception:
    HAS_TRAY = False

from core.rules_db import APP_NAME, APP_VERSION, MOD_TIPS, GAMEPLAY_PRESETS, DONATE_CONFIG
from core.detector import find_game_dir, check_base_health, fix_modmanager_path, get_ram_info, read_system_xml_info, apply_vram_profile, read_longer_days, write_longer_days
from core.log_doctor import get_active_mods, analyze_system, quarantine_path, clean_shaders, list_quarantine_items, restore_quarantine_item
from core.installer import deduplicate_and_organize, smart_install_folder, install_single_archive, pre_scan_conflicts
from core.downloader import (GITHUB_TOOLS, CURATED_NEXUS_MODS, download_github_release_asset, parse_nxm_url, nexus_validate_key, nexus_download_file, nexus_mod_files_page, nexus_v3_trending, nexus_v3_changelogs, nexus_direct_download_main, NexusApiError)
from core.sanitizer import audit_and_sanitize, get_vault_dir
from core.affiliates import open_hardware_deal, AFFILIATE_LINKS
from core.updater import check_for_updates, download_update_asset, launch_update_installer, open_release_page, restore_rollback_build
from core.hardware import scan_full_hardware, benchmark_engine, format_pretty_report, generate_telemetry_png
from core.profiles import list_profiles, save_profile, apply_profile
from core.shield import is_admin, restart_as_admin, is_process_running, is_shield_active, get_shield_details, enable_shield, disable_shield, open_launcher_free, make_tray_icon

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

BG_ROOT, BG_SIDEBAR, BG_CARD, BG_ELEVATED = "#090D16", "#0E1420", "#131B2B", "#1B2538"
BORDER_SUBTLE, TEXT_PRIMARY, TEXT_MUTED = "#24324B", "#F1F5F9", "#94A3B8"
ACCENT_RED, ACCENT_BLUE, ACCENT_EMERALD, ACCENT_AMBER = "#E11D48", "#38BDF8", "#10B981", "#F59E0B"

class RDR2ModStudioApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.cfg = load_settings()
        self.title(f"{APP_NAME} {APP_VERSION} - Suíte Gamer")
        self.geometry("1060x680")
        self.minsize(920, 580)
        self.configure(fg_color=BG_ROOT)

        ico = resource_path(os.path.join("assets", "app_icon.ico"))
        if Path(ico).exists():
            try: self.iconbitmap(ico)
            except Exception: pass

        self.game_dir = self.cfg.get("game_dir") or find_game_dir() or ""
        self.mods_dir = self.cfg.get("mods_dir") or str(get_data_dir() / "downloads")
        self.quarantine_dir = self.cfg.get("quarantine_dir") or str(Path(self.mods_dir) / "_Quarentena")
        self.nexus_api_key = self.cfg.get("nexus_api_key", "")
        self.tray_icon = None
        self.was_rdr2_open = False
        self.rdr2_seen_at = 0.0
        self.map_detected_at = None
        self.auto_armed_this_run = False
        self.auto_arm_on_map = ctk.BooleanVar(value=bool(self.cfg.get("auto_arm_on_map", False)))
        self.auto_off_on_close = ctk.BooleanVar(value=bool(self.cfg.get("auto_off_on_close", True)))
        self.live_mode_var = ctk.BooleanVar(value=bool(self.cfg.get("live_mode", True)))
        self.last_diag_obj = None
        self.last_hw_obj = None
        self.latest_update_info = None
        self._restoring = False
        self._tray_notified = False

        self._build_layout()
        self.show_tab("downloads" if _ARG_NXM else "guia")
        self._setup_window_tray_behavior()
        self._start_monitor()
        prev_ver = self.cfg.get("last_seen_version", "")
        if prev_ver != APP_VERSION:
            self.cfg["last_seen_version"] = APP_VERSION
            save_settings(self.cfg)
            if prev_ver:
                self.after(1200, lambda pv=prev_ver: messagebox.showinfo(APP_NAME, f"🎉 Atualização concluída com sucesso!\n\nAgora você está usando a versão {APP_VERSION} (antes: {pv})."))
        self.after(1500, lambda: self._check_app_update(silent=True))

        if _ARG_NXM:
            self.after(800, lambda: self._handle_nxm(_ARG_NXM))

    def _persist_cfg(self):
        self.cfg.update({
            "game_dir": self.game_dir, "mods_dir": self.mods_dir,
            "quarantine_dir": self.quarantine_dir, "nexus_api_key": self.nexus_api_key,
            "auto_arm_on_map": self.auto_arm_on_map.get(),
            "auto_off_on_close": self.auto_off_on_close.get(),
            "live_mode": self.live_mode_var.get(),
        })
        save_settings(self.cfg)

    HELP_DOCS = {
        "guia": (
            "🧭  Primeiros Passos",
            "Este guia mostra a ordem exata para deixar o RDR2 Mod Studio pronto do zero — sem pular nenhuma etapa.",
            "Sempre que instalar o programa pela primeira vez ou trocar de computador.",
            "Os sinais verdes (✅) são atualizados automaticamente conforme você conclui cada etapa!"
        ),
        "painel": (
            "📦  Início & Jogo",
            "Mostra onde o seu Red Dead Redemption 2 esta instalado e confere se a base de mods (ScriptHook, LML e loader) esta saudavel.",
            "Logo no início ou quando você mover o jogo de disco/pasta.",
            "Use 'Auto-Detectar' primeiro; se não encontrar, clique em 'Procurar...' e selecione a pasta onde está o RDR2.exe."
        ),
        "blindagem": (
            "🛡️  Blindagem & Erro 17 (Opcional)",
            "Vem DESATIVADA por padrão — ative apenas se você realmente tiver o Erro 17. Ela cria regras temporárias no Firewall só para RDR2.exe, Launcher e Social Club (OBS, Discord e navegador continuam online).",
            "• Jogo original: lembre-se de que a Rockstar não permite/não recomenda mods (nunca entre no Red Dead Online com mods).\n• Conta / Launcher offline: tente primeiro deixar o Launcher em modo Offline.\n• Só se o Erro 17 persistir: ative esta trava (1. Abrir Jogo Livre > Modo História > 10s).",
            "Antes de jogar Online sem mods, desative a blindagem e remova os arquivos de mod da pasta do jogo."
        ),
        "downloads": (
            "📥  Nexus & GitHub",
            "Baixa ferramentas gratuitas direto do GitHub e integra com o Nexus Mods (API v3, Em Alta e links nxm://).",
            "Para instalar ScriptHook/LML ou baixar mods direto do Nexus sem precisar procurar pastas.",
            "Clique em 'Ativar nxm://' uma vez para que 'Mod Manager Download' no navegador abra direto aqui."
        ),
        "instalador": (
            "🛠️  Arquivo Local (.zip / .rar / .7z)",
            "Instala e organiza mods que você já baixou manualmente no PC, evitando pastas duplicadas ou arquivos soltos.",
            "Quando o autor do mod só libera o download manual ou você recebeu um pacote pronto.",
            "Mantenha o 'Modo Live Seguro' ligado se grava ou faz live para bloquear conteudo improprio automaticamente."
        ),
        "perfis": (
            "⚡  Perfis 1-Clique",
            "Salva e troca conjuntos inteiros de mods com um clique (ex.: um perfil estavel pra live e outro ultra grafico).",
            "Antes de testar mods novos ou alternar entre jogatinas diferentes.",
            "Salve sempre um perfil 'Base Estavel' antes de experimentar mods pesados!"
        ),
        "curadoria": (
            "🎨  Estilos de Gameplay",
            "Lista curada de combinacoes de mods pensadas por estilo (Realismo, Imersao, Ultra Grafico ou 60 FPS Estavel).",
            "Quando quiser ideias de mods que combinam bem sem quebrar a campanha.",
            "Para placas de 6 GB de VRAM, prefira o estilo 'Streamer & 60 FPS Estavel'."
        ),
        "doutor": (
            "🩺  Doutor de Erros & Quarentena",
            "Analisa conflitos, pasta 'stream' solta, cache de shaders e permite mover/restaurar mods suspeitos sem apagar nada.",
            "Sempre que o jogo fechar sozinho, travar na tela preta ou cair FPS depois de por um mod.",
            "Use a Quarentena antes de deletar: se não for o culpado, você restaura com 1 clique."
        ),
        "telemetria": (
            "📊  Hardware & Benchmark",
            "Identifica sua GPU, CPU, VRAM e RAM e grava um resumo da sessao para ajudar a achar gargalos.",
            "Antes e depois de instalar mods graficos pesados para comparar o impacto.",
            "O relatório ajuda muito quando você pede dicas de configuração na comunidade!"
        ),
        "memoria": (
            "🎮  VRAM & system.xml",
            "Ajusta o uso de memória e as configurações críticas do system.xml do RDR2 para evitar crashes e travamentos em tiroteios.",
            "Se você tem 6–8 GB de VRAM ou nota engasgos (stutter) com mods de textura.",
            "Aplique um preset de VRAM e teste no jogo; se quiser mudar, é só ajustar novamente."
        ),
        "dicas": (
            "⏱️  Dia/Noite & Teclas",
            "Ajusta a duracao do dia e da noite (para quem usa longer_days.asi) e lista as teclas de atalho dos seus mods ativos.",
            "Quando quiser deixar o dia mais longo ou lembrar a tecla de algum mod.",
            "Esqueceu a tecla da lanterna ou do Trainer? Ela aparece aqui automaticamente!"
        ),
        "step_uac": (
            "⚡  Por que liberar Firewall (UAC)?",
            "O Windows so permite criar e apagar regras de Firewall (Blindagem) quando o programa roda como Administrador.",
            "Sempre que for usar a aba Blindagem & Erro 17.",
            "Você não desliga o Firewall do Windows — apenas autoriza o app a gerenciar as 3 regras do RDR2."
        ),
        "step_base": (
            "🧰  O que sao Ferramentas Base?",
            "São os arquivos essenciais (dinput8.dll, ScriptHookRDR2.dll e a pasta lml) que permitem ao jogo carregar mods.",
            "Uma unica vez antes de instalar qualquer mod de campanha.",
            "Você pode baixar as ferramentas gratuitas diretamente na aba 'Mods & Downloads > Nexus & GitHub'."
        ),
        "step_nxm": (
            "🔗  Nexus API Key & nxm:// (Opcional)",
            "A integração com o Nexus é OPCIONAL: sem ela, você já baixa as ferramentas do GitHub e instala qualquer mod pela aba 'Arquivo Local'. Com a API Key + nxm://, o botão 'Mod Manager Download' no site abre direto no Studio.",
            "Onde pegar a chave: acesse nexusmods.com > clique na sua foto (topo direito) > 'Site Preferences' > aba 'API Keys' > role até o FINAL da página (abaixo da lista de apps parceiros) > seção 'Personal API Key' > clique em 'Request Api Key' e copie. Ou use o botao 'Pegar API Key' na aba Downloads.",
            "Sua chave fica salva apenas no seu PC (%LOCALAPPDATA%\\RDR2ModStudio\\settings.json). Conta Free ainda clica em 'Mod Manager Download' no site; download 100% sem navegador é só Premium."
        ),
        "step_shield": (
            "🛡️  Blindagem / Trava 10s (Só se der Erro 17)",
            "NÃO precisa habilitar de cara! O Studio só recomenda ligar a trava de Firewall caso o Erro 17 aconteça mesmo com o jogo configurado.",
            "• Jogo original: lembre-se de que a Rockstar não gosta de mods (use apenas offline no Modo História).\n• Versão alternativa / conta offline: deixe o Launcher em modo Offline primeiro.\n• Persistiu o Erro 17? Aí sim ative o Auto-Blindar (10s) na aba Blindagem.",
            "Quando ligada, ao fechar o RDR2.exe o app desativa a blindagem automaticamente."
        ),
    }

    SUBTAB_MAP = {
        "downloads":  ("mods", "Nexus & GitHub"),
        "instalador": ("mods", "Arquivo Local"),
        "perfis":     ("mods", "Perfis 1-Clique"),
        "curadoria":  ("mods", "Estilos"),
        "dicas":      ("mods", "Dia/Noite & Teclas"),
        "telemetria": ("pc",   "Hardware & Bench"),
        "memoria":    ("pc",   "VRAM & system.xml"),
    }

    def _help_btn(self, parent, help_key: str, size: int = 24):
        return ctk.CTkButton(
            parent, text="?", width=size, height=size, corner_radius=size // 2,
            fg_color="#1D2A42", hover_color="#2563EB",
            border_width=1, border_color="#2E4266",
            text_color="#CBD5E1", font=("Segoe UI", 12, "bold"),
            command=lambda k=help_key: self._open_help_modal(k),
        )

    def _open_help_modal(self, help_key: str):
        info = self.HELP_DOCS.get(help_key)
        if not info:
            return
        title, what, when, tip = info
        m = ctk.CTkToplevel(self)
        m.withdraw()
        m.title(f"Ajuda — {APP_NAME}")
        m.configure(fg_color="#0D1320")
        m.resizable(True, True)
        m.transient(self)
        m.bind("<Escape>", lambda e: m.destroy())

        ico = resource_path(os.path.join("assets", "app_icon.ico"))
        if Path(ico).exists():
            def _set_ico():
                try:
                    m.iconbitmap(ico)
                except Exception:
                    pass
            m.after(120, _set_ico)

        card = ctk.CTkFrame(m, fg_color="#131B2B", corner_radius=14, border_width=1, border_color="#2B3B59")
        card.pack(fill="both", expand=True, padx=18, pady=18)

        ctk.CTkLabel(
            card, text=title, font=("Segoe UI", 20, "bold"),
            text_color="#F8FAFC", anchor="w", justify="left"
        ).pack(fill="x", padx=24, pady=(20, 12))

        for label, body, col in [
            ("O que é:", what, "#38BDF8"),
            ("Quando usar:", when, "#10B981"),
            ("Dica rápida:", tip, "#F59E0B"),
        ]:
            row = ctk.CTkFrame(card, fg_color="#1B2538", corner_radius=10)
            row.pack(fill="x", padx=20, pady=6)
            ctk.CTkLabel(
                row, text=label, font=("Segoe UI", 14, "bold"),
                text_color=col, anchor="w"
            ).pack(fill="x", padx=16, pady=(10, 3))
            ctk.CTkLabel(
                row, text=body, font=("Segoe UI", 14),
                text_color="#E2E8F0", wraplength=500, justify="left", anchor="w"
            ).pack(fill="x", padx=16, pady=(0, 12))

        ctk.CTkButton(
            card, text="Entendi", height=40, width=140, corner_radius=9,
            fg_color="#2563EB", hover_color="#3B82F6",
            font=("Segoe UI", 13, "bold"), command=m.destroy
        ).pack(anchor="e", padx=20, pady=(14, 18))

        def _fit_and_center():
            try:
                m.update_idletasks()
                # Reseta qualquer tamanho travado para auto-size REAL no texto
                m.geometry("")
                m.update_idletasks()
                rw = max(560, m.winfo_reqwidth())
                rh = m.winfo_reqheight()
                self.update_idletasks()
                x = max(20, self.winfo_rootx() + (self.winfo_width() - rw) // 2)
                y = max(20, self.winfo_rooty() + (self.winfo_height() - rh) // 2)
                m.geometry(f"+{x}+{y}")
                m.deiconify()
                m.lift()
                m.grab_set()
                m.focus_force()
            except Exception:
                try:
                    m.deiconify()
                except Exception:
                    pass

        _fit_and_center()

    def _build_layout(self):
        self.grid_columnconfigure(2, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Sidebar estilo Fluent Dark
        self.sidebar = ctk.CTkFrame(self, width=250, fg_color=BG_SIDEBAR, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)
        self.sidebar.grid_rowconfigure(2, weight=1)
        self.sidebar.grid_columnconfigure(0, weight=1)

        # Divisoria vertical sutil (depth!)
        ctk.CTkFrame(self, width=1, fg_color="#1F2C44", corner_radius=0).grid(row=0, column=1, sticky="ns")

        # Cabecalho da marca
        brand = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand.grid(row=0, column=0, sticky="ew", padx=18, pady=(18, 12))
        btop = ctk.CTkFrame(brand, fg_color="transparent"); btop.pack(fill="x")
        pill = ctk.CTkFrame(btop, fg_color=ACCENT_RED, corner_radius=6)
        pill.pack(side="left", padx=(0, 8))
        ctk.CTkLabel(pill, text="RDR2", font=("Segoe UI", 12, "bold"), text_color="#FFFFFF").pack(padx=7, pady=2)
        ctk.CTkLabel(btop, text="Mod Studio", font=("Segoe UI", 17, "bold"), text_color="#F8FAFC").pack(side="left")
        ctk.CTkLabel(brand, text=f"Suíte Gamer  •  {APP_VERSION}", font=("Segoe UI", 11), text_color=TEXT_MUTED).pack(anchor="w", pady=(5, 0))

        # Divisoria horizontal sutil
        ctk.CTkFrame(self.sidebar, height=1, fg_color="#1E293B", corner_radius=0).grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 8))

        # Navegacao enxuta (6 abas!)
        nav = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        nav.grid(row=2, column=0, sticky="nsew", padx=10, pady=2)

        self.nav_buttons = {}
        tabs = [
            ("guia",      "  🧭   Primeiros Passos"),
            ("painel",    "  📦   Início & Jogo"),
            ("blindagem", "  🛡️   Blindagem (10s)"),
            ("mods",      "  📥   Mods & Downloads"),
            ("doutor",    "  🩺   Doutor & Erros"),
            ("pc",        "  📊   PC & VRAM"),
        ]
        for key, label in tabs:
            b = ctk.CTkButton(
                nav, text=label, anchor="w", height=40,
                fg_color="transparent", hover_color="#162033",
                border_width=0, border_color="#2E4266",
                text_color="#94A3B8",
                font=("Segoe UI", 13, "bold"), corner_radius=10,
                command=lambda k=key: self.show_tab(k)
            )
            b.pack(fill="x", padx=4, pady=3)
            self.nav_buttons[key] = b

        # Rodape refinado
        ctk.CTkFrame(self.sidebar, height=1, fg_color="#1E293B", corner_radius=0).grid(row=3, column=0, sticky="ew", padx=16, pady=(6, 0))
        footer = ctk.CTkFrame(self.sidebar, fg_color="#0A101B", corner_radius=0)
        footer.grid(row=4, column=0, sticky="ew")
        self.btn_upd_footer = ctk.CTkButton(footer, text="🔄  Verificar Atualizações", height=32, fg_color="#162033", hover_color="#22314D", border_width=1, border_color="#25344E", font=("Segoe UI", 11, "bold"), corner_radius=9, command=lambda: self._check_app_update(silent=False))
        self.btn_upd_footer.pack(fill="x", padx=14, pady=(10, 4))
        ctk.CTkButton(footer, text="⭐  Apoiar (LivePix)", height=32, fg_color="#4F46E5", hover_color="#6366F1", font=("Segoe UI", 11, "bold"), corner_radius=9, command=self._open_pix_modal).pack(fill="x", padx=14, pady=4)
        fw_txt = "🛡️  Firewall: Autorizado" if is_admin() else "⚡  Liberar Firewall (UAC)"
        ctk.CTkButton(footer, text=fw_txt, height=32, fg_color="#0F766E" if is_admin() else "#D97706", hover_color="#0D9488" if is_admin() else "#F59E0B", font=("Segoe UI", 11, "bold"), corner_radius=9, command=self._ask_admin).pack(fill="x", padx=14, pady=4)
        if HAS_TRAY:
            ctk.CTkButton(footer, text="🕒  Minimizar p/ Relógio", height=30, fg_color="transparent", hover_color="#162033", text_color=TEXT_MUTED, font=("Segoe UI", 11), corner_radius=9, command=self.minimize_to_tray).pack(fill="x", padx=14, pady=(2, 10))

        # Area principal
        self.content = ctk.CTkFrame(self, fg_color=BG_ROOT, corner_radius=0)
        self.content.grid(row=0, column=2, sticky="nsew", padx=22, pady=14)
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(2, weight=1)

        # Banner de atualizacao (row=0, invisivel ate sair versao nova no GitHub)
        self.update_banner = ctk.CTkFrame(self.content, fg_color="#102542", corner_radius=10, border_width=1, border_color="#2563EB")
        self.lbl_upd = ctk.CTkLabel(self.update_banner, text="", font=("Segoe UI", 12, "bold"), text_color="#93C5FD")
        self.lbl_upd.pack(side="left", padx=14, pady=8)
        ctk.CTkButton(self.update_banner, text="⏪ Rollback", height=28, width=90, fg_color="#475569", corner_radius=8, command=self._do_rollback).pack(side="right", padx=(4, 12), pady=8)
        self.btn_do_upd = ctk.CTkButton(self.update_banner, text="Instalar Atualização", height=28, fg_color=ACCENT_EMERALD, font=("Segoe UI", 11, "bold"), corner_radius=8, command=self._open_update_modal)
        self.btn_do_upd.pack(side="right", padx=4, pady=8)

        # Topbar contextual (row=1) — mostra tela atual + botao (?) de ajuda
        self.topbar = ctk.CTkFrame(self.content, fg_color="#0E1523", corner_radius=10, border_width=1, border_color="#1F2C44", height=40)
        self.topbar.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        self.topbar.grid_propagate(False)
        self.lbl_topbar_title = ctk.CTkLabel(self.topbar, text="●  Primeiros Passos", font=("Segoe UI", 12, "bold"), text_color="#E2E8F0")
        self.lbl_topbar_title.pack(side="left", padx=14)
        self._active_help_key = "guia"
        self.btn_topbar_help = ctk.CTkButton(
            self.topbar, text="?  Ajuda desta tela", height=26, width=136, corner_radius=13,
            fg_color="#1B2840", hover_color="#2563EB",
            border_width=1, border_color="#2E4266",
            font=("Segoe UI", 11, "bold"), text_color="#E2E8F0",
            command=lambda: self._open_help_modal(self._active_help_key),
        )
        self.btn_topbar_help.pack(side="right", padx=(4, 10))
        ctk.CTkButton(
            self.topbar, text="🧭 Guia", height=26, width=76, corner_radius=13,
            fg_color="transparent", hover_color="#1B2840",
            font=("Segoe UI", 11, "bold"), text_color="#94A3B8",
            command=lambda: self.show_tab("guia"),
        ).pack(side="right", padx=2)

        # Containers principais + Hubs com CTkSegmentedButton
        self.frames = {}
        self.top_frames = {}
        self._hub_seg = {}
        self._hub_body = {}
        self._hub_submap = {}
        self._hub_active = {}

        # Abas simples diretas
        self._build_guia(); self.top_frames["guia"] = self.frames["guia"]
        self._build_painel(); self.top_frames["painel"] = self.frames["painel"]
        self._build_blindagem(); self.top_frames["blindagem"] = self.frames["blindagem"]
        self._build_doutor(); self.top_frames["doutor"] = self.frames["doutor"]

        # Hub 1: Mods & Downloads
        self._build_hub(
            "mods",
            [
                ("Nexus & GitHub", "downloads", self._build_downloads),
                ("Arquivo Local", "instalador", self._build_instalador),
                ("Perfis 1-Clique", "perfis", self._build_perfis),
                ("Estilos", "curadoria", self._build_curadoria),
                ("Dia/Noite & Teclas", "dicas", self._build_dicas),
            ],
        )

        # Hub 2: PC, VRAM & Tempo
        self._build_hub(
            "pc",
            [
                ("Hardware & Bench", "telemetria", self._build_telemetria),
                ("VRAM & system.xml", "memoria", self._build_memoria),
            ],
        )

    def _build_hub(self, hub_key: str, items: list):
        hub = ctk.CTkFrame(self.content, fg_color="transparent")
        hub.grid_columnconfigure(0, weight=1)
        hub.grid_rowconfigure(1, weight=1)

        labels = [it[0] for it in items]
        seg_wrap = ctk.CTkFrame(hub, fg_color="transparent")
        seg_wrap.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        seg = ctk.CTkSegmentedButton(
            seg_wrap, values=labels, height=34, corner_radius=10,
            fg_color="#0F172A",
            selected_color="#2563EB", selected_hover_color="#3B82F6",
            unselected_color="#141E30", unselected_hover_color="#1E2C45",
            text_color="#F8FAFC", font=("Segoe UI", 12, "bold"),
            command=lambda val, hk=hub_key: self._switch_hub(hk, val),
        )
        seg.pack(side="left")

        body = ctk.CTkFrame(hub, fg_color="transparent")
        body.grid(row=1, column=0, sticky="nsew")
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(0, weight=1)

        submap = {}
        old_content = self.content
        self.content = body
        try:
            for lbl, subkey, builder in items:
                builder()
                submap[lbl] = subkey
        finally:
            self.content = old_content

        self.top_frames[hub_key] = hub
        self._hub_seg[hub_key] = seg
        self._hub_body[hub_key] = body
        self._hub_submap[hub_key] = submap
        self._hub_active[hub_key] = labels[0]
        seg.set(labels[0])

    def _switch_hub(self, hub_key: str, label: str):
        submap = self._hub_submap[hub_key]
        target = submap.get(label)
        if not target:
            return
        for lbl, sk in submap.items():
            self.frames[sk].grid_forget()
        self.frames[target].grid(row=0, column=0, sticky="nsew")
        self._hub_active[hub_key] = label
        self._hub_seg[hub_key].set(label)
        self._active_help_key = target
        titles = {
            "downloads": "Mods & Downloads  ›  Nexus & GitHub",
            "instalador": "Mods & Downloads  ›  Arquivo Local",
            "perfis": "Mods & Downloads  ›  Perfis 1-Clique",
            "curadoria": "Mods & Downloads  ›  Estilos de Gameplay",
            "dicas": "Mods & Downloads  ›  Dia/Noite & Teclas",
            "telemetria": "PC & VRAM  ›  Hardware & Benchmark",
            "memoria": "PC & VRAM  ›  VRAM & system.xml",
        }
        self.lbl_topbar_title.configure(text=f"●  {titles.get(target, target)}")
        fn = getattr(self, f"refresh_{target}", None)
        if fn:
            fn()

    def _build_guia(self):
        f = ctk.CTkScrollableFrame(self.content, fg_color="transparent")
        self.frames["guia"] = f

        # Hero Card
        hero = ctk.CTkFrame(f, fg_color="#111C2F", corner_radius=14, border_width=1, border_color="#283C5E")
        hero.pack(fill="x", pady=(0, 10))
        hrow = ctk.CTkFrame(hero, fg_color="transparent"); hrow.pack(fill="x", padx=20, pady=(16, 4))
        ctk.CTkLabel(hrow, text="Bem-vindo ao RDR2 Mod Studio", font=("Segoe UI", 22, "bold"), text_color="#F8FAFC").pack(side="left")
        self._help_btn(hrow, "guia").pack(side="right")
        ctk.CTkLabel(hero, text="Siga os 5 passos na ordem abaixo para instalar mods e ativar a Blindagem de 10 segundos sem Erro 17.", font=("Segoe UI", 12), text_color="#CBD5E1").pack(anchor="w", padx=20, pady=(0, 10))
        prow = ctk.CTkFrame(hero, fg_color="transparent"); prow.pack(fill="x", padx=20, pady=(0, 16))
        self._guia_prog = ctk.CTkProgressBar(prow, height=10, corner_radius=5, progress_color=ACCENT_EMERALD, fg_color="#1E293B")
        self._guia_prog.set(0); self._guia_prog.pack(side="left", fill="x", expand=True, padx=(0, 14))
        self._guia_prog_lbl = ctk.CTkLabel(prow, text="0/5 prontos", font=("Segoe UI", 12, "bold"), text_color=ACCENT_EMERALD)
        self._guia_prog_lbl.pack(side="left", padx=(0, 10))
        ctk.CTkButton(prow, text="↻ Checar", width=80, height=28, corner_radius=8, fg_color="#1D2A42", hover_color="#2B3E60", font=("Segoe UI", 11, "bold"), command=self.refresh_guia).pack(side="left")

        # 5 passos sequenciais
        specs = [
            ("1", "Apontar a pasta do RDR2", "Necessário para instalar mods e localizar o RDR2.exe na Blindagem.", "painel", "Abrir Painel", lambda: self.show_tab("painel")),
            ("2", "Liberar Firewall (Admin / UAC)", "Permite gerenciar as 3 regras de blindagem do jogo no Firewall do Windows.", "step_uac", "Liberar Agora", self._ask_admin),
            ("3", "Instalar Ferramentas Base", "Instala dinput8.dll, ScriptHookRDR2.dll e pasta lml (grátis pelo GitHub).", "step_base", "Ir p/ Downloads", lambda: self.show_tab("downloads")),
            ("4", "Conectar Nexus Mods (Opcional — API Key + nxm://)", "Onde pegar: clique em 'Pegar API Key' e role até o FINAL da página (seção 'Personal API Key'). Sem ela, use 'Arquivo Local'.", "step_nxm", "Ativar nxm://", lambda: [self._register_nxm_click(), self.refresh_guia()]),
            ("5", "Ligar Auto-Blindar (10s)", "Ao entrar no Modo História, o Studio aguarda 10s e blinda automaticamente.", "step_shield", "Abrir Blindagem", lambda: self.show_tab("blindagem")),
        ]
        self._guia_cards = {}
        for num, title, desc, hkey, btn_txt, btn_cmd in specs:
            c = ctk.CTkFrame(f, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER_SUBTLE)
            c.pack(fill="x", pady=5)
            row = ctk.CTkFrame(c, fg_color="transparent"); row.pack(fill="x", padx=16, pady=12)

            badge = ctk.CTkLabel(row, text=num, width=32, height=32, corner_radius=16, fg_color="#1D2A42", text_color="#38BDF8", font=("Segoe UI", 13, "bold"))
            badge.pack(side="left", padx=(0, 12))

            mid = ctk.CTkFrame(row, fg_color="transparent"); mid.pack(side="left", fill="x", expand=True)
            trow = ctk.CTkFrame(mid, fg_color="transparent"); trow.pack(fill="x")
            ctk.CTkLabel(trow, text=title, font=("Segoe UI", 14, "bold"), text_color="#F8FAFC").pack(side="left")
            st = ctk.CTkLabel(trow, text="⏳ Pendente", font=("Segoe UI", 11, "bold"), text_color=ACCENT_AMBER)
            st.pack(side="left", padx=(10, 0))
            ctk.CTkLabel(mid, text=desc, font=("Segoe UI", 11), text_color=TEXT_MUTED).pack(anchor="w", pady=(2, 0))

            self._help_btn(row, hkey, size=24).pack(side="right", padx=(6, 0))
            btn = ctk.CTkButton(row, text=btn_txt, height=32, width=124, corner_radius=8, fg_color="#2563EB", hover_color="#3B82F6", font=("Segoe UI", 11, "bold"), command=btn_cmd)
            btn.pack(side="right", padx=6)
            self._guia_cards[num] = (c, badge, st, btn)

        # Card final: fluxo rapido de jogo
        play = ctk.CTkFrame(f, fg_color="#0F221B", corner_radius=12, border_width=1, border_color="#10B981")
        play.pack(fill="x", pady=(10, 4))
        prow2 = ctk.CTkFrame(play, fg_color="transparent"); prow2.pack(fill="x", padx=18, pady=14)
        pinfo = ctk.CTkFrame(prow2, fg_color="transparent"); pinfo.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(pinfo, text="Pronto para jogar sem Erro 17?", font=("Segoe UI", 15, "bold"), text_color="#ECFDF5").pack(anchor="w")
        ctk.CTkLabel(pinfo, text="1) Clique em '1. Abrir Jogo Livre'   →   2) Entre no Modo História   →   3) Aguarde 10s = Blindado automaticamente!", font=("Segoe UI", 12), text_color="#A7F3D0").pack(anchor="w", pady=(3, 0))
        ctk.CTkButton(prow2, text="🛡️  Ir p/ Blindagem", height=36, corner_radius=9, fg_color=ACCENT_EMERALD, hover_color="#059669", font=("Segoe UI", 12, "bold"), command=lambda: self.show_tab("blindagem")).pack(side="right", padx=(10, 0))

    def _is_nxm_registered(self) -> bool:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\nxm\shell\open\command") as k:
                val, _ = winreg.QueryValueEx(k, "")
                return bool(val and "rdr2" in val.lower())
        except OSError:
            return False

    def refresh_guia(self):
        gd = Path(self.game_dir) if self.game_dir else None
        ok_game = bool(gd and (gd / "RDR2.exe").exists())
        ok_uac = is_admin()
        ok_base = bool(ok_game and ((gd / "dinput8.dll").exists() or (gd / "version.dll").exists()) and (gd / "ScriptHookRDR2.dll").exists())
        ok_nxm = self._is_nxm_registered()
        ok_auto = bool(self.auto_arm_on_map.get())
        states = {"1": ok_game, "2": ok_uac, "3": ok_base, "4": ok_nxm, "5": ok_auto}
        ess_done = sum(1 for k in ("1", "2", "3", "4") if states[k])
        self._guia_prog.set(ess_done / 4.0)
        self._guia_prog_lbl.configure(text=f"{ess_done}/4 prontos" + ("  🎉" if ess_done == 4 else ""))
        for num, ok in states.items():
            c, badge, st, btn = self._guia_cards[num]
            if ok:
                c.configure(border_color="#14532D")
                badge.configure(fg_color="#064E3B", text_color="#34D399", text="✓")
                st.configure(text="● Concluído", text_color=ACCENT_EMERALD)
                btn.configure(fg_color="#1B2538", hover_color="#25344E")
            elif num == "5":
                c.configure(border_color="#1E3A5F")
                badge.configure(fg_color="#172554", text_color="#60A5FA", text=num)
                st.configure(text="○ Opcional (só Erro 17)", text_color="#38BDF8")
                btn.configure(fg_color="#1D2A42", hover_color="#2563EB")
            else:
                c.configure(border_color=BORDER_SUBTLE)
                badge.configure(fg_color="#1D2A42", text_color="#38BDF8", text=num)
                st.configure(text="○ Pendente", text_color=ACCENT_AMBER)
                btn.configure(fg_color="#2563EB", hover_color="#3B82F6")

    def show_tab(self, key):
        if key in self.SUBTAB_MAP:
            hub_key, seg_label = self.SUBTAB_MAP[key]
            key = hub_key
            self._hub_active[hub_key] = seg_label
        for k, f in self.top_frames.items():
            f.grid_forget()
            self.nav_buttons[k].configure(fg_color="transparent", text_color="#94A3B8", border_width=0)
        self.top_frames[key].grid(row=2, column=0, sticky="nsew")
        self.nav_buttons[key].configure(fg_color="#1D2A42", text_color="#F8FAFC", border_width=1, border_color="#2E4266")

        if key in self._hub_seg:
            self._switch_hub(key, self._hub_active[key])
            return
        self._active_help_key = key
        top_titles = {
            "guia": "Primeiros Passos",
            "painel": "Início & Jogo",
            "blindagem": "Blindagem & Erro 17 (10s)",
            "doutor": "Doutor de Erros & Quarentena",
        }
        self.lbl_topbar_title.configure(text=f"●  {top_titles.get(key, key)}")
        fn = getattr(self, f"refresh_{key}", None)
        if fn:
            fn()

    # ---------- DOWNLOADS DIRETOS (GitHub + Nexus API v3/v1 + nxm://) ----------
    def _build_downloads(self):
        f = ctk.CTkScrollableFrame(self.content, fg_color="transparent"); self.frames["downloads"] = f
        ctk.CTkLabel(f, text="Central de Downloads Diretos (Nexus API v3 + GitHub)", font=("Segoe UI", 22, "bold")).pack(anchor="w", pady=(0, 2))
        ctk.CTkLabel(f, text="Ferramentas GitHub e Mods em Alta carregam sem login. Downloads diretos funcionam para Premium, arquivos com direct-download liberado ou cliques 'Mod Manager Download' (nxm://).", font=("Segoe UI", 12), text_color=TEXT_MUTED, wraplength=740, justify="left").pack(anchor="w", pady=(0, 8))

        self.dl_progress = ctk.CTkProgressBar(f, height=10); self.dl_progress.set(0); self.dl_progress.pack(fill="x", pady=(0, 4))
        self.lbl_dl_status = ctk.CTkLabel(f, text="Pronto para baixar.", font=("Segoe UI", 12), text_color="#38BDF8"); self.lbl_dl_status.pack(anchor="w", pady=(0, 8))

        # Ferramentas GitHub Diretas
        cg = ctk.CTkFrame(f, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER_SUBTLE); cg.pack(fill="x", pady=6)
        ctk.CTkLabel(cg, text="Ferramentas Base (Download Direto do GitHub — Grátis, sem navegador):", font=("Segoe UI", 14, "bold"), text_color=ACCENT_EMERALD).pack(anchor="w", padx=16, pady=(12, 6))
        for tool in GITHUB_TOOLS:
            r = ctk.CTkFrame(cg, fg_color=BG_ELEVATED, corner_radius=8); r.pack(fill="x", padx=16, pady=4)
            info = ctk.CTkFrame(r, fg_color="transparent"); info.pack(side="left", padx=12, pady=8)
            ctk.CTkLabel(info, text=tool["name"], font=("Segoe UI", 13, "bold")).pack(anchor="w")
            ctk.CTkLabel(info, text=tool["desc"], font=("Segoe UI", 11), text_color=TEXT_MUTED).pack(anchor="w")
            ctk.CTkButton(r, text="⬇ Baixar e Instalar", height=32, fg_color=ACCENT_EMERALD, font=("Segoe UI", 11, "bold"), command=lambda t=tool: self._dl_github_tool(t)).pack(side="right", padx=12)
        ctk.CTkLabel(cg, text="", height=6).pack()

        # Nexus API Key
        cn = ctk.CTkFrame(f, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER_SUBTLE); cn.pack(fill="x", pady=6)
        nhdr = ctk.CTkFrame(cn, fg_color="transparent"); nhdr.pack(fill="x", padx=16, pady=(12, 4))
        ctk.CTkLabel(nhdr, text="Integração Nexus Mods (Opcional — API v3 / nxm://):", font=("Segoe UI", 14, "bold"), text_color=ACCENT_AMBER).pack(side="left")
        self._help_btn(nhdr, "step_nxm", size=24).pack(side="right", padx=(6, 0))
        ctk.CTkButton(nhdr, text="🌐 Pegar API Key", width=122, height=26, corner_radius=8, fg_color="#1D2A42", hover_color="#2563EB", font=("Segoe UI", 11, "bold"), command=lambda: webbrowser.open("https://www.nexusmods.com/settings/api-keys")).pack(side="right")
        rn = ctk.CTkFrame(cn, fg_color="transparent"); rn.pack(fill="x", padx=16, pady=(0, 8))
        self.entry_nexus_key = ctk.CTkEntry(rn, height=34, show="*", placeholder_text="Cole sua Personal API Key do Nexus Mods (Perfil > API Keys)")
        self.entry_nexus_key.insert(0, self.nexus_api_key); self.entry_nexus_key.pack(side="left", fill="x", expand=True, padx=(0, 12))
        ctk.CTkButton(rn, text="Salvar & Validar", width=130, height=34, fg_color="#2563EB", command=self._save_validate_nexus).pack(side="left")
        ctk.CTkButton(rn, text="🔗 Ativar nxm://", width=124, height=34, fg_color="#334155", hover_color="#475569", command=self._register_nxm_click).pack(side="left", padx=(8, 0))
        self.lbl_nexus_acc = ctk.CTkLabel(cn, text="Opcional: sem chave, você já baixa do GitHub e instala pela aba 'Arquivo Local'. Para ativar nxm://, clique em 'Pegar API Key' (role até o FINAL da página, abaixo dos apps parceiros, em 'Personal API Key' > 'Request Api Key') e cole acima. A chave fica salva apenas no seu PC.", font=("Segoe UI", 11), text_color=TEXT_MUTED, wraplength=700, justify="left")
        self.lbl_nexus_acc.pack(anchor="w", padx=16, pady=(0, 10))

        # Mods em Alta (API v3 publica sem login!)
        ct = ctk.CTkFrame(f, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER_SUBTLE); ct.pack(fill="x", pady=6)
        th = ctk.CTkFrame(ct, fg_color="transparent"); th.pack(fill="x", padx=16, pady=(12, 4))
        ctk.CTkLabel(th, text="🔥 Em Alta no RDR2 (Nexus API v3 - sem login):", font=("Segoe UI", 14, "bold"), text_color="#F472B6").pack(side="left")
        ctk.CTkButton(th, text="🔄 Atualizar", width=95, height=26, fg_color=BG_ELEVATED, font=("Segoe UI", 11), command=self._load_trending_async).pack(side="right")
        self.trending_box = ctk.CTkFrame(ct, fg_color="transparent"); self.trending_box.pack(fill="x", padx=16, pady=(2, 10))
        ctk.CTkLabel(self.trending_box, text="Abrindo lista em alta...", font=("Segoe UI", 11), text_color=TEXT_MUTED).pack(anchor="w", pady=4)
        self._trending_loaded = False

        # Lista de Mods Curados do Nexus
        cm = ctk.CTkFrame(f, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER_SUBTLE); cm.pack(fill="x", pady=6)
        ctk.CTkLabel(cm, text="Catálogo Verificado RDR2 (Download Direto / Changelog / nxm://):", font=("Segoe UI", 14, "bold"), text_color="#38BDF8").pack(anchor="w", padx=16, pady=(12, 6))
        for mname, mid, mdesc in CURATED_NEXUS_MODS:
            r = ctk.CTkFrame(cm, fg_color=BG_ELEVATED, corner_radius=8); r.pack(fill="x", padx=16, pady=3)
            ctk.CTkLabel(r, text=f"{mname}  —  {mdesc}", font=("Segoe UI", 12, "bold")).pack(side="left", padx=12, pady=7)
            ctk.CTkButton(r, text="Files (nxm://)", width=102, height=28, fg_color="#334155", font=("Segoe UI", 11), command=lambda i=mid: webbrowser.open(nexus_mod_files_page(i))).pack(side="right", padx=(3, 8), pady=5)
            ctk.CTkButton(r, text="📋 Ver", width=62, height=28, fg_color="#475569", font=("Segoe UI", 11), command=lambda i=mid, n=mname: self._show_mod_changelog(i, n)).pack(side="right", padx=3, pady=5)
            ctk.CTkButton(r, text="⬇ Baixar", width=84, height=28, fg_color=ACCENT_EMERALD, font=("Segoe UI", 11, "bold"), command=lambda i=mid, n=mname: self._dl_nexus_direct(i, n)).pack(side="right", padx=3, pady=5)
        ctk.CTkLabel(cm, text="", height=6).pack()

    def refresh_downloads(self):
        if not getattr(self, "_trending_loaded", False):
            self._load_trending_async()

    def _load_trending_async(self):
        self._trending_loaded = True
        def worker():
            try:
                items = nexus_v3_trending(api_key=self.nexus_api_key)
                self.after(0, lambda: self._render_trending(items, ""))
            except Exception as e:
                self.after(0, lambda: self._render_trending([], str(e)))
        threading.Thread(target=worker, daemon=True).start()

    def _render_trending(self, items, err: str):
        for w in self.trending_box.winfo_children(): w.destroy()
        if err or not items:
            ctk.CTkLabel(self.trending_box, text=f"Não foi possível carregar 'Em Alta' agora ({err or 'lista vazia'}).", font=("Segoe UI", 11), text_color=TEXT_MUTED).pack(anchor="w", pady=4)
            return
        for m in items[:5]:
            mid = m["game_scoped_id"]
            r = ctk.CTkFrame(self.trending_box, fg_color=BG_ELEVATED, corner_radius=8); r.pack(fill="x", pady=3)
            ver_txt = f"  •  v{m['version']}" if m.get("version") and str(m.get("version")) not in ("?", "None", "") else ""
            meta = f"{m['name']}{ver_txt}  •  {m['author']}"
            ctk.CTkLabel(r, text=meta, font=("Segoe UI", 12, "bold")).pack(side="left", padx=12, pady=6)
            if mid:
                ctk.CTkButton(r, text="Files", width=56, height=26, fg_color="#334155", font=("Segoe UI", 11), command=lambda i=mid: webbrowser.open(nexus_mod_files_page(i))).pack(side="right", padx=(3, 8), pady=4)
                ctk.CTkButton(r, text="📋", width=36, height=26, fg_color="#475569", font=("Segoe UI", 11), command=lambda i=mid, n=m["name"]: self._show_mod_changelog(i, n)).pack(side="right", padx=3, pady=4)
                ctk.CTkButton(r, text="⬇ Baixar", width=78, height=26, fg_color=ACCENT_EMERALD, font=("Segoe UI", 11, "bold"), command=lambda i=mid, n=m["name"]: self._dl_nexus_direct(i, n)).pack(side="right", padx=3, pady=4)

    def _show_mod_changelog(self, mod_id: int, mod_name: str):
        self._set_dl_ui(f"Consultando detalhes e changelog de {mod_name} (API v3)...")
        def worker():
            try:
                info, logs = nexus_v3_changelogs(mod_id, api_key=self.nexus_api_key)
                self.after(0, lambda: self._open_changelog_modal(info, logs, mod_id, mod_name))
                self.after(0, self._set_dl_ui, f"Pronto ({mod_name} v{info.get('version', '?')}).")
            except Exception as e:
                self.after(0, self._set_dl_ui, f"[ERRO] {e}")
                self.after(0, lambda: messagebox.showwarning(APP_NAME, str(e)))
        threading.Thread(target=worker, daemon=True).start()

    def _open_changelog_modal(self, info: dict, logs: list, mod_id: int, mod_name: str):
        m = ctk.CTkToplevel(self); m.title(f"{mod_name} — Detalhes API v3"); m.geometry("540x420"); m.configure(fg_color="#0D1117"); m.grab_set()
        scan = info.get("scan_status") or "não informado"
        ctk.CTkLabel(m, text=info.get("name") or mod_name, font=("Segoe UI", 17, "bold"), text_color="#38BDF8").pack(anchor="w", padx=18, pady=(16, 2))
        ctk.CTkLabel(m, text=f"Versão: {info.get('version', '?')}  •  Autor: {info.get('author', '?')}  •  Antivírus: {scan}", font=("Segoe UI", 12), text_color=ACCENT_EMERALD if scan == "cleared" else TEXT_MUTED).pack(anchor="w", padx=18, pady=(0, 8))
        tb = ctk.CTkTextbox(m, height=240, font=("Segoe UI", 12), fg_color="#161B22"); tb.pack(fill="both", expand=True, padx=18, pady=6)
        if logs:
            lines = []
            for entry in logs[:12]:
                if isinstance(entry, dict):
                    ver = entry.get("version") or entry.get("mod_version") or ""
                    body = entry.get("changelog") or entry.get("description") or entry.get("text") or str(entry)
                    lines.append(f"• v{ver}: {body}")
                else:
                    lines.append(f"• {entry}")
            tb.insert("1.0", "\n\n".join(lines))
        else:
            tb.insert("1.0", info.get("summary") or "Sem changelog publico retornado.")
        tb.configure(state="disabled")
        rb = ctk.CTkFrame(m, fg_color="transparent"); rb.pack(fill="x", padx=18, pady=(6, 14))
        ctk.CTkButton(rb, text="⬇ Baixar Direto", height=34, fg_color=ACCENT_EMERALD, font=("Segoe UI", 12, "bold"), command=lambda: [m.destroy(), self._dl_nexus_direct(mod_id, mod_name)]).pack(side="left", padx=(0, 12))
        ctk.CTkButton(rb, text="Abrir Files (nxm://)", height=34, fg_color="#2563EB", command=lambda: webbrowser.open(nexus_mod_files_page(mod_id))).pack(side="left")

    def _dl_nexus_direct(self, mod_id: int, mod_name: str):
        if not self.game_dir or not Path(self.game_dir).exists():
            messagebox.showwarning(APP_NAME, "Defina a pasta do RDR2 em 'Início & Jogo' primeiro."); return
        if not self.nexus_api_key:
            if messagebox.askyesno(APP_NAME, f"Para tentar download direto de '{mod_name}' dentro do app, cole sua Personal API Key acima.\n\nDeseja abrir a página Files no navegador para baixar agora?"):
                webbrowser.open(nexus_mod_files_page(mod_id))
            return
        live_mode = self.live_mode_var.get()
        def worker():
            try:
                self.after(0, self._set_dl_ui, f"Consultando API v3 para {mod_name}...", 0.05)
                dest, ver, scan = nexus_direct_download_main(
                    mod_id, self.nexus_api_key, Path(self.mods_dir),
                    progress_cb=lambda d, t, p: self.after(0, self._set_dl_ui, f"Baixando {mod_name}... {p:.0f}%", p / 100.0)
                )
                self.after(0, self._set_dl_ui, f"Instalando {dest.name} (scan: {scan})...", 0.96)
                res = install_single_archive(dest, self.game_dir, live_mode=live_mode)
                self.after(0, self._set_dl_ui, f"[OK] {mod_name} v{ver} instalado ({len(res)} item(s))!", 1.0)
                self.after(0, lambda: messagebox.showinfo(APP_NAME, f"{mod_name} v{ver} baixado e instalado!\n\nArquivos:\n" + "\n".join(res[:10])))
            except NexusApiError as e:
                self.after(0, self._set_dl_ui, f"[AVISO] {e}", 0.0)
                if e.status == 403:
                    self.after(0, lambda: messagebox.askyesno(APP_NAME, f"{e}\n\nDeseja abrir a aba Files do mod para clicar em 'Mod Manager Download' (nxm://)?") and webbrowser.open(nexus_mod_files_page(mod_id)))
                else:
                    self.after(0, lambda: messagebox.showwarning(APP_NAME, str(e)))
            except Exception as e:
                self.after(0, self._set_dl_ui, f"[ERRO] {e}", 0.0)
        threading.Thread(target=worker, daemon=True).start()

    def _set_dl_ui(self, msg, pct=None):
        self.lbl_dl_status.configure(text=msg)
        if pct is not None: self.dl_progress.set(max(0.0, min(1.0, pct)))

    def _dl_github_tool(self, tool):
        if not self.game_dir or not Path(self.game_dir).exists():
            messagebox.showwarning(APP_NAME, "Defina a pasta do RDR2 em 'Início & Jogo' primeiro."); return
        def worker():
            try:
                self.after(0, self._set_dl_ui, f"Baixando {tool['name']} do GitHub...", 0.05)
                dest, tag = download_github_release_asset(
                    tool["repo"], tool["match"], get_data_dir() / "downloads",
                    progress_cb=lambda d, t, p: self.after(0, self._set_dl_ui, f"Baixando {tool['name']}... {p:.0f}%", p / 100.0)
                )
                import zipfile
                with zipfile.ZipFile(dest, "r") as z:
                    if tool["target"] == "root_dinput8":
                        for n in z.namelist():
                            if n.lower().endswith("dinput8.dll"):
                                (Path(self.game_dir) / "dinput8.dll").write_bytes(z.read(n))
                    else:
                        z.extractall(Path(self.game_dir))
                self.after(0, self._set_dl_ui, f"[OK] {tool['name']} ({tag}) instalado em {self.game_dir}!", 1.0)
                self.after(0, lambda: messagebox.showinfo(APP_NAME, f"{tool['name']} ({tag}) baixado e instalado direto no jogo!"))
            except Exception as e:
                self.after(0, self._set_dl_ui, f"[ERRO] {e}", 0.0)
        threading.Thread(target=worker, daemon=True).start()

    def _register_nxm_click(self):
        try:
            if getattr(sys, "frozen", False):
                exe = str(Path(sys.executable).resolve())
                cmd = f'"{exe}" "%1"'
                ico = f'"{exe}",0'
            else:
                pyw = Path(sys.executable).with_name("pythonw.exe")
                py = str(pyw if pyw.exists() else Path(sys.executable))
                script = str(Path(__file__).resolve())
                cmd = f'"{py}" "{script}" "%1"'
                ico = f'"{py}",0'
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\nxm") as k:
                winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "URL:Nexus Mod Protocol")
                winreg.SetValueEx(k, "URL Protocol", 0, winreg.REG_SZ, "")
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\nxm\DefaultIcon") as k:
                winreg.SetValueEx(k, "", 0, winreg.REG_SZ, ico)
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\nxm\shell\open\command") as k:
                winreg.SetValueEx(k, "", 0, winreg.REG_SZ, cmd)
            messagebox.showinfo(APP_NAME, f"Links nxm:// ativados com sucesso!\n\nAgora os cliques em 'Mod Manager Download' no Nexus serão abertos diretamente neste app.\n\nComando:\n{cmd}")
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Não foi possível registrar nxm://:\n{e}")

    def _save_validate_nexus(self):
        key = self.entry_nexus_key.get().strip()
        self.nexus_api_key = key; self._persist_cfg()
        if not key:
            self.lbl_nexus_acc.configure(text="API Key removida.", text_color=TEXT_MUTED)
            return
        self.lbl_nexus_acc.configure(text="Validando API Key no Nexus...", text_color=ACCENT_AMBER)
        def worker():
            try:
                ok, is_prem, name = nexus_validate_key(key)
                if ok:
                    tipo = "PREMIUM (download direto liberado!)" if is_prem else "FREE (download direto so se o autor liberar; senao use nxm://)"
                    self.after(0, lambda: self.lbl_nexus_acc.configure(text=f"Conectado como {name} — Conta {tipo}", text_color=ACCENT_EMERALD))
                else:
                    self.after(0, lambda: self.lbl_nexus_acc.configure(text="API Key inválida ou removida.", text_color=ACCENT_RED))
            except Exception as e:
                self.after(0, lambda err=e: self.lbl_nexus_acc.configure(text=f"Erro ao validar API Key: {err}", text_color=ACCENT_RED))
        threading.Thread(target=worker, daemon=True).start()

    def _handle_nxm(self, nxm_url: str):
        parsed = parse_nxm_url(nxm_url)
        if not parsed: return
        if not self.game_dir or not Path(self.game_dir).exists():
            self.restore_from_tray(); self.show_tab("painel")
            messagebox.showwarning(APP_NAME, "Defina a pasta do RDR2 em 'Início & Jogo' antes de instalar links nxm://!")
            return
        if not self.nexus_api_key:
            self.restore_from_tray(); self.show_tab("downloads")
            messagebox.showwarning(APP_NAME, "Cole sua Personal API Key do Nexus em 'Mods & Downloads > Nexus & GitHub' para baixar links nxm:// automaticamente!")
            return
        self.show_tab("downloads")
        live_mode = self.live_mode_var.get()
        def worker():
            try:
                self.after(0, self._set_dl_ui, f"Baixando mod #{parsed['mod_id']} via nxm:// (API v3)...", 0.05)
                dest = nexus_download_file(
                    parsed["mod_id"], parsed["file_id"], self.nexus_api_key, Path(self.mods_dir),
                    nxm_key=parsed["key"], nxm_expires=parsed["expires"], game=parsed["game"],
                    progress_cb=lambda d, t, p: self.after(0, self._set_dl_ui, f"Baixando mod #{parsed['mod_id']}... {p:.0f}%", p / 100.0)
                )
                res = install_single_archive(dest, self.game_dir, live_mode=live_mode)
                self.after(0, self._set_dl_ui, f"[INSTALADO] {dest.name} ({len(res)} item(s))", 1.0)
                if self.tray_icon:
                    try: self.tray_icon.notify(f"Mod instalado: {dest.name}", APP_NAME)
                    except Exception: pass
            except Exception as e:
                self.after(0, self._set_dl_ui, f"[ERRO NXM] {e}", 0.0)
        threading.Thread(target=worker, daemon=True).start()

    # ---------- TELEMETRIA & BENCHMARK ----------
    def _build_telemetria(self):
        f = ctk.CTkScrollableFrame(self.content, fg_color="transparent"); self.frames["telemetria"] = f
        ctk.CTkLabel(f, text="Scanner de Hardware & Benchmark da Sessão", font=("Segoe UI", 24, "bold")).pack(anchor="w", pady=(0, 2))
        ctk.CTkLabel(f, text="Telemetria em segundo plano com relatório formatado e Card PNG.", font=("Segoe UI", 13), text_color=TEXT_MUTED).pack(anchor="w", pady=(0, 10))
        self.card_hw = ctk.CTkFrame(f, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER_SUBTLE); self.card_hw.pack(fill="x", pady=6)
        ctk.CTkLabel(self.card_hw, text="Silício Detectado:", font=("Segoe UI", 15, "bold"), text_color="#38BDF8").pack(anchor="w", padx=18, pady=(12, 4))
        self.lbl_hw_specs = ctk.CTkLabel(self.card_hw, text="Escaneando...", font=("Segoe UI", 13), justify="left"); self.lbl_hw_specs.pack(anchor="w", padx=18, pady=(0, 10))
        rhw = ctk.CTkFrame(self.card_hw, fg_color="transparent"); rhw.pack(fill="x", padx=18, pady=(0, 12))
        self.btn_auto_tune = ctk.CTkButton(rhw, text="⚡ Calibrar Hardware", height=38, fg_color=ACCENT_EMERALD, font=("Segoe UI", 12, "bold"), corner_radius=8, command=self._apply_auto_hw_tune); self.btn_auto_tune.pack(side="left", padx=(0, 12))
        ctk.CTkButton(rhw, text="Reescanear", height=38, fg_color=BG_ELEVATED, font=("Segoe UI", 12), corner_radius=8, command=self.refresh_telemetria).pack(side="left")

        cb = ctk.CTkFrame(f, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER_SUBTLE); cb.pack(fill="x", pady=6)
        ctk.CTkLabel(cb, text="Gravador de Benchmark Invisível:", font=("Segoe UI", 15, "bold"), text_color=ACCENT_AMBER).pack(anchor="w", padx=18, pady=(12, 4))
        rb = ctk.CTkFrame(cb, fg_color="transparent"); rb.pack(fill="x", padx=18, pady=(4, 12))
        self.btn_bench_toggle = ctk.CTkButton(rb, text="▶ Iniciar Gravador", height=38, fg_color="#2563EB", font=("Segoe UI", 12, "bold"), corner_radius=8, command=self._toggle_benchmark); self.btn_bench_toggle.pack(side="left", padx=(0, 10))
        self.lbl_bench_live = ctk.CTkLabel(rb, text="Gravador Parado", font=("Segoe UI", 13, "bold"), text_color=TEXT_MUTED); self.lbl_bench_live.pack(side="left")

        cd = ctk.CTkFrame(f, fg_color="#101726", corner_radius=12, border_width=1, border_color="#1E2C44"); cd.pack(fill="x", pady=6)
        ctk.CTkLabel(cd, text="Relatório Completo:", font=("Segoe UI", 14, "bold"), text_color="#60A5FA").pack(anchor="w", padx=18, pady=(12, 6))
        self.txt_diag = ctk.CTkTextbox(cd, height=180, font=("Consolas", 12), fg_color="#090D16", text_color="#E2E8F0"); self.txt_diag.pack(fill="x", padx=18, pady=(0, 10))
        rexp = ctk.CTkFrame(cd, fg_color="transparent"); rexp.pack(fill="x", padx=18, pady=(0, 14))
        ctk.CTkButton(rexp, text="📋 Copiar Texto", height=34, fg_color=ACCENT_EMERALD, font=("Segoe UI", 12, "bold"), command=self._copy_bench_text).pack(side="left", padx=(0, 12))
        ctk.CTkButton(rexp, text="📸 Gerar Card PNG", height=34, fg_color="#6366F1", font=("Segoe UI", 12, "bold"), command=self._export_bench_png).pack(side="left", padx=(0, 12))
        ctk.CTkButton(rexp, text="🗑️ Limpar Relatório", height=34, fg_color="#DC2626", hover_color="#991B1B", font=("Segoe UI", 12, "bold"), command=self._clear_bench_session).pack(side="left", padx=(0, 12))
        self.btn_upgrade_link = ctk.CTkButton(rexp, text="🛒 Upgrade", height=34, fg_color="#D97706", font=("Segoe UI", 12, "bold"), command=lambda: open_hardware_deal("gpu" if "gpu" in str(getattr(self, "current_upgrade_title", "")).lower() else "ram"))

        self.upg_box = ctk.CTkFrame(f, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER_SUBTLE)
        self.upg_box.pack(fill="x", pady=8)
        self.lbl_upg_title = ctk.CTkLabel(self.upg_box, text="💡 Sugestões de Upgrade p/ Modpacks no RDR2 (Pré-Análise):", font=("Segoe UI", 14, "bold"), text_color="#F59E0B")
        self.lbl_upg_title.pack(anchor="w", padx=18, pady=(12, 4))
        self.lbl_upg_sub = ctk.CTkLabel(self.upg_box, text="Com base no seu hardware atual. Execute o Gravador acima para obter o veredito real em jogo!", font=("Segoe UI", 11), text_color=TEXT_MUTED)
        self.lbl_upg_sub.pack(anchor="w", padx=18, pady=(0, 8))
        self.upg_rows_frame = ctk.CTkFrame(self.upg_box, fg_color="transparent")
        self.upg_rows_frame.pack(fill="x", padx=14, pady=(0, 10))

    def refresh_telemetria(self):
        hw = scan_full_hardware(); self.last_hw_obj = hw
        self.lbl_hw_specs.configure(text=f"• GPU: {hw['gpu']} ({hw['vram']} GB VRAM)  |  RAM: {hw['ram_free']} GB livres / {hw['ram_tot']} GB ({hw['ram_load']}%)\n• CPU: {hw['cpu']}  •  Recomendado: {hw['preset_name']}")
        self.btn_auto_tune.configure(text=f"⚡ Calibrar para {hw['preset_name']}", fg_color=hw['preset_color'])
        if not self.last_diag_obj:
            saved = benchmark_engine.load_last_saved()
            if saved:
                self.last_diag_obj = saved["diag"]
                self._render_diag_box(self.last_diag_obj, saved.get("hw", hw))
            else:
                self._refresh_upg_cards(hw, diag=None)

    def _render_diag_box(self, diag, hw):
        asis, lmls = get_active_mods(self.game_dir)
        self.txt_diag.delete("1.0", "end"); self.txt_diag.insert("1.0", format_pretty_report(diag, hw, len(asis), len(lmls)))
        if diag.get("upgrade"):
            t, u = diag["upgrade"]; self.current_upgrade_url = u; self.current_upgrade_title = t
            self.btn_upgrade_link.configure(text=f"🛒 {t}"); self.btn_upgrade_link.pack(side="left")
        else: self.btn_upgrade_link.pack_forget()
        self._refresh_upg_cards(hw, diag=diag)

    def _apply_auto_hw_tune(self):
        hw = self.last_hw_obj or scan_full_hardware()
        messagebox.showinfo(APP_NAME, apply_vram_profile(int(hw["preset_vram"]))[1]); self.refresh_telemetria()

    def _toggle_benchmark(self):
        if not benchmark_engine.is_running:
            benchmark_engine.start(); self.btn_bench_toggle.configure(text="⏹ Finalizar & Gerar", fg_color=ACCENT_RED); self.lbl_bench_live.configure(text="● GRAVANDO...", text_color=ACCENT_EMERALD)
        else:
            hw = self.last_hw_obj or scan_full_hardware(); diag = benchmark_engine.stop(hw); self.last_diag_obj = diag
            self.btn_bench_toggle.configure(text="▶ Iniciar Gravador", fg_color="#2563EB"); self.lbl_bench_live.configure(text="Sessão salva!", text_color=TEXT_MUTED)
            self._render_diag_box(diag, hw)

    def _copy_bench_text(self):
        t = self.txt_diag.get("1.0", "end").strip()
        if t: self.clipboard_clear(); self.clipboard_append(t); messagebox.showinfo(APP_NAME, "Relatório copiado!")

    def _export_bench_png(self):
        if not self.last_diag_obj: messagebox.showwarning(APP_NAME, "Grave uma sessão primeiro."); return
        hw = self.last_hw_obj or scan_full_hardware(); asis, lmls = get_active_mods(self.game_dir)
        out = get_data_dir() / "reports" / f"Benchmark_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        generate_telemetry_png(self.last_diag_obj, hw, len(asis), len(lmls), out)
        subprocess.Popen(["explorer", str(out)])

    # ---------- PERFIS ----------
    def _build_perfis(self):
        f = ctk.CTkScrollableFrame(self.content, fg_color="transparent"); self.frames["perfis"] = f
        ctk.CTkLabel(f, text="Perfis de Mods 1-Clique", font=("Segoe UI", 24, "bold")).pack(anchor="w", pady=(0, 8))
        cs = ctk.CTkFrame(f, fg_color=BG_CARD, corner_radius=12); cs.pack(fill="x", pady=6)
        row = ctk.CTkFrame(cs, fg_color="transparent"); row.pack(fill="x", padx=18, pady=14)
        self.entry_prof = ctk.CTkEntry(row, height=36, font=("Segoe UI", 13)); self.entry_prof.insert(0, "Live Estavel"); self.entry_prof.pack(side="left", fill="x", expand=True, padx=(0, 12))
        ctk.CTkButton(row, text="💾 Salvar Perfil Atual", height=36, fg_color=ACCENT_EMERALD, font=("Segoe UI", 12, "bold"), command=lambda: [messagebox.showinfo(APP_NAME, save_profile(self.entry_prof.get(), self.game_dir)[1]), self.refresh_perfis()]).pack(side="left")
        self.scroll_profs = ctk.CTkFrame(f, fg_color=BG_CARD, corner_radius=12); self.scroll_profs.pack(fill="x", pady=8)

    def refresh_perfis(self):
        for w in self.scroll_profs.winfo_children(): w.destroy()
        profs = list_profiles()
        if not profs: ctk.CTkLabel(self.scroll_profs, text="Nenhum perfil salvo ainda.", text_color=TEXT_MUTED).pack(anchor="w", padx=18, pady=14)
        for p in profs:
            r = ctk.CTkFrame(self.scroll_profs, fg_color=BG_ELEVATED, corner_radius=8); r.pack(fill="x", padx=14, pady=4)
            ctk.CTkLabel(r, text=f"📁 {p}", font=("Segoe UI", 13, "bold")).pack(side="left", padx=12, pady=8)
            ctk.CTkButton(r, text="⚡ Aplicar", height=30, fg_color="#2563EB", command=lambda n=p: self._apply_prof(n)).pack(side="right", padx=10, pady=6)

    def _apply_prof(self, name):
        if is_process_running("RDR2.exe"): messagebox.showwarning(APP_NAME, "Feche o RDR2 primeiro!"); return
        messagebox.showinfo(APP_NAME, apply_profile(name, self.game_dir, self.quarantine_dir)[1])

    # ---------- PAINEL ----------
    def _build_painel(self):
        f = ctk.CTkScrollableFrame(self.content, fg_color="transparent"); self.frames["painel"] = f
        ctk.CTkLabel(f, text="Painel da Instalação", font=("Segoe UI", 24, "bold")).pack(anchor="w", pady=(0, 8))
        c = ctk.CTkFrame(f, fg_color=BG_CARD, corner_radius=12); c.pack(fill="x", pady=6)
        row = ctk.CTkFrame(c, fg_color="transparent"); row.pack(fill="x", padx=18, pady=14)
        self.entry_game = ctk.CTkEntry(row, height=36); self.entry_game.insert(0, self.game_dir); self.entry_game.pack(side="left", fill="x", expand=True, padx=(0, 12))
        ctk.CTkButton(row, text="Auto-Detectar", width=120, height=36, fg_color="#2563EB", command=self._auto_find_game).pack(side="left", padx=4)
        ctk.CTkButton(row, text="Procurar...", width=95, height=36, fg_color=BG_ELEVATED, command=self._browse_game).pack(side="left")
        self.health_frame = ctk.CTkFrame(f, fg_color=BG_CARD, corner_radius=12); self.health_frame.pack(fill="x", pady=6)
        acts = ctk.CTkFrame(f, fg_color="transparent"); acts.pack(fill="x", pady=8)
        ctk.CTkButton(acts, text="Sincronizar ModManager", height=36, fg_color="#2563EB", command=lambda: messagebox.showinfo(APP_NAME, f"{fix_modmanager_path(self.game_dir)} configs atualizadas.")).pack(side="left", padx=(0, 12))
        ctk.CTkButton(acts, text="Abrir Pasta RDR2", height=36, fg_color=BG_ELEVATED, command=lambda: subprocess.Popen(["explorer", self.game_dir])).pack(side="left", padx=4)
        ctk.CTkButton(acts, text="Abrir ModManager", height=36, fg_color=BG_ELEVATED, command=self._open_mm).pack(side="left", padx=4)
        self.lbl_painel_stats = ctk.CTkLabel(f, text="", font=("Segoe UI", 13), text_color=TEXT_MUTED); self.lbl_painel_stats.pack(anchor="w", pady=6)

    def _auto_find_game(self):
        found = find_game_dir()
        if found: self.game_dir = found; self._persist_cfg(); self.entry_game.delete(0, "end"); self.entry_game.insert(0, found); self.refresh_painel()

    def _browse_game(self):
        d = filedialog.askdirectory()
        if d: self.game_dir = d; self._persist_cfg(); self.entry_game.delete(0, "end"); self.entry_game.insert(0, d); self.refresh_painel()

    def _open_mm(self):
        mm = Path(self.game_dir) / "ModManager" / "ModManager.UI.exe"
        if mm.exists(): subprocess.Popen([str(mm)], cwd=str(mm.parent))

    def refresh_painel(self):
        self.game_dir = self.entry_game.get().strip(); self._persist_cfg()
        for w in self.health_frame.winfo_children(): w.destroy()
        grid = ctk.CTkFrame(self.health_frame, fg_color="transparent"); grid.pack(fill="x", padx=18, pady=12)
        for i, (k, ok) in enumerate(check_base_health(self.game_dir).items()):
            ctk.CTkLabel(grid, text=f"{'● OK' if ok else '● FALTANDO'}  {k}", text_color=ACCENT_EMERALD if ok else ACCENT_RED, font=("Segoe UI", 12, "bold")).grid(row=i//2, column=i%2, sticky="w", padx=12, pady=3)
        asis, lmls = get_active_mods(self.game_dir); tot, avail, load = get_ram_info()
        self.lbl_painel_stats.configure(text=f"Ativos: {len(asis)} ASI | {len(lmls)} LML  •  RAM: {avail} GB livres / {tot} GB ({load}%)")

    # ---------- INSTALADOR LOCAL ----------
    def _build_instalador(self):
        f = ctk.CTkFrame(self.content, fg_color="transparent"); self.frames["instalador"] = f
        ctk.CTkLabel(f, text="Instalador Local (.zip / .rar / .7z)", font=("Segoe UI", 24, "bold")).pack(anchor="w", pady=(0, 8))
        c = ctk.CTkFrame(f, fg_color=BG_CARD, corner_radius=12); c.pack(fill="x", pady=4)
        row = ctk.CTkFrame(c, fg_color="transparent"); row.pack(fill="x", padx=16, pady=(12, 6))
        self.entry_mods = ctk.CTkEntry(row, height=36); self.entry_mods.insert(0, self.mods_dir); self.entry_mods.pack(side="left", fill="x", expand=True, padx=(0, 12))
        ctk.CTkButton(row, text="Escolher...", width=105, height=36, fg_color=BG_ELEVATED, command=self._browse_mods).pack(side="left")
        ctk.CTkSwitch(c, text="Modo Live Seguro (bloqueia mods +18, RDO e 'stream' solto)", variable=self.live_mode_var, font=("Segoe UI", 12), command=self._persist_cfg).pack(anchor="w", padx=16, pady=(0, 10))
        btns = ctk.CTkFrame(f, fg_color="transparent"); btns.pack(fill="x", pady=6)
        ctk.CTkButton(btns, text="🔍 1. Pré-Scan", height=36, fg_color=ACCENT_AMBER, font=("Segoe UI", 12, "bold"), command=self._run_prescan).pack(side="left", padx=(0, 6))
        ctk.CTkButton(btns, text="📁 2. Organizar & (1)", height=36, fg_color="#2563EB", font=("Segoe UI", 12, "bold"), command=self._run_organize).pack(side="left", padx=(0, 6))
        ctk.CTkButton(btns, text="🚀 3. Instalar (Auto mods.xml)", height=36, fg_color=ACCENT_EMERALD, font=("Segoe UI", 12, "bold"), command=self._run_install).pack(side="left")
        self.txt_install_log = ctk.CTkTextbox(f, font=("Consolas", 12), fg_color="#090B0E"); self.txt_install_log.pack(fill="both", expand=True, pady=(6, 0))

    def _browse_mods(self):
        d = filedialog.askdirectory()
        if d: self.mods_dir = d; self.quarantine_dir = str(Path(d) / "_Quarentena"); self._persist_cfg(); self.entry_mods.delete(0, "end"); self.entry_mods.insert(0, d)

    def _log_inst(self, msg):
        self.txt_install_log.insert("end", msg + "\n"); self.txt_install_log.see("end")

    def _run_prescan(self):
        self.mods_dir = self.entry_mods.get().strip(); self._persist_cfg(); self.txt_install_log.delete("1.0", "end")
        w, s = pre_scan_conflicts(self.mods_dir, self.game_dir)
        for x in w + s: self._log_inst(x)

    def _run_organize(self):
        self.mods_dir = self.entry_mods.get().strip(); self._persist_cfg(); self.txt_install_log.delete("1.0", "end")
        for x in deduplicate_and_organize(self.mods_dir): self._log_inst(x)

    def _run_install(self):
        self.mods_dir = self.entry_mods.get().strip(); self._persist_cfg(); self.txt_install_log.delete("1.0", "end")
        threading.Thread(target=lambda: [self.after(0, lambda r=res: [self._log_inst(x) for x in r] or self._log_inst("[CONCLUÍDO]")) for res in [smart_install_folder(self.mods_dir, self.game_dir, live_mode=self.live_mode_var.get(), progress_cb=lambda m: self.after(0, self._log_inst, m))]], daemon=True).start()

    # ---------- CURADORIA ----------
    def _build_curadoria(self):
        f = ctk.CTkScrollableFrame(self.content, fg_color="transparent"); self.frames["curadoria"] = f
        ctk.CTkLabel(f, text="Estilos de Gameplay", font=("Segoe UI", 24, "bold")).pack(anchor="w", pady=(0, 8))
        for preset in GAMEPLAY_PRESETS:
            c = ctk.CTkFrame(f, fg_color=BG_CARD, corner_radius=12); c.pack(fill="x", pady=6)
            h = ctk.CTkFrame(c, fg_color="transparent"); h.pack(fill="x", padx=16, pady=(12, 4))
            ctk.CTkLabel(h, text=preset["nome"], font=("Segoe UI", 15, "bold"), text_color=preset["cor"]).pack(side="left")
            ctk.CTkLabel(h, text=preset["impacto"], font=("Segoe UI", 11), text_color=TEXT_MUTED).pack(side="right")
            box = ctk.CTkFrame(c, fg_color=BG_ELEVATED, corner_radius=8); box.pack(fill="x", padx=16, pady=(4, 12))
            for n, d in preset["mods"]: ctk.CTkLabel(box, text=f"• {n}: {d}", font=("Segoe UI", 12), anchor="w").pack(fill="x", padx=12, pady=2)

    # ---------- DOUTOR & SADIE ----------

    def _open_vault_folder(self):
        import subprocess
        v = get_vault_dir()
        subprocess.Popen(["explorer", str(v)])

    def _run_sanitizer(self):
        from tkinter import messagebox
        res = audit_and_sanitize(self.game_dir)
        if not res.get("success"):
            messagebox.showerror(APP_NAME, res.get("msg", "Erro ao executar auditoria."))
            return
        
        acts = res.get("actions", [])
        warns = res.get("warnings", [])
        vault = res.get("vault_path", "")

        msg = []
        if vault:
            msg.append(f"🛡️ Ponto de Restauracao criado no Cofre:\n{vault}\n(Seus saves e mods estao 100% protegidos!)\n")
        
        if acts:
            msg.append(f"🔧 Arquivos Reorganizados ({len(acts)}):")
            for a in acts[:12]:
                msg.append(f" • {a}")
            if len(acts) > 12:
                msg.append(f" ... e mais {len(acts)-12} arquivos corrigidos.")
        else:
            msg.append("✅ Todas as pastas estao perfeitas! Zero arquivos fora do lugar.")

        if warns:
            msg.append("\n⚠️ Conflitos Identificados:")
            for w in warns:
                msg.append(f" • {w}")

        messagebox.showinfo("Auditoria & Cofre de Saves", "\n".join(msg))
        if hasattr(self, "refresh_doutor"):
            self.refresh_doutor()



    def _refresh_upg_cards(self, hw, diag=None):
        if not hasattr(self, "upg_rows_frame"): return
        for w in self.upg_rows_frame.winfo_children(): w.destroy()

        ram_tot = hw.get("ram_tot", 16)
        vram = hw.get("vram", 6)
        gargalos_comps = [g.get("component", "").lower() for g in (diag.get("gargalos", []) if diag else [])]

        if diag:
            if diag.get("gargalos"):
                self.upg_box.configure(border_color="#F43F5E", border_width=2)
                self.lbl_upg_title.configure(text="⚠️ VEREDITO PÓS-BENCHMARK: Gargalo detectado! Upgrade recomendado:", text_color="#F43F5E")
                self.lbl_upg_sub.configure(text=diag.get("resumo", "A sessão apresentou gargalos reais durante o jogo."))
            else:
                self.upg_box.configure(border_color="#10B981", border_width=1)
                self.lbl_upg_title.configure(text="✅ VEREDITO PÓS-BENCHMARK: Sessão equilibrada!", text_color="#10B981")
                self.lbl_upg_sub.configure(text="Seu PC rodou liso! As opções abaixo são upgrades opcionais para texturas 2K/4K:")
        else:
            self.upg_box.configure(border_color=BORDER_SUBTLE, border_width=1)
            self.lbl_upg_title.configure(text="💡 Sugestões de Upgrade p/ Modpacks no RDR2 (Pré-Análise):", text_color="#F59E0B")
            self.lbl_upg_sub.configure(text=f"Análise inicial do seu PC ({ram_tot} GB RAM | {vram} GB VRAM). Execute o Gravador para obter o veredito real!")

        # Montar recomendacoes conforme hardware + gargalos
        items = []
        if ram_tot < 32 or any("ram" in c for c in gargalos_comps):
            is_alert = any("ram" in c for c in gargalos_comps)
            desc = "ALERTA NO BENCHMARK: Pico alto de RAM! 32 GB elimina travamentos em cidades." if is_alert else f"Você tem {ram_tot} GB. Modpacks pesados (WhyEm + 4K) se beneficiam muito de 32 GB."
            items.append(("ram", AFFILIATE_LINKS["ram"]["title"], desc, is_alert))
        if vram <= 8 or any("vram" in c for c in gargalos_comps):
            is_alert = any("vram" in c for c in gargalos_comps)
            desc = "ALERTA NO BENCHMARK: Oscilacoes de Frame Pacing! GPU 8–12 GB+ traz folga em Ultra." if is_alert else f"Sua GPU tem {vram} GB VRAM. Ideal para 1080p; para 2K/4K + ReShade considere 8–12 GB+."
            items.append(("gpu", AFFILIATE_LINKS["gpu"]["title"], desc, is_alert))
            items.append(("gpu_amd", AFFILIATE_LINKS["gpu_amd"]["title"], AFFILIATE_LINKS["gpu_amd"]["desc"], False))
        items.append(("ssd", AFFILIATE_LINKS["ssd"]["title"], AFFILIATE_LINKS["ssd"]["desc"], False))

        for cat_key, title, desc, is_alert in items:
            row_bg = "#2A121C" if is_alert else "#10192A"
            row_f = ctk.CTkFrame(self.upg_rows_frame, fg_color=row_bg, corner_radius=8)
            row_f.pack(fill="x", pady=4)

            info_f = ctk.CTkFrame(row_f, fg_color="transparent")
            info_f.pack(side="left", fill="x", expand=True, padx=12, pady=8)
            prefix = "🔥 [PRIORIDADE] " if is_alert else "• "
            t_col = "#FDA4AF" if is_alert else "#E2E8F0"
            ctk.CTkLabel(info_f, text=f"{prefix}{title}", font=("Segoe UI", 12, "bold"), text_color=t_col).pack(anchor="w")
            ctk.CTkLabel(info_f, text=desc, font=("Segoe UI", 11), text_color=TEXT_MUTED).pack(anchor="w")

            btn_f = ctk.CTkFrame(row_f, fg_color="transparent")
            btn_f.pack(side="right", padx=10, pady=8)
            _b = ctk.CTkButton(btn_f, text="🛒 Ver Mais Barato", width=215, height=32, fg_color="#10B981", hover_color="#059669", text_color="#FFFFFF", font=("Segoe UI", 11, "bold"))
            def _ao_clicar(k=cat_key, btn=_b):
                btn.configure(text="Buscando menor preço...", state="disabled")
                def _fim(deal):
                    lojas = {"amazon": "Amazon", "shopee": "Shopee", "mercadolivre": "M. Livre"}
                    st_nm = lojas.get(str(deal.get("store") or "").lower(), "Loja")
                    pr = float(deal.get("price") or 0.0)
                    txt = f"✅ {st_nm} • R$ {pr:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") if pr > 0 else f"🔗 Aberto na {st_nm}"
                    self.after(0, lambda: btn.configure(text=txt, state="normal"))
                open_hardware_deal(k, "", on_done=_fim)
            _b.configure(command=_ao_clicar)
            _b.pack(side="left", padx=5)

    def _clear_bench_session(self):
        from core.settings import get_data_dir
        self.last_diag_obj = None
        self.txt_diag.delete("1.0", "end")
        self.lbl_bench_live.configure(text="Gravador Parado", text_color=TEXT_MUTED)
        if hasattr(self, "btn_upgrade_link"):
            self.btn_upgrade_link.pack_forget()
        try:
            try:
                if benchmark_engine.last_json.exists(): benchmark_engine.last_json.unlink()
            except Exception: pass
            for f in get_data_dir().glob("*bench*"):
                try: f.unlink()
                except Exception: pass
        except Exception:
            pass
        self.refresh_telemetria()

    def _build_doutor(self):
        f = ctk.CTkFrame(self.content, fg_color="transparent"); self.frames["doutor"] = f
        hdr = ctk.CTkFrame(f, fg_color="transparent"); hdr.pack(fill="x", pady=(0, 6))
        ctk.CTkLabel(hdr, text="Doutor de Erros & Quarentena", font=("Segoe UI", 24, "bold")).pack(side="left")
        ctk.CTkButton(hdr, text="Reanalisar", width=95, height=32, fg_color="#2563EB", corner_radius=8, command=self.refresh_doutor).pack(side="right", padx=(4, 0))
        ctk.CTkButton(hdr, text="📂 Cofre de Saves", width=124, height=32, fg_color=BG_ELEVATED, font=("Segoe UI", 11, "bold"), corner_radius=8, command=self._open_vault_folder).pack(side="right", padx=6)
        ctk.CTkButton(hdr, text="🩺 Auditar Pastas", height=32, fg_color=ACCENT_EMERALD, font=("Segoe UI", 11, "bold"), corner_radius=8, command=self._run_sanitizer).pack(side="right", padx=6)

        # Seletor limpo: Diagnostico vs Buscar Bugs & Solucoes
        self._doutor_seg = ctk.CTkSegmentedButton(
            f,
            values=["Diagnóstico & Quarentena", "🔎 Buscar Bugs & Soluções"],
            height=34, corner_radius=10,
            fg_color="#0F172A",
            selected_color="#2563EB", selected_hover_color="#3B82F6",
            unselected_color="#141E30", unselected_hover_color="#1E2C45",
            text_color="#F8FAFC", font=("Segoe UI", 12, "bold"),
            command=self._switch_doutor_view,
        )
        self._doutor_seg.pack(anchor="w", pady=(0, 8))

        # Container principal das duas sub-telas
        self._doutor_stack = ctk.CTkFrame(f, fg_color="transparent")
        self._doutor_stack.pack(fill="both", expand=True)
        self._doutor_stack.grid_rowconfigure(0, weight=1)
        self._doutor_stack.grid_columnconfigure(0, weight=1)

        # --- Sub-tela 1: Diagnostico & Quarentena ---
        self._doutor_view_diag = ctk.CTkFrame(self._doutor_stack, fg_color="transparent")
        cs = ctk.CTkFrame(self._doutor_view_diag, fg_color="#241B12", corner_radius=10, border_width=1, border_color="#D97706")
        cs.pack(fill="x", pady=(0, 8))
        cstop = ctk.CTkFrame(cs, fg_color="transparent"); cstop.pack(fill="x", padx=14, pady=(8, 3))
        ctk.CTkLabel(cstop, text="🛠️ Correções Rápidas (Sadie / Tiroteio):", font=("Segoe UI", 13, "bold"), text_color=ACCENT_AMBER).pack(side="left")
        ctk.CTkButton(cstop, text="🔎 Ver todos os bugs...", height=24, width=155, corner_radius=8, fg_color="#1D2A42", hover_color="#2563EB", font=("Segoe UI", 11, "bold"), command=lambda: self._switch_doutor_view("🔎 Buscar Bugs & Soluções")).pack(side="right")
        rs = ctk.CTkFrame(cs, fg_color="transparent"); rs.pack(fill="x", padx=14, pady=(0, 10))
        ctk.CTkButton(rs, text="Reparo Sadie (Epílogo)", height=30, fg_color=ACCENT_AMBER, font=("Segoe UI", 11, "bold"), corner_radius=8, command=self._run_sadie_fix).pack(side="left", padx=(0, 8))
        ctk.CTkButton(rs, text="Restaurar Sadie", height=30, fg_color=ACCENT_EMERALD, font=("Segoe UI", 11, "bold"), corner_radius=8, command=self._restore_sadie_fix).pack(side="left", padx=(0, 8))
        ctk.CTkButton(rs, text="💥 Tiroteio Liso", height=30, fg_color="#7C3AED", hover_color="#6D28D9", font=("Segoe UI", 11, "bold"), corner_radius=8, command=self._quick_shootout_fix).pack(side="left")

        self.scroll_doutor = ctk.CTkScrollableFrame(self._doutor_view_diag, fg_color=BG_CARD, corner_radius=12, height=175)
        self.scroll_doutor.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(self._doutor_view_diag, text="Quarentena Externa (sincronizada com mods.xml):", font=("Segoe UI", 13, "bold"), text_color=ACCENT_AMBER).pack(anchor="w", pady=(0, 4))
        self.scroll_quarantine = ctk.CTkScrollableFrame(self._doutor_view_diag, fg_color=BG_CARD, corner_radius=12)
        self.scroll_quarantine.pack(fill="both", expand=True)

        # --- Sub-tela 2: Buscar Bugs & Solucoes ---
        self._doutor_view_bugs = ctk.CTkFrame(self._doutor_stack, fg_color="transparent")
        sbar = ctk.CTkFrame(self._doutor_view_bugs, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER_SUBTLE)
        sbar.pack(fill="x", pady=(0, 8))
        srow = ctk.CTkFrame(sbar, fg_color="transparent"); srow.pack(fill="x", padx=14, pady=(12, 6))
        self._bug_search_var = ctk.StringVar(value="")
        self._bug_entry = ctk.CTkEntry(
            srow, textvariable=self._bug_search_var, height=36,
            placeholder_text="Digite o bug, missão ou sintoma (ex.: sadie, tiroteio, erro 17, ffffffff, tela preta, saint denis)..."
        )
        self._bug_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self._bug_entry.bind("<KeyRelease>", lambda e: self._render_bug_catalog())
        ctk.CTkButton(srow, text="Limpar", width=80, height=36, fg_color=BG_ELEVATED, corner_radius=8, command=lambda: self._set_bug_query("")).pack(side="left")

        chips = ctk.CTkFrame(sbar, fg_color="transparent"); chips.pack(fill="x", padx=14, pady=(0, 10))
        for lbl, q in [
            ("Todos", ""), ("Sadie", "sadie"), ("Tiroteio", "tiroteio"),
            ("Erro 17", "erro 17"), ("FFFFFFFF", "ffffffff"),
            ("Tela Preta", "tela preta"), ("Saint Denis", "saint denis"), ("LML / ASI", "dinput8"),
        ]:
            ctk.CTkButton(
                chips, text=lbl, height=26, width=0, corner_radius=13,
                fg_color="#1B2538", hover_color="#2563EB",
                border_width=1, border_color="#2E4266",
                font=("Segoe UI", 11, "bold"),
                command=lambda val=q: self._set_bug_query(val),
            ).pack(side="left", padx=(0, 6))

        self._bug_count_lbl = ctk.CTkLabel(self._doutor_view_bugs, text="", font=("Segoe UI", 11, "bold"), text_color=TEXT_MUTED)
        self._bug_count_lbl.pack(anchor="w", padx=4, pady=(0, 4))
        self._bug_scroll = ctk.CTkScrollableFrame(self._doutor_view_bugs, fg_color=BG_CARD, corner_radius=12)
        self._bug_scroll.pack(fill="both", expand=True)

        self._build_bug_db()
        self._doutor_seg.set("Diagnóstico & Quarentena")
        self._doutor_view_diag.grid(row=0, column=0, sticky="nsew")
        self._render_bug_catalog()

    def _switch_doutor_view(self, label: str):
        self._doutor_seg.set(label)
        self._doutor_view_diag.grid_forget()
        self._doutor_view_bugs.grid_forget()
        if "Buscar" in label:
            self._doutor_view_bugs.grid(row=0, column=0, sticky="nsew")
            self._render_bug_catalog()
            try:
                self._bug_entry.focus_set()
            except Exception:
                pass
        else:
            self._doutor_view_diag.grid(row=0, column=0, sticky="nsew")

    def _set_bug_query(self, q: str):
        self._bug_search_var.set(q)
        self._render_bug_catalog()

    def _quick_shootout_fix(self):
        if is_process_running("RDR2.exe"):
            messagebox.showwarning(APP_NAME, "Feche o RDR2 primeiro!")
            return
        self._apply_smooth_shootout()
        self.refresh_doutor()

    def _norm_txt(self, s: str) -> str:
        import unicodedata
        return "".join(c for c in unicodedata.normalize("NFKD", str(s).lower()) if not unicodedata.combining(c))

    def _build_bug_db(self):
        self._bug_db = [
            {
                "tag": "MISSÃO", "color": "#F59E0B",
                "title": "Bug da Missão da Sadie (Epílogo) / Rancho Pronghorn",
                "keys": "sadie epilogo missao pronghorn john marston cutscene travar congelar version.dll vfs.asi",
                "cause": "Os arquivos version.dll e/ou vfs.asi entram em conflito com o gatilho da cutscene/missão no Epílogo.",
                "steps": "1) Feche o RDR2.  2) Clique em 'Reparo Sadie' abaixo (move version.dll e vfs.asi para a quarentena e limpa shaders).  3) Passe a missão normalmente.  4) Feche o jogo e clique em 'Restaurar Mods'.",
                "actions": [
                    ("Ativar Reparo Sadie", ACCENT_AMBER, self._run_sadie_fix),
                    ("Restaurar Mods", ACCENT_EMERALD, self._restore_sadie_fix),
                ],
            },
            {
                "tag": "COMBATE", "color": "#A855F7",
                "title": "Travar ou congelar no tiroteio (Stutter em combate)",
                "keys": "tiroteio combate travar congelar congela travando stutter tiro npc ia pdo peddamageoverhaul enemyhealing realisticnpc cpu fps",
                "cause": "Muitos scripts de IA ativos juntos (PedDamageOverhaul + EnemyHealing + RealisticNPCBehavior) disputam cada NPC durante tiroteios intensos.",
                "steps": "1) Feche o RDR2.  2) Clique em 'Aplicar Modo Tiroteio Liso' (isola EnemyHealing.asi e RealisticNPCBehavior.asi na quarentena).  3) Se ainda engasgar, reduza Reflexos para High/Medium em 'PC & VRAM'.",
                "actions": [
                    ("💥 Aplicar Modo Tiroteio Liso", "#7C3AED", self._quick_shootout_fix),
                    ("Abrir VRAM & system.xml", "#2563EB", lambda: self.show_tab("memoria")),
                ],
            },
            {
                "tag": "CRÍTICO", "color": "#F43F5E",
                "title": "Erro 17 / Rockstar Launcher / Social Club",
                "keys": "erro 17 launcher rockstar social club verificacao offline abrir jogo travando conta",
                "cause": "Ocorre por conflito de verificação do Rockstar Launcher/Social Club com mods. Não ative a trava por padrão — só se o erro realmente acontecer.",
                "steps": "• Jogo original: lembre-se de que a Rockstar não recomenda mods (jogue apenas no Modo História, nunca Online).  • Versão alternativa / offline: deixe o Launcher em modo Offline primeiro.  • Se mesmo assim der Erro 17: vá em 'Blindagem (10s)' > '1. Abrir Jogo Livre' > entre no Modo História > ative a trava de 10s.",
                "actions": [
                    ("🛡️ Ir p/ Blindagem (10s)", ACCENT_RED, lambda: self.show_tab("blindagem")),
                ],
            },
            {
                "tag": "CRASH", "color": "#F43F5E",
                "title": "Unknown Error: FFFFFFFF (jogo fecha sozinho)",
                "keys": "ffffffff unknown error crash fechar sozinho fecha memoria heap pool vulkan dx12",
                "cause": "Estouro de pool de memória, conflito de gameconfig/shader ou instabilidade da API gráfica (Vulkan vs DX12) com mods.",
                "steps": "1) Clique em 'Limpar Shaders'.  2) Em 'PC & VRAM', aplique o perfil de VRAM correto da sua placa.  3) Evite misturar mais de um gameconfig.xml e teste alternar entre Vulkan e DX12.",
                "actions": [
                    ("Limpar Shaders", "#0284C7", lambda: [clean_shaders(), messagebox.showinfo(APP_NAME, "Cache de shaders (sga_*) limpo com sucesso!"), self.refresh_doutor()]),
                    ("Abrir VRAM & system.xml", "#2563EB", lambda: self.show_tab("memoria")),
                ],
            },
            {
                "tag": "CRASH", "color": "#38BDF8",
                "title": "ERR_GFX_STATE / Crash de driver de vídeo",
                "keys": "err_gfx_state gfx driver video nvidia amd placa vulkan dx12 directx shader sga",
                "cause": "Cache de shaders (sga_*) corrompido ou ajuste gráfico acima da VRAM disponível na GPU.",
                "steps": "1) Feche o jogo e clique em 'Limpar Shaders' (não apaga seus saves!).  2) Ajuste o perfil de VRAM em 'PC & VRAM'.  3) Atualize o driver da sua GPU se o erro persistir.",
                "actions": [
                    ("Limpar Shaders", "#0284C7", lambda: [clean_shaders(), messagebox.showinfo(APP_NAME, "Cache de shaders limpo!"), self.refresh_doutor()]),
                    ("Abrir VRAM & system.xml", "#2563EB", lambda: self.show_tab("memoria")),
                ],
            },
            {
                "tag": "LOADING", "color": "#F59E0B",
                "title": "Tela preta / Loading infinito / Pasta lml/stream solta",
                "keys": "tela preta loading infinito carregando trava stream lml menu interface",
                "cause": "Pasta 'stream' solta dentro de lml/ ou quarentena interna lida pelo ScriptHook V2.",
                "steps": "1) Clique em 'Auditar Pastas' para isolar automaticamente pastas perigosas (com backup no Cofre de Saves).  2) Clique em 'Limpar Shaders' e teste abrir o Modo História novamente.",
                "actions": [
                    ("🩺 Auditar Pastas", ACCENT_EMERALD, self._run_sanitizer),
                    ("Limpar Shaders", "#0284C7", lambda: [clean_shaders(), messagebox.showinfo(APP_NAME, "Cache de shaders limpo!"), self.refresh_doutor()]),
                ],
            },
            {
                "tag": "MODS", "color": "#38BDF8",
                "title": "Mods não carregam (version.dll vs dinput8.dll / ScriptHook)",
                "keys": "nao carrega mod version.dll dinput8 scripthook asi lml modmanager loader base",
                "cause": "Loader ausente/desatualizado na pasta do RDR2.exe ou conflito usando version.dll e dinput8.dll juntos.",
                "steps": "1) Deixe apenas UM loader ASI (prefira dinput8.dll).  2) Confira em 'Início & Jogo' se ScriptHookRDR2.dll e a pasta lml estão em OK.  3) Baixe as Ferramentas Base em 'Mods & Downloads'.",
                "actions": [
                    ("Abrir Início & Jogo", "#2563EB", lambda: self.show_tab("painel")),
                    ("Ir p/ Ferramentas Base", ACCENT_EMERALD, lambda: self.show_tab("downloads")),
                ],
            },
            {
                "tag": "DESEMPENHO", "color": "#10B981",
                "title": "Queda de FPS / Travadas em Saint Denis (RAM / VRAM cheia)",
                "keys": "saint denis cidade ram vram fps lag engasgo textura 4k whyem 2060 6gb memoria",
                "cause": "Modpacks de textura 4K e população enchem facilmente 16 GB de RAM e 6 GB de VRAM em cidades densas.",
                "steps": "1) Em 'PC & VRAM', aplique o perfil de VRAM exato da sua GPU (6 GB para RTX 2060).  2) Troque mods de sangue/clima pesados por versões mais leves.  3) Feche abas extras do navegador antes de jogar.",
                "actions": [
                    ("Abrir VRAM & system.xml", "#2563EB", lambda: self.show_tab("memoria")),
                    ("Ver Hardware & Bench", "#475569", lambda: self.show_tab("telemetria")),
                ],
            },
            {
                "tag": "CONFLITO", "color": "#F59E0B",
                "title": "Conflito de Clima, Iluminação ou Mods de Sangue",
                "keys": "clima iluminacao vestigia seasons visualredemption sangue blood bloodbath bloodcrave piscando textura bugada",
                "cause": "Mais de um mod principal de clima/iluminação ou mais de um preset de sangue ativados simultaneamente no LML.",
                "steps": "1) Use apenas 1 mod principal de clima (ex.: VESTIGIA ou VisualRedemption).  2) Use apenas 1 mod de sangue (para 6 GB VRAM, prefira BloodCrave).  3) Reanalise os conflitos abaixo.",
                "actions": [
                    ("Reanalisar Conflitos", "#2563EB", lambda: [self.refresh_doutor(), self._switch_doutor_view("Diagnóstico & Quarentena")]),
                ],
            },
            {
                "tag": "SPAWN", "color": "#94A3B8",
                "title": "NPCs, cavalos, carroças ou trens sumindo / GameConfig",
                "keys": "gameconfig npc cavalo carroca trem spawn sumindo despawn memory pool stutterfix",
                "cause": "Mais de um gameconfig.xml misturado ou limite de memory pool estourado por mods de textura/tráfego.",
                "steps": "1) Mantenha apenas UM gameconfig.xml ativo.  2) Confira os alertas de conflito em 'Diagnóstico & Quarentena'.  3) Evite empilhar vários mods de população juntos.",
                "actions": [
                    ("Reanalisar Conflitos", "#2563EB", lambda: [self.refresh_doutor(), self._switch_doutor_view("Diagnóstico & Quarentena")]),
                ],
            },
        ]

    def _render_bug_catalog(self):
        if not hasattr(self, "_bug_scroll"):
            return
        for w in self._bug_scroll.winfo_children():
            w.destroy()
        q = self._norm_txt(self._bug_search_var.get().strip())
        terms = [t for t in q.split() if t]
        matches = []
        for item in self._bug_db:
            hay = self._norm_txt(f"{item['tag']} {item['title']} {item['keys']} {item['cause']} {item['steps']}")
            if all(t in hay for t in terms):
                matches.append(item)

        self._bug_count_lbl.configure(
            text=f"{len(matches)} solução(ões) encontrada(s)" + (f" para '{self._bug_search_var.get().strip()}'" if terms else "  •  Digite acima para filtrar em tempo real")
        )

        if not matches:
            empty = ctk.CTkFrame(self._bug_scroll, fg_color=BG_ELEVATED, corner_radius=10)
            empty.pack(fill="x", padx=10, pady=12)
            ctk.CTkLabel(empty, text="Nenhum bug encontrado com esse termo.", font=("Segoe UI", 13, "bold"), text_color=TEXT_PRIMARY).pack(anchor="w", padx=14, pady=(12, 2))
            ctk.CTkLabel(empty, text="Tente palavras curtas como: sadie, tiroteio, erro 17, ffffffff, shader, stream, saint denis ou lml.", font=("Segoe UI", 11), text_color=TEXT_MUTED).pack(anchor="w", padx=14, pady=(0, 12))
            return

        for item in matches:
            c = ctk.CTkFrame(self._bug_scroll, fg_color=BG_ELEVATED, corner_radius=10, border_width=1, border_color="#26344F")
            c.pack(fill="x", padx=8, pady=5)
            top = ctk.CTkFrame(c, fg_color="transparent"); top.pack(fill="x", padx=14, pady=(10, 2))
            pill = ctk.CTkFrame(top, fg_color=item["color"], corner_radius=6)
            pill.pack(side="left", padx=(0, 8))
            ctk.CTkLabel(pill, text=item["tag"], font=("Segoe UI", 10, "bold"), text_color="#FFFFFF").pack(padx=7, pady=1)
            ctk.CTkLabel(top, text=item["title"], font=("Segoe UI", 13, "bold"), text_color="#F8FAFC").pack(side="left")

            ctk.CTkLabel(c, text=f"Causa: {item['cause']}", font=("Segoe UI", 11), text_color="#CBD5E1", wraplength=670, justify="left").pack(anchor="w", padx=14, pady=(2, 2))
            ctk.CTkLabel(c, text=f"Ajustes: {item['steps']}", font=("Segoe UI", 11), text_color="#94A3B8", wraplength=670, justify="left").pack(anchor="w", padx=14, pady=(0, 8))

            ab = ctk.CTkFrame(c, fg_color="transparent"); ab.pack(fill="x", padx=14, pady=(0, 10))
            for btxt, bcol, bcmd in item["actions"]:
                ctk.CTkButton(ab, text=btxt, height=28, corner_radius=8, fg_color=bcol, font=("Segoe UI", 11, "bold"), command=bcmd).pack(side="left", padx=(0, 8))

    def _run_sadie_fix(self):
        if is_process_running("RDR2.exe"): messagebox.showwarning(APP_NAME, "Feche o RDR2 primeiro!"); return
        g, q = Path(self.game_dir), Path(self.quarantine_dir); q.mkdir(parents=True, exist_ok=True)
        moved = []
        for t in ("version.dll", "vfs.asi"):
            if (g / t).exists():
                if (q / t).exists(): (q / t).unlink()
                shutil.move(str(g / t), str(q / t)); moved.append(t)
        clean_shaders()
        messagebox.showinfo(APP_NAME, f"Reparo Sadie ativado! Movidos: {', '.join(moved) or 'nenhum'}.")
        self.refresh_doutor()

    def _restore_sadie_fix(self):
        if is_process_running("RDR2.exe"): messagebox.showwarning(APP_NAME, "Feche o RDR2 primeiro!"); return
        g, q = Path(self.game_dir), Path(self.quarantine_dir); rest = []
        for t in ("version.dll", "vfs.asi"):
            if (q / t).exists(): shutil.move(str(q / t), str(g / t)); rest.append(t)
        messagebox.showinfo(APP_NAME, f"Restaurados: {', '.join(rest) or 'nenhum'}.")
        self.refresh_doutor()

    def refresh_doutor(self):
        for w in self.scroll_doutor.winfo_children(): w.destroy()
        colors = {"ERR": ACCENT_RED, "WARN": ACCENT_AMBER, "INFO": "#38BDF8", "OK": ACCENT_EMERALD}
        for item in analyze_system(self.game_dir, self.quarantine_dir):
            c = ctk.CTkFrame(self.scroll_doutor, fg_color=BG_ELEVATED, corner_radius=8); c.pack(fill="x", padx=6, pady=3)
            ctk.CTkLabel(c, text=item["title"], font=("Segoe UI", 12, "bold"), text_color=colors.get(item["level"], "#FFF")).pack(anchor="w", padx=12, pady=(6, 1))
            ctk.CTkLabel(c, text=item["detail"], font=("Segoe UI", 11), wraplength=680, justify="left").pack(anchor="w", padx=12, pady=(0, 6))
            if item["fix"]:
                k, t = item["fix"]
                if k == "clean_shaders": ctk.CTkButton(c, text="Limpar Shaders", height=26, fg_color="#0284C7", command=lambda: [clean_shaders(), self.refresh_doutor()]).pack(anchor="e", padx=12, pady=(0, 6))
                else: ctk.CTkButton(c, text="Quarentena", height=26, fg_color=ACCENT_RED, command=lambda p=t: [quarantine_path(p, self.quarantine_dir), self.refresh_doutor()]).pack(anchor="e", padx=12, pady=(0, 6))
        for w in self.scroll_quarantine.winfo_children(): w.destroy()
        for item in list_quarantine_items(self.quarantine_dir):
            c = ctk.CTkFrame(self.scroll_quarantine, fg_color=BG_ELEVATED, corner_radius=8); c.pack(fill="x", padx=6, pady=3)
            col = ACCENT_EMERALD if item["risk"] == "LOW" else (ACCENT_AMBER if item["risk"] == "MED" else ACCENT_RED)
            ctk.CTkLabel(c, text=f"[{item['risk']}] {item['name']} ({item['type']})", font=("Segoe UI", 12, "bold"), text_color=col).pack(side="left", padx=12, pady=6)
            ctk.CTkButton(c, text="Restaurar", width=90, height=28, fg_color="#2563EB", command=lambda p=item["path"]: [restore_quarantine_item(p, self.game_dir), self.refresh_doutor()]).pack(side="right", padx=10, pady=5)

    # ---------- MEMORIA ----------
    def _build_memoria(self):
        f = ctk.CTkScrollableFrame(self.content, fg_color="transparent"); self.frames["memoria"] = f
        ctk.CTkLabel(f, text="VRAM & Otimização", font=("Segoe UI", 24, "bold")).pack(anchor="w", pady=(0, 8))
        self.lbl_ram_box = ctk.CTkLabel(f, text="", font=("Segoe UI", 14, "bold"), text_color="#38BDF8"); self.lbl_ram_box.pack(anchor="w", pady=(0, 6))
        c1 = ctk.CTkFrame(f, fg_color=BG_CARD, corner_radius=12); c1.pack(fill="x", pady=6)
        self.lbl_sysxml = ctk.CTkLabel(c1, text="", font=("Segoe UI", 12, "bold"), text_color="#60A5FA"); self.lbl_sysxml.pack(anchor="w", padx=16, pady=(12, 8))
        rv = ctk.CTkFrame(c1, fg_color="transparent"); rv.pack(fill="x", padx=16, pady=(0, 14))
        for gb, desc in [(4, "4 GB"), (6, "6 GB (RTX 2060)"), (8, "8 GB"), (12, "12+ GB Ultra")]:
            ctk.CTkButton(rv, text=desc, height=34, fg_color=BG_ELEVATED, hover_color=ACCENT_RED, command=lambda v=gb: [apply_vram_profile(v), self.refresh_memoria()]).pack(side="left", padx=4)
        c2 = ctk.CTkFrame(f, fg_color=BG_CARD, corner_radius=12); c2.pack(fill="x", pady=6)
        ctk.CTkButton(c2, text="Aplicar Modo Tiroteio Liso (Isolar EnemyHealing/RealisticNPC)", height=38, fg_color=ACCENT_EMERALD, font=("Segoe UI", 12, "bold"), command=self._apply_smooth_shootout).pack(anchor="w", padx=16, pady=14)

    def refresh_memoria(self):
        tot, avail, load = get_ram_info(); self.lbl_ram_box.configure(text=f"RAM: {avail} GB livres / {tot} GB ({load}%)")
        info = read_system_xml_info(); self.lbl_sysxml.configure(text=f"system.xml: API = {info['api']} | Reflexos = {info['reflection']}")

    def _apply_smooth_shootout(self):
        g = Path(self.game_dir)
        for n in ("EnemyHealing.asi", "RealisticNPCBehavior.asi"):
            if (g / n).exists(): quarantine_path(str(g / n), self.quarantine_dir)
        messagebox.showinfo(APP_NAME, "Modo Tiroteio Liso aplicado!")

    # ---------- BLINDAGEM ----------
    def _build_blindagem(self):
        f = ctk.CTkScrollableFrame(self.content, fg_color="transparent"); self.frames["blindagem"] = f
        ctk.CTkLabel(f, text="Blindagem & Auto-Blindar (10s)", font=("Segoe UI", 24, "bold")).pack(anchor="w", pady=(0, 6))
        ce = ctk.CTkFrame(f, fg_color="#12251B", corner_radius=12, border_width=1, border_color="#10B981"); ce.pack(fill="x", pady=6)
        ctk.CTkLabel(ce, text="1. Clique em '1. Abrir Jogo Livre' (evita Erro 17).\n2. Entre no Modo Historia: 10 segundos após os scripts carregarem, o app blinda sozinho!\n3. OBS, Discord e navegador continuam online.", font=("Segoe UI", 13), text_color="#ECFDF5", justify="left").pack(anchor="w", padx=16, pady=12)
        ca = ctk.CTkFrame(f, fg_color=BG_CARD, corner_radius=12); ca.pack(fill="x", pady=6)
        self.lbl_shield_status = ctk.CTkLabel(ca, text="...", font=("Segoe UI", 15, "bold")); self.lbl_shield_status.pack(anchor="w", padx=16, pady=(12, 4))
        self.lbl_rdr2_status = ctk.CTkLabel(ca, text="", font=("Segoe UI", 12), text_color=TEXT_MUTED); self.lbl_rdr2_status.pack(anchor="w", padx=16, pady=(0, 10))
        rb = ctk.CTkFrame(ca, fg_color="transparent"); rb.pack(fill="x", padx=16, pady=(0, 12))
        ctk.CTkButton(rb, text="1. Abrir Jogo Livre", height=38, fg_color=ACCENT_AMBER, font=("Segoe UI", 12, "bold"), command=self._launch_free).pack(side="left", padx=(0, 12))
        ctk.CTkButton(rb, text="2. Ativar Agora", height=38, fg_color=ACCENT_RED, font=("Segoe UI", 12, "bold"), command=self._shield_on).pack(side="left", padx=4)
        ctk.CTkButton(rb, text="3. Desativar + Destravar", height=38, fg_color=ACCENT_EMERALD, font=("Segoe UI", 12, "bold"), command=self._shield_off).pack(side="left", padx=4)
        ctk.CTkSwitch(ca, text="Auto-Blindar 10s após entrar no Modo História", variable=self.auto_arm_on_map, command=self._persist_cfg).pack(anchor="w", padx=16, pady=4)
        ctk.CTkSwitch(ca, text="Auto-Desativar ao fechar o RDR2.exe", variable=self.auto_off_on_close, command=self._persist_cfg).pack(anchor="w", padx=16, pady=(4, 14))

    def refresh_blindagem(self):
        def worker():
            d = get_shield_details()
            a = bool(d.get("RDR2"))
            r = is_process_running("RDR2.exe")
            det = f"RDR2: {'ON' if d.get('RDR2') else 'OFF'}  •  Launcher: {'ON' if d.get('Launcher') else 'OFF'}  •  Social: {'ON' if d.get('Social') else 'OFF'}"
            def ui():
                try:
                    self.lbl_shield_status.configure(
                        text="● BLINDAGEM ATIVA" if a else "● INTERNET LIVRE",
                        text_color=ACCENT_RED if a else ACCENT_EMERALD
                    )
                    self.lbl_rdr2_status.configure(text=f"RDR2.exe: {'ABERTO' if r else 'FECHADO'}   |   {det}")
                except Exception:
                    pass
            self.after(0, ui)
        threading.Thread(target=worker, daemon=True).start()

    def _shield_on(self):
        if not is_admin(): messagebox.showwarning(APP_NAME, "Libere o Firewall (UAC) no rodapé."); return
        if getattr(self, "_shield_busy", False): return
        self._shield_busy = True
        self.auto_armed_this_run = True
        def worker():
            try:
                enable_shield(self.game_dir)
            finally:
                self._shield_busy = False
                self.after(0, self.refresh_blindagem)
        threading.Thread(target=worker, daemon=True).start()

    def _shield_off(self):
        if not is_admin(): messagebox.showwarning(APP_NAME, "Libere o Firewall (UAC) no rodapé."); return
        if getattr(self, "_shield_busy", False): return
        self._shield_busy = True
        self.map_detected_at = None; self.auto_armed_this_run = True
        def worker():
            try:
                disable_shield(kill_launcher=True)
            finally:
                self._shield_busy = False
                self.after(0, self.refresh_blindagem)
        threading.Thread(target=worker, daemon=True).start()

    def _launch_free(self):
        if not is_admin(): messagebox.showwarning(APP_NAME, "Libere o Firewall (UAC) no rodapé."); return
        if getattr(self, "_shield_busy", False): return
        self._shield_busy = True
        self.map_detected_at = None; self.auto_armed_this_run = False
        def worker():
            try:
                open_launcher_free()
            finally:
                self._shield_busy = False
                self.after(0, self.refresh_blindagem)
        threading.Thread(target=worker, daemon=True).start()

    # ---------- DICAS ----------
    def _build_dicas(self):
        f = ctk.CTkFrame(self.content, fg_color="transparent"); self.frames["dicas"] = f
        ctk.CTkLabel(f, text="Calibrador de Tempo & Teclas", font=("Segoe UI", 24, "bold")).pack(anchor="w", pady=(0, 8))
        c = ctk.CTkFrame(f, fg_color=BG_CARD, corner_radius=12); c.pack(fill="x", pady=6)
        self.lbl_day = ctk.CTkLabel(c, text="Dia: 10.0s"); self.lbl_day.pack(anchor="w", padx=16, pady=(10, 0))
        self.sl_day = ctk.CTkSlider(c, from_=2, to=20, number_of_steps=18, command=lambda v: self.lbl_day.configure(text=f"Dia: {v:.1f}s")); self.sl_day.pack(fill="x", padx=16, pady=4)
        self.lbl_night = ctk.CTkLabel(c, text="Noite: 3.0s"); self.lbl_night.pack(anchor="w", padx=16)
        self.sl_night = ctk.CTkSlider(c, from_=1, to=15, number_of_steps=14, command=lambda v: self.lbl_night.configure(text=f"Noite: {v:.1f}s")); self.sl_night.pack(fill="x", padx=16, pady=4)
        ctk.CTkButton(c, text="Salvar Horários", height=32, fg_color="#2563EB", command=lambda: [write_longer_days(self.game_dir, self.sl_day.get(), self.sl_night.get()), messagebox.showinfo(APP_NAME, "Salvo!")]).pack(anchor="w", padx=16, pady=(4, 10))
        self.scroll_tips = ctk.CTkScrollableFrame(f, fg_color=BG_CARD, corner_radius=12); self.scroll_tips.pack(fill="both", expand=True, pady=(6, 0))

    def refresh_dicas(self):
        ld = read_longer_days(self.game_dir)
        if ld:
            self.sl_day.set(ld["day_time"]); self.sl_night.set(ld["night_time"])
            self.lbl_day.configure(text=f"Dia: {ld['day_time']:.1f}s"); self.lbl_night.configure(text=f"Noite: {ld['night_time']:.1f}s")
        for w in self.scroll_tips.winfo_children(): w.destroy()
        for n in get_active_mods(self.game_dir)[0]:
            if n in MOD_TIPS:
                t, k, d = MOD_TIPS[n]
                card = ctk.CTkFrame(self.scroll_tips, fg_color=BG_ELEVATED, corner_radius=8); card.pack(fill="x", padx=6, pady=3)
                ctk.CTkLabel(card, text=f"{t} ({n}) • Tecla: {k}", font=("Segoe UI", 12, "bold"), text_color=ACCENT_AMBER).pack(anchor="w", padx=12, pady=(6, 1))
                ctk.CTkLabel(card, text=d, font=("Segoe UI", 11)).pack(anchor="w", padx=12, pady=(0, 6))

    # ---------- LIVEPIX MODAL (SEM TELEFONE EXPOSTO!) ----------
    def _open_pix_modal(self):
        m = ctk.CTkToplevel(self); m.title("Apoiar o Projeto"); m.geometry("500x480"); m.resizable(False, False); m.configure(fg_color="#0D1117"); m.grab_set()
        lp = DONATE_CONFIG["livepix_url"]
        ctk.CTkLabel(m, text="💚 Apoie o RDR2 Mod Studio (LivePix Oficial)", font=("Segoe UI", 16, "bold"), text_color=ACCENT_EMERALD).pack(pady=(20, 4))
        ctk.CTkLabel(m, text="Aponte a câmera do celular para apoiar com Pix e enviar alerta na live:", font=("Segoe UI", 12), text_color=TEXT_MUTED).pack(pady=(0, 10))
        cp = ctk.CTkFrame(m, fg_color="#161B22", corner_radius=12); cp.pack(fill="x", padx=28, pady=4)
        lq = ctk.CTkLabel(cp, text="Carregando QR Code..."); lq.pack(pady=(14, 10))
        def load_qr():
            try:
                url = f"https://api.qrserver.com/v1/create-qr-code/?size=160x160&margin=4&data={urllib.parse.quote(lp, safe='')}"
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=5) as r:
                    img = Image.open(io.BytesIO(r.read())); ci = ctk.CTkImage(light_image=img, dark_image=img, size=(160, 160))
                    self.after(0, lambda: [lq.configure(image=ci, text=""), setattr(lq, "_img", ci)])
            except Exception: self.after(0, lambda: lq.configure(text="[Use o botão abaixo]"))
        threading.Thread(target=load_qr, daemon=True).start()
        ctk.CTkButton(cp, text="⚡ Abrir LivePix (livepix.gg/donrovigo)", height=38, fg_color="#2563EB", font=("Segoe UI", 12, "bold"), command=lambda: webbrowser.open(lp)).pack(fill="x", padx=18, pady=(0, 8))
        ctk.CTkButton(cp, text="📋 Copiar Link", height=32, fg_color=ACCENT_EMERALD, font=("Segoe UI", 11, "bold"), command=lambda: [self.clipboard_clear(), self.clipboard_append(lp), messagebox.showinfo(APP_NAME, "Link copiado!")]).pack(fill="x", padx=18, pady=(0, 14))
        ctk.CTkButton(m, text="Fechar", width=100, height=30, fg_color="transparent", command=m.destroy).pack(pady=8)

    # ---------- AUTO-UPDATE IN-APP ----------
    def _check_app_update(self, silent=True):
        def on_res(has_upd, tag, url, notes, a_name, a_url, a_size):
            if has_upd:
                self.latest_update_info = {"tag": tag, "url": url, "notes": notes, "asset_name": a_name, "asset_url": a_url, "asset_size": a_size}
                self.after(0, lambda t=tag: self._show_update_banner(t, auto_open=True))
            elif not silent:
                self.after(0, lambda: messagebox.showinfo(APP_NAME, f"Você já está na versão mais recente ({APP_VERSION})!"))
        check_for_updates(on_res)

    def _show_update_banner(self, tag, auto_open=False):
        self.lbl_upd.configure(text=f"🚀 Atualização disponível: {tag} (você está na {APP_VERSION})")
        self.update_banner.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        if hasattr(self, "btn_upd_footer"):
            self.btn_upd_footer.configure(text=f"🚀 Atualizar p/ {tag}!", fg_color=ACCENT_EMERALD)
        if self.tray_icon:
            try: self.tray_icon.notify(f"Nova versão {tag} disponível! Clique para atualizar.", APP_NAME)
            except Exception: pass
        if auto_open and not getattr(self, "_auto_prompted_upd", False):
            self._auto_prompted_upd = True
            self.after(300, self._open_update_modal)

    def _open_update_modal(self):
        info = self.latest_update_info
        if not info: return
        m = ctk.CTkToplevel(self); m.title(f"Atualizar para {info['tag']}"); m.geometry("520x380"); m.resizable(False, False); m.configure(fg_color="#0D1117"); m.grab_set()
        ctk.CTkLabel(m, text=f"Nova versão: {info['tag']}", font=("Segoe UI", 18, "bold"), text_color="#38BDF8").pack(pady=(16, 6))
        tb = ctk.CTkTextbox(m, height=160, font=("Segoe UI", 12), fg_color="#161B22"); tb.pack(fill="x", padx=20, pady=6)
        tb.insert("1.0", info["notes"] or "Melhorias e correcoes."); tb.configure(state="disabled")
        pb = ctk.CTkProgressBar(m, height=10); pb.set(0); pb.pack(fill="x", padx=20, pady=(8, 4))
        ls = ctk.CTkLabel(m, text="Pronto para baixar e atualizar automaticamente (cria backup p/ Rollback).", font=("Segoe UI", 11), text_color=TEXT_MUTED); ls.pack()
        def start_dl():
            if not info["asset_url"]:
                open_release_page(info["url"]); m.destroy(); return
            btn_go.configure(state="disabled")
            def worker():
                try:
                    self.after(0, lambda: ls.configure(text=f"Baixando {info['asset_name']}..."))
                    dest = download_update_asset(info["asset_url"], info["asset_name"], progress_cb=lambda p: self.after(0, lambda v=p: [pb.set(v), ls.configure(text=f"Baixando... {v*100:.0f}%")]))
                    self.after(0, lambda: ls.configure(text="Iniciando instalador automático..."))
                    launch_update_installer(dest)
                    self.after(600, self._quit_all)
                except Exception as e:
                    self.after(0, lambda: [ls.configure(text=f"Erro: {e}"), btn_go.configure(state="normal")])
            threading.Thread(target=worker, daemon=True).start()
        btn_go = ctk.CTkButton(m, text="⬇ Baixar e Atualizar Agora", height=38, fg_color=ACCENT_EMERALD, font=("Segoe UI", 12, "bold"), command=start_dl)
        btn_go.pack(pady=12)

    def _do_rollback(self):
        ok, msg = restore_rollback_build()
        messagebox.showinfo(APP_NAME, msg)

    # ---------- TRAY & MONITOR (AUTO-BLINDAR 10S + HANDOFF NXM://) ----------
    def _setup_window_tray_behavior(self):
        self._ensure_tray_icon()
        self.protocol("WM_DELETE_WINDOW", self._on_close_btn)
        self.bind("<Unmap>", self._on_unmap)

    def _ensure_tray_icon(self):
        if not HAS_TRAY or self.tray_icon is not None: return
        col = (220, 38, 38) if is_shield_active() else (34, 197, 94)
        menu = pystray.Menu(
            pystray.MenuItem("Abrir RDR2 Mod Studio", lambda: self.after(0, self.restore_from_tray), default=True),
            pystray.MenuItem("Ativar Blindagem", lambda: self.after(0, self._shield_on)),
            pystray.MenuItem("Desativar Blindagem", lambda: self.after(0, self._shield_off)),
            pystray.MenuItem("Sair", lambda: self.after(0, self._tray_exit_confirm)),
        )
        self.tray_icon = pystray.Icon("RDR2ModStudio", make_tray_icon(col), APP_NAME, menu)
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def _tray_exit_confirm(self):
        if is_admin() and is_shield_active():
            if messagebox.askyesno(APP_NAME, "A Blindagem ainda está ATIVA.\nDeseja desativá-la antes de sair para não travar o Launcher na próxima vez?"):
                disable_shield(kill_launcher=True)
        self._quit_all()

    def _on_close_btn(self):
        if HAS_TRAY: self.minimize_to_tray()
        else: self._quit_all()

    def _on_unmap(self, event):
        if not HAS_TRAY or self._restoring: return
        if event.widget is self: self.after(60, self._check_hide_if_iconic)

    def _check_hide_if_iconic(self):
        try:
            if self.state() == "iconic" and not self._restoring: self.minimize_to_tray()
        except Exception: pass

    def minimize_to_tray(self):
        if not HAS_TRAY: return
        self._ensure_tray_icon(); self.withdraw()
        if not self._tray_notified:
            self._tray_notified = True
            try: self.tray_icon.notify("Continuo ativo aqui perto do relógio! Clique com o botão direito > Sair para fechar.", APP_NAME)
            except Exception: pass

    def restore_from_tray(self):
        self._restoring = True; self.deiconify(); self.state("normal"); self.lift(); self.focus_force()
        self.after(300, lambda: setattr(self, "_restoring", False))

    def _ask_admin(self):
        if not is_admin():
            if self.tray_icon:
                try: self.tray_icon.stop()
                except Exception: pass
            global _MUTEX_HANDLE
            if _MUTEX_HANDLE: ctypes.windll.kernel32.CloseHandle(_MUTEX_HANDLE); _MUTEX_HANDLE = None
            restart_as_admin(os.path.abspath(__file__)); self.destroy()

    def _start_monitor(self):
        # Checa links nxm:// encaminhados por clique no navegador
        pend = get_data_dir() / "pending_nxm.txt"
        if pend.exists():
            try:
                urls = [u.strip() for u in pend.read_text(encoding="utf-8").splitlines() if u.strip()]
                pend.unlink()
                for url in urls:
                    if url.lower().startswith("nxm://"): self._handle_nxm(url)
            except Exception: pass

        auto_arm = self.auto_arm_on_map.get()
        auto_off = self.auto_off_on_close.get()
        adm = is_admin()
        game_dir = self.game_dir

        if not getattr(self, "_mon_busy", False):
            self._mon_busy = True
            def worker():
                try:
                    running = is_process_running("RDR2.exe")
                    shield_on = is_shield_active()
                    if running:
                        if not self.was_rdr2_open:
                            self.was_rdr2_open = True; self.rdr2_seen_at = time.time() - 8.0
                            self.map_detected_at = None; self.auto_armed_this_run = shield_on
                        if auto_arm and adm and (not self.auto_armed_this_run) and (not shield_on):
                            lp = Path(game_dir) / "ScriptHookRDR2.log"
                            if lp.exists() and lp.stat().st_mtime >= self.rdr2_seen_at:
                                if "[SCRIPTS] Starting" in lp.read_text(encoding="utf-8", errors="ignore"):
                                    if self.map_detected_at is None:
                                        self.map_detected_at = time.time()
                                    elapsed = time.time() - self.map_detected_at
                                    if elapsed < 10:
                                        rem = max(1, int(round(10 - elapsed)))
                                        self.after(0, lambda rm=rem: self.lbl_rdr2_status.configure(text=f"RDR2.exe: ABERTO  •  Scripts detectados! Auto-blindando em {rm}s..."))
                                    else:
                                        self.auto_armed_this_run = True
                                        shield_on = enable_shield(game_dir)
                                        try: winsound.MessageBeep(winsound.MB_ICONASTERISK)
                                        except Exception: pass
                                        if self.tray_icon:
                                            try: self.tray_icon.notify("Blindagem ATIVADA automaticamente (10s no mapa)!", APP_NAME)
                                            except Exception: pass
                    else:
                        if self.was_rdr2_open:
                            self.was_rdr2_open = False; self.map_detected_at = None; self.auto_armed_this_run = False
                            if auto_off and adm and shield_on:
                                disable_shield(kill_launcher=True)
                                shield_on = False
                                if self.tray_icon:
                                    try: self.tray_icon.notify("RDR2 fechado! Blindagem desativada automaticamente.", APP_NAME)
                                    except Exception: pass
                    if self.tray_icon and getattr(self, "_last_tray_shield", None) != shield_on:
                        self._last_tray_shield = shield_on
                        self.tray_icon.icon = make_tray_icon((220, 38, 38) if shield_on else (34, 197, 94))
                finally:
                    self._mon_busy = False
            threading.Thread(target=worker, daemon=True).start()

        self.after(2500, self._start_monitor)

    def _quit_all(self):
        if self.tray_icon:
            try: self.tray_icon.stop()
            except Exception: pass
            self.tray_icon = None
        global _MUTEX_HANDLE
        if _MUTEX_HANDLE:
            try: ctypes.windll.kernel32.CloseHandle(_MUTEX_HANDLE)
            except Exception: pass
            _MUTEX_HANDLE = None
        self.destroy()

if __name__ == "__main__":
    app = RDR2ModStudioApp()
    app.mainloop()

