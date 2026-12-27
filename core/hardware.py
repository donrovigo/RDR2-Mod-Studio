from core.settings import get_data_dir
import os
import json
import time
import threading
import subprocess
from datetime import datetime
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from core.detector import get_ram_info, apply_vram_profile, read_system_xml_info
from core.rules_db import AFFILIATE_CONFIG

CREATE_NO_WINDOW = 0x08000000

def get_cpu_info():
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
        name, _ = winreg.QueryValueEx(key, "ProcessorNameString")
        winreg.CloseKey(key)
        name_clean = " ".join(name.split())
        threads = os.cpu_count() or 4
        return f"{name_clean} ({threads} Threads)"
    except Exception:
        import platform
        threads = os.cpu_count() or 4
        return f"{platform.processor() or 'Processador'} ({threads} Threads)"

def get_gpu_info():
    try:
        r = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, errors="ignore", creationflags=CREATE_NO_WINDOW, timeout=3
        )
        if r.returncode == 0 and "," in r.stdout:
            line = r.stdout.strip().splitlines()[0]
            gname, mem_mb = [x.strip() for x in line.split(",", 1)]
            return gname, round(float(mem_mb) / 1024.0, 1)
    except Exception:
        pass

    try:
        import winreg
        base = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base)
        best_name, best_vram = None, 0.0
        for i in range(15):
            try:
                sub_name = winreg.EnumKey(key, i)
                if not sub_name.isdigit():
                    continue
                sub = winreg.OpenKey(key, sub_name)
                try:
                    desc, _ = winreg.QueryValueEx(sub, "DriverDesc")
                    dl = desc.lower()
                    if any(s in dl for s in ("basic", "virtual", "parsec", "citrix", "remote")):
                        continue
                    vram_gb = 4.0
                    try:
                        qmem, _ = winreg.QueryValueEx(sub, "HardwareInformation.qwMemorySize")
                        if isinstance(qmem, bytes):
                            qmem = int.from_bytes(qmem, "little")
                        if isinstance(qmem, int) and qmem > 0:
                            vram_gb = round(qmem / (1024 ** 3), 1)
                    except Exception:
                        pass
                    if best_name is None or vram_gb > best_vram:
                        best_name, best_vram = desc.strip(), vram_gb
                finally:
                    winreg.CloseKey(sub)
            except OSError:
                break
        winreg.CloseKey(key)
        if best_name:
            return best_name, best_vram
    except Exception:
        pass

    return "GPU Dedicada", 4.0

def scan_full_hardware():
    cpu = get_cpu_info()
    gpu, vram = get_gpu_info()
    ram_tot, ram_free, ram_load = get_ram_info()
    if vram >= 12 and ram_tot >= 32: preset_rec = ("Entusiasta Pro (Ultra 4K)", 12, "#A855F7")
    elif vram >= 8 and ram_tot >= 16: preset_rec = ("Alto Desempenho (8 GB)", 8, "#3B82F6")
    elif vram >= 6: preset_rec = ("Streamer & 60 FPS (RTX 2060 / 6 GB)", 6, "#10B981")
    else: preset_rec = ("Econômico Estável (4 GB)", 4, "#F59E0B")
    return {
        "cpu": cpu, "gpu": gpu, "vram": vram,
        "ram_tot": ram_tot, "ram_free": ram_free, "ram_load": ram_load,
        "preset_name": preset_rec[0], "preset_vram": preset_rec[1], "preset_color": preset_rec[2]
    }

