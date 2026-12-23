import math
from PIL import Image, ImageDraw, ImageFont

def _lerp_color(c1, c2, t):
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
        255,
    )

def _speed_color(frac):
    # Ambar -> Esmeralda -> Ciano -> Roxo Neon
    stops = [
        (0.00, (245, 158, 11)),
        (0.35, (16, 185, 129)),
        (0.70, (6, 182, 212)),
        (1.00, (168, 85, 247)),
    ]
    for i in range(len(stops) - 1):
        t0, c0 = stops[i]
        t1, c1 = stops[i + 1]
        if frac <= t1:
            local = (frac - t0) / max(0.0001, (t1 - t0))
            return _lerp_color(c0, c1, local)
    return (168, 85, 247, 255)

def _load_font(size, bold=False):
    candidates = [
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
    ]
    for p in candidates:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            pass
    return ImageFont.load_default()

def render_speedometer(down_mbps: float, max_scale: float = 600.0, width: int = 520, height: int = 290) -> Image.Image:
    S = 3  # 3x supersampling -> anti-aliasing impecavel
    W, H = width * S, height * S
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    cx = W // 2
    cy = int(H * 0.64)
    radius = int(min(W, H) * 0.50)
    track_w = 24 * S

    start_deg = 155.0   # esquerda inferior (em coordenadas de tela PIL: 0 = direita, +90 = baixo)
    sweep_deg = 230.0   # varredura total ate +25 deg (direita inferior)

    # Fundo circular sutil dentro do arco
    inner_r = radius - 36 * S
    d.ellipse(
        [cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r],
        fill=(18, 23, 35, 220),
        outline=(38, 49, 71, 180),
        width=2 * S,
    )

    # Trilha base do velocimetro (cinza escuro suave)
    bbox = [cx - radius, cy - radius, cx + radius, cy + radius]
    d.arc(bbox, start=start_deg, end=start_deg + sweep_deg, fill=(32, 41, 58, 255), width=track_w)

    # Pontas arredondadas da trilha
    for deg in (start_deg, start_deg + sweep_deg):
        rad = math.radians(deg)
        px = cx + (radius - track_w / 2) * math.cos(rad)
        py = cy + (radius - track_w / 2) * math.sin(rad)
        r_cap = track_w / 2
        d.ellipse([px - r_cap, py - r_cap, px + r_cap, py + r_cap], fill=(32, 41, 58, 255))

    # Arco de progresso colorido suave em micro-segmentos
    clamped = max(0.0, min(max_scale, float(down_mbps)))
    frac = clamped / max_scale
    steps = max(1, int(frac * 110))
    if frac > 0.005:
        for i in range(steps):
            a0 = start_deg + (i / 110.0) * sweep_deg
            a1 = start_deg + ((i + 1.5) / 110.0) * sweep_deg
            col = _speed_color(i / 110.0)
            d.arc(bbox, start=a0, end=min(start_deg + sweep_deg, a1), fill=col, width=track_w)

        # Pontas arredondadas do arco ativo
        for t_end in (0.0, frac):
            ang = math.radians(start_deg + t_end * sweep_deg)
            px = cx + (radius - track_w / 2) * math.cos(ang)
            py = cy + (radius - track_w / 2) * math.sin(ang)
            r_cap = track_w / 2
            d.ellipse([px - r_cap, py - r_cap, px + r_cap, py + r_cap], fill=_speed_color(t_end))

    # Marcacoes radiais (ticks) e numeros limpos
    font_tick = _load_font(12 * S, bold=True)
    num_major = 6  # 0, 100, 200, 300, 400, 500, 600
    for i in range(num_major * 2 + 1):
        t = i / (num_major * 2)
        ang = math.radians(start_deg + t * sweep_deg)
        is_major = (i % 2 == 0)
        r_out = radius - track_w - 8 * S
        r_in = r_out - (14 * S if is_major else 7 * S)
        x0, y0 = cx + r_out * math.cos(ang), cy + r_out * math.sin(ang)
        x1, y1 = cx + r_in * math.cos(ang), cy + r_in * math.sin(ang)
        col_t = (148, 163, 184, 220) if is_major else (71, 85, 105, 160)
        d.line([(x0, y0), (x1, y1)], fill=col_t, width=(3 * S if is_major else 2 * S))

        if is_major:
            val_lbl = str(int((i // 2) * (max_scale / num_major)))
            r_txt = r_in - 18 * S
            tx, ty = cx + r_txt * math.cos(ang), cy + r_txt * math.sin(ang)
            d.text((tx, ty), val_lbl, fill=(148, 163, 184, 240), font=font_tick, anchor="mm")

    # Ponteiro conico moderno com brilho
    needle_ang = math.radians(start_deg + frac * sweep_deg)
    perp_ang = needle_ang + math.pi / 2
    tip_r = radius - track_w - 10 * S
    tail_r = 22 * S
    base_half = 7 * S

    tip = (cx + tip_r * math.cos(needle_ang), cy + tip_r * math.sin(needle_ang))
    left_b = (cx - tail_r * math.cos(needle_ang) + base_half * math.cos(perp_ang),
              cy - tail_r * math.sin(needle_ang) + base_half * math.sin(perp_ang))
    right_b = (cx - tail_r * math.cos(needle_ang) - base_half * math.cos(perp_ang),
               cy - tail_r * math.sin(needle_ang) - base_half * math.sin(perp_ang))

    d.polygon([tip, left_b, right_b], fill=(248, 250, 252, 245))

    # Hub central metalico
    d.ellipse([cx - 18 * S, cy - 18 * S, cx + 18 * S, cy + 18 * S], fill=(244, 63, 94, 255), outline=(255, 255, 255, 240), width=3 * S)
    d.ellipse([cx - 7 * S, cy - 7 * S, cx + 7 * S, cy + 7 * S], fill=(15, 23, 42, 255))

    # Leitura digital central limpa abaixo do eixo
    font_val = _load_font(38 * S, bold=True)
    font_unit = _load_font(12 * S, bold=True)
    d.text((cx, cy + 54 * S), f"{down_mbps:.1f}", fill=(248, 250, 252, 255), font=font_val, anchor="mm")
    d.text((cx, cy + 82 * S), "MBPS DOWNLOAD", fill=(56, 189, 248, 255), font=font_unit, anchor="mm")

    return img.resize((width, height), Image.Resampling.LANCZOS)
