"""
Motor de Afiliados e Recomendacao de Upgrades para RDR2 ModStudio
Compara o MESMO modelo/marca entre Amazon, Shopee e Mercado Livre na VM do Achadons
e devolve APENAS 1 link vencedor: A LOJA MAIS BARATA.
ZERO chaves/tokens embutidos neste arquivo.
"""
import json
import subprocess
import threading
import urllib.parse
import urllib.request
import webbrowser
from typing import Callable, Dict, Optional

DEALS_API_BASE = "http://35.208.21.216:8092"
AMAZON_TAG = "rdr2modstudioapp-20"
ML_MATT_TOOL = "24752325"
ML_MATT_WORD = "telegram"

AFFILIATE_LINKS = {
    "ram": {
        "title": "Kingston Fury Beast 32GB (2x16GB) DDR4 3200MHz",
        "desc": "Elimina travamentos em cidades densas (Saint Denis) com mods de populacao e texturas.",
        "amazon": f"https://www.amazon.com.br/s?k=kingston+fury+beast+32gb+ddr4+3200mhz&tag={AMAZON_TAG}",
        "shopee": "https://shopee.com.br/search?keyword=kingston+fury+beast+32gb+ddr4+3200mhz",
        "mercadolivre": f"https://lista.mercadolivre.com.br/kingston-fury-beast-32gb-ddr4-3200mhz?matt_tool={ML_MATT_TOOL}&matt_word={ML_MATT_WORD}",
    },
    "gpu": {
        "title": "NVIDIA GeForce RTX 4060 8GB (PCYes)",
        "desc": "Mais VRAM e DLSS para modpacks pesados e texturas 2K a 60+ FPS.",
        "amazon": f"https://www.amazon.com.br/s?k=placa+de+video+pcyes+rtx+4060+8gb&tag={AMAZON_TAG}",
        "shopee": "https://shopee.com.br/search?keyword=placa+de+video+pcyes+rtx+4060+8gb",
        "mercadolivre": f"https://lista.mercadolivre.com.br/placa-de-video-pcyes-rtx-4060-8gb?matt_tool={ML_MATT_TOOL}&matt_word={ML_MATT_WORD}",
    },
    "gpu_amd": {
        "title": "AMD Radeon RX 7600 8GB Challenger OC (ASRock)",
        "desc": "Alternativa AMD com otimo custo-beneficio em 1080p/1440p no RDR2.",
        "amazon": f"https://www.amazon.com.br/s?k=placa+de+video+asrock+rx+7600+challenger+8gb&tag={AMAZON_TAG}",
        "shopee": "https://shopee.com.br/search?keyword=placa+de+video+asrock+rx+7600+challenger+8gb",
        "mercadolivre": f"https://lista.mercadolivre.com.br/placa-de-video-asrock-rx-7600-challenger-8gb?matt_tool={ML_MATT_TOOL}&matt_word={ML_MATT_WORD}",
    },
    "ssd": {
        "title": "SSD Kingston NV3 1TB M.2 2280 NVMe PCIe 4.0",
        "desc": "Carregamento instantaneo do jogo e elimina texturas piscando (pop-in).",
        "amazon": f"https://www.amazon.com.br/s?k=ssd+kingston+nv3+1tb+m2+nvme&tag={AMAZON_TAG}",
        "shopee": "https://shopee.com.br/search?keyword=ssd+kingston+nv3+1tb+m2+nvme",
        "mercadolivre": f"https://lista.mercadolivre.com.br/ssd-kingston-nv3-1tb-m2-nvme?matt_tool={ML_MATT_TOOL}&matt_word={ML_MATT_WORD}",
    },
}

_LOCAL_CACHE: Dict[str, Dict] = {}
_CREATE_NO_WINDOW = 0x08000000


def _copy_to_clipboard(text: str) -> None:
    try:
        subprocess.run(
            ["clip"],
            input=text.encode("utf-16-le"),
            check=False,
            creationflags=_CREATE_NO_WINDOW,
            timeout=2,
        )
    except Exception:
        pass


def fetch_best_deal(category: str, store: str = "", timeout: float = 12.0) -> Dict:
    cat = (category or "").strip().lower()
    st = (store or "").strip().lower()
    fb_store = st if st in ("amazon", "shopee", "mercadolivre") else "amazon"
    fallback_url = AFFILIATE_LINKS.get(cat, {}).get(fb_store, "")
    fallback_resp = {
        "ok": bool(fallback_url),
        "cat": cat,
        "store": fb_store,
        "title": AFFILIATE_LINKS.get(cat, {}).get("title", ""),
        "price": 0.0,
        "url": fallback_url,
        "source": "local_fallback",
        "exact": False,
    }
    if not cat:
        return fallback_resp

    cache_key = f"{cat}:{st or 'best'}"
    try:
        if st in ("amazon", "shopee", "mercadolivre"):
            qs = urllib.parse.urlencode({"cat": cat, "store": st})
            url_api = f"{DEALS_API_BASE}/deal?{qs}"
        else:
            qs = urllib.parse.urlencode({"cat": cat})
            url_api = f"{DEALS_API_BASE}/best?{qs}"
        req = urllib.request.Request(url_api, method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        if isinstance(data, dict) and data.get("ok") and data.get("url"):
            _LOCAL_CACHE[cache_key] = data
            return data
    except Exception:
        if cache_key in _LOCAL_CACHE:
            return _LOCAL_CACHE[cache_key]
    return fallback_resp


def open_hardware_deal(
    category: str,
    store: str = "",
    on_done: Optional[Callable[[Dict], None]] = None,
    copy_link: bool = True,
) -> None:
    """Busca o menor preco do mesmo modelo entre as 3 lojas, copia o link e abre no navegador."""
    def _worker() -> None:
        deal = fetch_best_deal(category, store)
        url = str(deal.get("url") or "").strip()
        if url:
            if copy_link:
                _copy_to_clipboard(url)
            webbrowser.open(url)
        if on_done:
            try:
                on_done(deal)
            except Exception:
                pass

    threading.Thread(target=_worker, daemon=True).start()