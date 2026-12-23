"""
Motor de Afiliados e Recomendacao de Upgrades para RDR2
Lojas: Amazon, Shopee e Mercado Livre
"""
import webbrowser
import urllib.parse

# Suas credenciais e links de afiliados
AMAZON_TAG = "rdr2modstudioapp-20"

# Links padrao/curados que você pode trocar quando quiser
AFFILIATE_LINKS = {
    "ram": {
        "title": "Memória RAM 32GB (2x16GB) 3200MHz DDR4",
        "desc": "Elimina travamentos em cidades densas (Saint Denis) com mods de população e texturas.",
        "amazon": f"https://www.amazon.com.br/s?k=memoria+ram+32gb+ddr4+3200mhz&tag={AMAZON_TAG}",
        "shopee": "https://s.shopee.com.br/60SM5R7Bth",
        "mercadolivre": "https://lista.mercadolivre.com.br/memoria-ram-32gb-ddr4-3200mhz"
    },
    "gpu": {
        "title": "Placa de Vídeo GeForce RTX 4060 8GB / RX 7600",
        "desc": "Mais VRAM para carregar modpacks pesados de vestuário e texturas 2K/4K a 60+ FPS.",
        "amazon": f"https://www.amazon.com.br/s?k=rtx+4060+8gb&tag={AMAZON_TAG}",
        "shopee": "https://s.shopee.com.br/40hHiCYYj3",
        "mercadolivre": "https://lista.mercadolivre.com.br/rtx-4060-8gb"
    },
    "ssd": {
        "title": "SSD NVMe M.2 1TB PCIe 4.0 Kingston NV2",
        "desc": "Carregamento instantâneo do jogo e elimina texturas piscando (pop-in).",
        "amazon": f"https://www.amazon.com.br/s?k=ssd+nvme+1tb+kingston+nv2&tag={AMAZON_TAG}",
        "shopee": "https://s.shopee.com.br/1VzwkAcsK1",
        "mercadolivre": "https://lista.mercadolivre.com.br/ssd-nvme-1tb"
    }
}

def open_hardware_deal(category: str, store: str):
    cat_data = AFFILIATE_LINKS.get(category, {})
    url = cat_data.get(store)
    if url:
        webbrowser.open(url)