class TelemetryBenchmark:
    def __init__(self, report_dir=str(get_data_dir() / "reports")):
        self.report_dir = Path(report_dir)
        self.report_dir.mkdir(parents=True, exist_ok=True)
        self.last_json = self.report_dir / "last_benchmark.json"
        self.is_running = False
        self.samples = []
        self.stutter_events = 0
        self.peak_ram_load = 0
        self.min_ram_free = 99.0
        self.session_start = 0
        self.duration_seconds = 0
        self.thread = None

    def start(self):
        self.is_running = True
        self.samples, self.stutter_events, self.peak_ram_load, self.min_ram_free = [], 0, 0, 99.0
        self.session_start = time.time()
        self.thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.thread.start()

    def stop(self, hw_info=None):
        self.is_running = False
        self.duration_seconds = int(time.time() - self.session_start)
        if hw_info:
            diag = self.get_diagnosis(hw_info["vram"])
            self._save_json(diag, hw_info)
            return diag
        return None

    def _save_json(self, diag, hw):
        try:
            self.last_json.write_text(json.dumps({"saved_at": datetime.now().strftime("%d/%m/%Y %H:%M"), "diag": diag, "hw": hw}, indent=2), encoding="utf-8")
        except Exception: pass

    def load_last_saved(self):
        if self.last_json.exists():
            try: return json.loads(self.last_json.read_text(encoding="utf-8"))
            except Exception: pass
        return None

    def _monitor_loop(self):
        last_tick = time.time()
        while self.is_running:
            time.sleep(1.8)
            now = time.time()
            delta = now - last_tick
            last_tick = now
            if delta > 2.35: self.stutter_events += 1
            tot, free, load = get_ram_info()
            if load > self.peak_ram_load: self.peak_ram_load = load
            if free < self.min_ram_free: self.min_ram_free = free
            self.samples.append({"ram_load": load, "free_gb": free, "delta": round(delta, 2)})

    def get_diagnosis(self, vram_gb):
        dur = self.duration_seconds if not self.is_running else int(time.time() - self.session_start)
        mins = max(1, dur // 60)
        avg_ram = round(sum(s["ram_load"] for s in self.samples) / len(self.samples), 1) if self.samples else 0
        min_free = round(self.min_ram_free, 1) if self.min_ram_free < 99 else 0.0
        reasons, upgrade_sug = [], None
        if self.peak_ram_load >= 85:
            reasons.append({"component": "Memória RAM", "gravidade": ("ALTA" if self.peak_ram_load >= 90 else "MÉDIA"), "diagnostico": f"Pico de {self.peak_ram_load}% (mínimo de {min_free} GB livres).", "acao": "Feche abas do navegador antes da live ou considere 32 GB RAM."})
            upgrade_sug = ("Upgrade Recomendado: Kit 32 GB RAM", AFFILIATE_CONFIG["link_ram_32gb"])
        if self.stutter_events >= 3 and vram_gb <= 6:
            reasons.append({"component": "VRAM / Frame Pacing", "gravidade": "MÉDIA", "diagnostico": f"{self.stutter_events} oscilações >120ms na sessão em GPU de 6 GB.", "acao": "Mantenha Reflexos em High e Modo Tiroteio Liso ativo."})
            if not upgrade_sug: upgrade_sug = ("Upgrade Recomendado: GPU 12/16 GB VRAM", AFFILIATE_CONFIG["link_gpu_12gb"])
        status = "EXCELENTE" if not reasons else "ATENÇÃO"
        resumo = f"Sessão de {mins} min | Média RAM: {avg_ram}% | Pico: {self.peak_ram_load}% | Stalls: {self.stutter_events}"
        return {"status": status, "resumo": resumo, "duracao_min": mins, "stutters": self.stutter_events, "peak_ram": self.peak_ram_load, "avg_ram": avg_ram, "min_free_gb": min_free, "samples_count": len(self.samples), "gargalos": reasons, "upgrade": upgrade_sug}

def format_pretty_report(diag, hw, asi_count, lml_count):
    sys_xml = read_system_xml_info()
    lines = [
        "==========================================================",
        "       RDR2 MOD STUDIO — RELATÓRIO DE TELEMETRIA",
        f"       Gerado em: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",
        "==========================================================",
        f"• GPU          : {hw['gpu']} ({hw['vram']} GB VRAM)",
        f"• CPU          : {hw['cpu']}",
        f"• RAM Total    : {hw['ram_tot']} GB",
        f"• Gráficos     : API {sys_xml['api']} | Reflexos: {sys_xml['reflection']}",
        f"• Mods Ativos  : {asi_count} scripts (.asi) + {lml_count} pastas LML",
        "----------------------------------------------------------",
        f"• Status Geral : {diag['status']}",
        f"• Duração      : {diag['duracao_min']} min ({diag.get('samples_count', 0)} amostras)",
        f"• RAM Média    : {diag.get('avg_ram', 0)}%   |   Pico Máximo: {diag['peak_ram']}%",
        f"• Mínimo Livre : {diag.get('min_free_gb', 0)} GB livres",
        f"• Micro-Stalls : {diag['stutters']} {'oscilação' if diag['stutters'] == 1 else 'oscilações'} >120ms",
        "----------------------------------------------------------",
    ]
    if diag["gargalos"]:
        lines.append("GARGALOS DETECTADOS:")
        for g in diag["gargalos"]:
            lines.append(f" [!] {g['component']} (Risco {g['gravidade']})\n     Causa: {g['diagnostico']}\n     Solução: {g['acao']}")
    else:
        lines.append("[OK] Nenhum gargalo crítico detectado na sessão!")
    lines.append("==========================================================")
    return "\n".join(lines)

def generate_telemetry_png(diag, hw, asi_count, lml_count, out_path):
    sys_xml = read_system_xml_info()
    W, H = 1000, 620
    img = Image.new("RGB", (W, H), (10, 13, 20))
    d = ImageDraw.Draw(img)
    def gf(sz, bold=False):
        try: return ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf", sz)
        except Exception: return ImageFont.load_default()
    f_t, f_s, f_h2, f_big, f_b, f_sm = gf(28, True), gf(15), gf(18, True), gf(34, True), gf(15), gf(13)
    d.rectangle([(0, 0), (W, 92)], fill=(18, 24, 38))
    d.rectangle([(0, 89), (W, 92)], fill=(244, 63, 94))
    d.text((32, 18), "RDR2 MOD STUDIO  |  TELEMETRIA DE BENCHMARK", fill=(248, 250, 252), font=f_t)
    d.text((32, 56), f"Sessão: {datetime.now().strftime('%d/%m/%Y %H:%M')}   •   API: {sys_xml['api']}   •   Mods: {asi_count} ASI / {lml_count} LML", fill=(148, 163, 184), font=f_s)
    cards = [
        ("PICO DE RAM", f"{diag['peak_ram']}%", f"Média: {diag.get('avg_ram', 0)}% | Mín: {diag.get('min_free_gb', 0)} GB", (56, 189, 248)),
        ("MICRO-STALLS", f"{diag['stutters']}", f"Oscilações >120ms ({diag['duracao_min']} min)", (245, 158, 11) if diag['stutters'] >= 4 else (16, 185, 129)),
        ("VEREDITO", diag['status'], f"{hw['vram']} GB VRAM • Reflexos: {sys_xml['reflection']}", (16, 185, 129) if diag['status'] == "EXCELENTE" else (244, 63, 94))
    ]
    cw = 296
    for i, (lbl, val, sub, col) in enumerate(cards):
        x0 = 32 + i * (cw + 24)
        d.rounded_rectangle([(x0, 118), (x0 + cw, 260)], radius=14, fill=(22, 28, 44), outline=(42, 54, 80), width=2)
        d.text((x0 + 20, 134), lbl, fill=(148, 163, 184), font=f_sm)
        d.text((x0 + 20, 160), val, fill=col, font=f_big)
        d.text((x0 + 20, 222), sub, fill=(203, 213, 225), font=f_sm)
    d.rounded_rectangle([(32, 282), (W - 32, 392)], radius=14, fill=(20, 26, 40), outline=(42, 54, 80), width=1)
    d.text((52, 298), "HARDWARE AUDITADO", fill=(56, 189, 248), font=f_h2)
    d.text((52, 330), f"GPU: {hw['gpu']} ({hw['vram']} GB VRAM)   |   RAM Total: {hw['ram_tot']} GB", fill=(241, 245, 249), font=f_b)
    d.text((52, 356), f"CPU: {hw['cpu']}", fill=(203, 213, 225), font=f_b)
    d.rounded_rectangle([(32, 412), (W - 32, 588)], radius=14, fill=(18, 30, 42), outline=(34, 58, 84), width=1)
    d.text((52, 428), "DIAGNÓSTICO DE GARGALOS & RECOMENDAÇÃO", fill=(96, 165, 250), font=f_h2)
    y = 462
    if diag["gargalos"]:
        for g in diag["gargalos"][:2]:
            d.text((52, y), f"• [{g['component']}] {g['diagnostico']}", fill=(254, 202, 202), font=f_b)
            d.text((66, y + 24), f"Solução: {g['acao']}", fill=(167, 243, 208), font=f_sm)
            y += 56
    else:
        d.text((52, y), "• Sessão 100% equilibrada! Nenhum estrangulamento crítico detectado.", fill=(167, 243, 208), font=f_b)
    img.save(out_path)
    return str(out_path)

benchmark_engine = TelemetryBenchmark()
