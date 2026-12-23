import math
from pathlib import Path
from PIL import Image, ImageDraw

def star_points(cx, cy, r_outer, r_inner, points=6, rotation_deg=-90):
    pts = []
    for i in range(points * 2):
        angle = math.radians(rotation_deg + i * (180 / points))
        r = r_outer if i % 2 == 0 else r_inner
        pts.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
    return pts

def create_pro_icon():
    S = 1024  # 4x supersampling para zero serrilhado
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Fundo Squircle arredondado
    pad = 44
    d.rounded_rectangle([pad, pad, S - pad, S - pad], radius=220, fill=(14, 17, 26, 255))

    # Brilho interno sutil em camadas
    d.rounded_rectangle([pad+12, pad+12, S-pad-12, S-pad-12], radius=208, fill=(22, 14, 24, 255), outline=(225, 29, 72, 220), width=16)
    d.rounded_rectangle([pad+38, pad+38, S-pad-38, S-pad-38], radius=186, fill=(17, 21, 32, 255), outline=(60, 28, 42, 180), width=6)

    # Anel circular central estilo badge gamer
    cx, cy = S // 2, S // 2
    d.ellipse([cx-300, cy-300, cx+300, cy+300], fill=(28, 16, 28, 255), outline=(245, 158, 11, 210), width=14)
    d.ellipse([cx-255, cy-255, cx+255, cy+255], fill=(16, 20, 31, 255), outline=(225, 29, 72, 130), width=6)

    # Estrela de Xerife / Faroeste geometrica 6 pontas (sem texto feio)
    outer_star = star_points(cx, cy, 225, 108, points=6, rotation_deg=-90)
    d.polygon(outer_star, fill=(245, 158, 11, 255), outline=(254, 240, 138, 255))

    inner_star = star_points(cx, cy, 165, 78, points=6, rotation_deg=-90)
    d.polygon(inner_star, fill=(190, 18, 60, 255))

    # Nucleo em diamante dourado
    core = star_points(cx, cy, 72, 40, points=4, rotation_deg=-90)
    d.polygon(core, fill=(251, 191, 36, 255), outline=(255, 255, 255, 230))

    # Pontas arredondadas da estrela de xerife (detalhe classico)
    for i in range(6):
        ang = math.radians(-90 + i * 60)
        px = cx + 225 * math.cos(ang)
        py = cy + 225 * math.sin(ang)
        d.ellipse([px-20, py-20, px+20, py+20], fill=(251, 191, 36, 255), outline=(255, 255, 255, 220), width=4)

    out_256 = img.resize((256, 256), Image.Resampling.LANCZOS)
    assets = Path(__file__).resolve().parent
    out_256.save(assets / "app_icon.png")
    out_256.save(assets / "app_icon.ico", format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])

if __name__ == "__main__":
    create_pro_icon()
