import json
import time
import hashlib
import urllib.parse
import urllib.request
from pathlib import Path
from core.rules_db import AFFILIATE_CONFIG

CONFIG_DIR = Path.home() / ".rdr2_mod_studio"
CONFIG_FILE = CONFIG_DIR / "affiliate_config.json"

def load_affiliate_settings():
    defaults = {
        "partner_tag": AFFILIATE_CONFIG.get("tag_amazon", "rdr2modstudioapp-20"),
        "credential_id": "",
        "credential_secret": "",
        "credential_version": "3.1",
        "shopee_app_id": "",
        "shopee_secret": "",
        "ml_client_id": AFFILIATE_CONFIG.get("ml_client_id", "5613716754298899"),
        "ml_matt_word": AFFILIATE_CONFIG.get("ml_matt_word", "rdr2modstudioapp"),
        "ml_matt_tool": AFFILIATE_CONFIG.get("ml_matt_tool", ""),
        "achadons_api_url": "",
    }
    try:
        if CONFIG_FILE.exists():
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            for k, v in data.items():
                if v is not None and v != "":
                    defaults[k] = v
    except Exception:
        pass
    return defaults

def save_affiliate_settings(settings: dict):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(settings, indent=2, ensure_ascii=False), encoding="utf-8")

def _is_valid_hardware_node(name: str, price: float, sales: int, keyword: str) -> bool:
    n = name.lower()
    kw = keyword.lower()

    banned_common = [
        "internacional", "china", "importado", "envio internacional", "global",
        "dissipador", "capa", "suporte", "cabo", "adaptador", "usado", "defeito",
        "caixa vazia", "cooler", "water", "fan", "notebook", "sodimm", "so-dimm", "ecc", "servidor"
    ]
    if any(b in n for b in banned_common):
        return False

    if "32gb" in kw or "2x16" in kw:
        # Bloqueia anuncios armadilha tipo "8gb 16gb 32gb" ou pentes de 8gb/4gb/ddr3
        if any(bad in n for bad in ["8gb", "8 gb", "4gb", "4 gb", "ddr3"]):
            return False
        if not any(ok in n for ok in ["32gb", "32 gb", "2x16", "2x 16"]):
            return False
        if "ddr5" in kw and "ddr5" not in n:
            return False
        if "ddr4" in kw and "ddr4" not in n:
            return False
        if price < 360.0 or sales < 1:
            return False
        return True

    if "4060" in kw or "rtx" in kw:
        if "4060" not in n:
            return False
        if "16gb" in kw and "16gb" not in n and "16 gb" not in n:
            return False
        if price < 2000.0 or sales < 1:
            return False
        return True

    return price >= 100.0 and sales >= 1

def _search_shopee_cheapest(keyword: str, app_id: str, secret: str):
    """Consulta Shopee Brasil ordenada por mais vendidos/relevancia e filtra apenas kits nacionais reais."""
    clean_kw = keyword.replace('"', "").strip()
    query = (
        f'{{ productOfferV2(keyword: "{clean_kw}", sortType: 2, page: 1, limit: 40) '
        f'{{ nodes {{ productName priceMin sales shopName shopType offerLink }} }} }}'
    )
    payload_str = json.dumps({"query": query}, separators=(",", ":"))
    ts = str(int(time.time()))
    factor = f"{app_id}{ts}{payload_str}{secret}"
    sig = hashlib.sha256(factor.encode("utf-8")).hexdigest()

    req = urllib.request.Request(
        "https://open-api.affiliate.shopee.com.br/graphql",
        data=payload_str.encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"SHA256 Credential={app_id}, Timestamp={ts}, Signature={sig}",
        },
    )
    with urllib.request.urlopen(req, timeout=8) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        nodes = data.get("data", {}).get("productOfferV2", {}).get("nodes", [])
        valid_offers = []
        for n in nodes:
            try:
                p = float(n.get("priceMin", 0))
                s = int(n.get("sales", 0))
            except Exception:
                continue
            name = n.get("productName", "")
            link = n.get("offerLink", "")
            if link and _is_valid_hardware_node(name, p, s, keyword):
                valid_offers.append((p, s, name, n.get("shopName", "Shopee"), link))

        if not valid_offers:
            return None
        valid_offers.sort(key=lambda x: x[0])  # Menor preco entre os kits validados!
        best_p, best_s, best_name, best_shop, best_link = valid_offers[0]
        return {
            "source": f"Shopee ({best_shop})",
            "title": best_name,
            "price": f"R$ {best_p:.2f}".replace(".", ","),
            "url": best_link,
        }

def build_mercadolivre_url(keyword: str, matt_word: str = "", matt_tool: str = "") -> str:
    slug = urllib.parse.quote(keyword.strip().replace(" ", "-"))
    # Busca por relevancia com preco minimo para evitar cabos e pentes de 8GB
    base = f"https://lista.mercadolivre.com.br/{slug}"
    params = []
    if matt_word:
        params.append(f"matt_word={urllib.parse.quote(matt_word.strip())}")
    if matt_tool:
        params.append(f"matt_tool={urllib.parse.quote(matt_tool.strip())}")
    return f"{base}?{'&'.join(params)}" if params else base

def find_cheapest_hardware_offer(keyword: str):
    cfg = load_affiliate_settings()
    tag = (cfg.get("partner_tag") or "rdr2modstudioapp-20").strip()
    q_enc = urllib.parse.quote_plus(keyword)
    amazon_url = f"https://www.amazon.com.br/s?k={q_enc}&tag={urllib.parse.quote(tag)}"
    ml_url = build_mercadolivre_url(keyword, cfg.get("ml_matt_word", ""), cfg.get("ml_matt_tool", ""))

    result = {
        "source": f"Amazon BR (Tag: {tag})",
        "title": keyword,
        "price": "Kit Oficial Recomendado",
        "url": amazon_url,
        "amazon_url": amazon_url,
        "ml_url": ml_url,
        "shopee_url": "",
        "shopee_title": "",
        "shopee_price": "",
    }

    # 1. Consulta Shopee Affiliate API separadamente (se configurada)
    s_id = (cfg.get("shopee_app_id") or "").strip()
    s_sec = (cfg.get("shopee_secret") or "").strip()
    if s_id and s_sec:
        try:
            sh = _search_shopee_cheapest(keyword, s_id, s_sec)
            if sh:
                result["shopee_url"] = sh["url"]
                result["shopee_title"] = sh["title"]
                result["shopee_price"] = sh["price"]
                result["shopee_source"] = sh["source"]
        except Exception:
            pass

    # 2. Consulta Bot do Achadons separadamente (se configurado)
    bot_url = (cfg.get("achadons_api_url") or "").strip()
    if bot_url:
        try:
            sep = "&" if "?" in bot_url else "?"
            full_url = f"{bot_url}{sep}q={q_enc}&tag={urllib.parse.quote(tag)}"
            req = urllib.request.Request(full_url, headers={"User-Agent": "RDR2ModStudio/1.3"})
            with urllib.request.urlopen(req, timeout=6) as resp:
                res = json.loads(resp.read().decode("utf-8"))
                if res.get("url"):
                    result["source"] = "Bot do Achadons"
                    result["title"] = res.get("title", keyword)
                    result["price"] = res.get("price", "Menor Preco")
                    result["url"] = res["url"]
        except Exception:
            pass

    return result
