#!/usr/bin/env python3
"""Gera assets/print.png e assets/demo.gif (820x460): a moviola com os
planos reais da demo; o GIF avança a cabeça de leitura plano a plano."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from moviola import core
from PIL import Image, ImageDraw, ImageFont

W, H = 820, 460
FUNDO, MESA, METAL, CREME, AMBAR, VERMELHO = (
    (20, 16, 13), (52, 43, 34), (23, 19, 16), (232, 220, 192),
    (224, 164, 88), (200, 85, 61))


def fonte(tamanho, negrito=False):
    nome = "DejaVuSerif-Bold.ttf" if negrito else "DejaVuSerif.ttf"
    for caminho in (f"/usr/share/fonts/truetype/dejavu/{nome}",
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.exists(caminho):
            return ImageFont.truetype(caminho, tamanho)
    return ImageFont.load_default()


def rolo(d, cx, cy, r, angulo):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(36, 30, 23),
              outline=METAL, width=5)
    for i in range(6):
        a = angulo + i * math.pi / 3
        x, y = cx + r * 0.55 * math.cos(a), cy + r * 0.55 * math.sin(a)
        d.ellipse([x - r * 0.24, y - r * 0.24, x + r * 0.24, y + r * 0.24],
                  fill=FUNDO, outline=(87, 73, 58), width=2)
    d.ellipse([cx - 13, cy - 13, cx + 13, cy + 13], fill=VERMELHO,
               outline=METAL, width=3)


def cena(planos, ativo, angulo):
    im = Image.new("RGB", (W, H), FUNDO)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([18, 14, W - 18, H - 14], 14, fill=MESA,
                        outline=METAL, width=3)
    d.text((W // 2, 42), "M O V I O L A · ARA 810", font=fonte(21),
           fill=CREME, anchor="mm")
    d.text((W // 2, 66), "Edição de Vídeo — cortes, legendas e ritmo",
           font=fonte(14), fill=(179, 162, 132), anchor="mm")
    rolo(d, 112, 176, 76, angulo)
    rolo(d, W - 112, 176, 76, -angulo)
    # visor com o plano ativo
    p = planos[ativo]
    d.rounded_rectangle([228, 92, W - 228, 262], 8, fill=(11, 9, 8),
                        outline=METAL, width=5)
    for i in range(46):  # céu de pôr do sol em faixas
        t = i / 45
        cor = tuple(int(a + (b - a) * t) for a, b in
                    zip((242, 184, 121), (93, 58, 74)))
        y = 100 + i * 3.2
        d.line([238, y, W - 238, y], fill=cor, width=4)
    d.ellipse([W // 2 - 30, 150, W // 2 + 30, 210], fill=(250, 220, 160))
    d.rectangle([238, 216, W - 238, 254], fill=(52, 58, 74))
    d.text((W // 2, 282), p["nome"], font=fonte(19, True), fill=CREME, anchor="mm")
    d.text((W // 2, 306),
           f"plano {ativo + 1}/8 · {p['duracao']:g} s · timeline "
           f"{p['inicio_timeline']:g}–{p['fim_timeline']:g} s",
           font=fonte(13), fill=AMBAR, anchor="mm")
    # fita com perfurações e quadros proporcionais à duração
    x0, x1, y0, y1 = 44, W - 44, 336, 392
    d.rectangle([x0, y0, x1, y1], fill=(16, 13, 11))
    for x in range(x0 + 8, x1 - 8, 22):
        d.rounded_rectangle([x, y0 + 4, x + 9, y0 + 12], 2, fill=(107, 91, 69))
        d.rounded_rectangle([x, y1 - 12, x + 9, y1 - 4], 2, fill=(107, 91, 69))
    total = planos[-1]["fim_timeline"]
    for i, pl in enumerate(planos):
        xa = x0 + (x1 - x0) * pl["inicio_timeline"] / total
        xb = x0 + (x1 - x0) * pl["fim_timeline"] / total
        cor = (201, 138, 75) if i == ativo else (93, 70, 48)
        d.rectangle([xa + 2, y0 + 16, xb - 2, y1 - 16], fill=cor,
                    outline=AMBAR if i == ativo else (87, 73, 58), width=2)
        d.text(((xa + xb) / 2, (y0 + y1) / 2), f"{pl['duracao']:g}s",
               font=fonte(12, True), fill=CREME, anchor="mm")
    d.text((W // 2, 424), "8 planos · 28 s · 15 cortes/min · média 3,5 s/plano",
           font=fonte(15, True), fill=CREME, anchor="mm")
    return im


def main():
    planos = core.timeline(core.PLANOS_DEMO)
    raiz = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    assets = os.path.join(raiz, "assets")
    os.makedirs(assets, exist_ok=True)
    cena(planos, 5, 0.6).save(os.path.join(assets, "print.png"))
    quadros = [cena(planos, i % 8, i * 0.45) for i in range(12)]
    quadros[0].save(os.path.join(assets, "demo.gif"), save_all=True,
                    append_images=quadros[1:], duration=380, loop=0)
    print("assets gerados: print.png, demo.gif")


if __name__ == "__main__":
    main()
