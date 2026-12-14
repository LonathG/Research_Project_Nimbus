"""Alpha-cutout foliage card textures for the Blender-modelled trees.

FoliageCardPine_A.png : a conifer branch spray (twig along +U from the attach point at U=0, V=0.5)
FoliageCardLeaf_A.png : a broadleaf cluster (twigs radiating from the bottom centre)

RGB of transparent pixels is bled from the nearest foliage so mip-maps and alpha clipping never show dark fringes.
Run: python HogwartsTools/generate_foliage_cards.py
"""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(__file__), "..", "Assets", "Hogwarts", "Textures")
N = 512
SS = 2  # supersampling


def bleed(img):
    """Fill RGB of transparent texels with blurred neighbouring colour (several passes)."""
    a = np.asarray(img).astype(np.float32) / 255.0
    rgb, al = a[..., :3], a[..., 3:4]
    acc, w = rgb * al, al.copy()
    out = rgb.copy()
    filled = al[..., 0] > 0.5
    for r in (2, 4, 8, 16, 32, 64):
        ai = Image.fromarray((np.clip(acc, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(r))
        wi = Image.fromarray((np.clip(w[..., 0], 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.BoxBlur(r))
        aa = np.asarray(ai).astype(np.float32) / 255.0
        ww = np.asarray(wi).astype(np.float32)[..., None] / 255.0
        est = aa / np.maximum(ww, 1e-4)
        m = (~filled) & (ww[..., 0] > 0.002)
        out[m] = est[m]
        filled = filled | m
    out[~filled] = rgb[al[..., 0] > 0.5].mean(axis=0)
    res = np.concatenate([out, al], axis=-1)
    return Image.fromarray((np.clip(res, 0, 1) * 255).astype(np.uint8), "RGBA")


def col(h, jitter, rnd):
    c = [int(h[i:i + 2], 16) for i in (1, 3, 5)]
    k = 1 + (rnd.random() - 0.5) * jitter
    return tuple(int(max(0, min(255, v * k))) for v in c) + (255,)


def pine_card(seed=3):
    rnd = random.Random(seed)
    S = N * SS
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cy = S * 0.5

    def twig(x0, y0, ang, length, width, depth):
        steps = 28
        pts = []
        x, y = x0, y0
        for i in range(steps + 1):
            pts.append((x, y))
            a = ang + (rnd.random() - 0.5) * 0.08
            x += math.cos(a) * length / steps
            y += math.sin(a) * length / steps
        # needles: along the twig, both sides, angled forward
        for i in range(1, len(pts)):
            px, py = pts[i]
            t = i / steps
            for _ in range(9):
                side = rnd.choice((-1, 1))
                na = ang + side * (0.55 + rnd.random() * 0.5)
                nl = (S * 0.07) * (1.0 - 0.4 * t) * (0.7 + rnd.random() * 0.5) * (1 if depth == 0 else 0.8)
                ox = px + (rnd.random() - 0.5) * length / steps
                oy = py + (rnd.random() - 0.5) * length / steps
                c = col(rnd.choice(("#2f4a22", "#3d5a2a", "#284020", "#4a6a30")), 0.35, rnd)
                d.line([(ox, oy), (ox + math.cos(na) * nl, oy + math.sin(na) * nl)], fill=c, width=int(3 * SS))
        d.line(pts, fill=(78, 60, 40, 255), width=int(width))
        if depth == 0:
            for i in range(2, steps - 2, 2):
                side = 1 if (i // 2) % 2 else -1
                sx, sy = pts[i]
                t = i / steps
                twig(sx, sy, ang + side * (0.5 + rnd.random() * 0.25), length * (0.38 - 0.22 * t) * (0.8 + rnd.random() * 0.4), width * 0.55, 1)

    twig(S * 0.02, cy, 0.0, S * 0.86, 5 * SS, 0)
    img = img.resize((N, N), Image.LANCZOS)
    return bleed(img)


def leaf_card(seed=7):
    rnd = random.Random(seed)
    S = N * SS
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    base = (S * 0.5, S * 0.98)
    tips = []
    for k in range(7):
        a = -math.pi / 2 + (k - 3) * 0.32 + (rnd.random() - 0.5) * 0.15
        L = S * (0.55 + rnd.random() * 0.3)
        tip = (base[0] + math.cos(a) * L, base[1] + math.sin(a) * L)
        d.line([base, tip], fill=(70, 55, 38, 255), width=4 * SS)
        tips.append((a, L))
    leaves = []
    for a, L in tips:
        for j in range(40):
            t = 0.25 + 0.75 * rnd.random() ** 0.7
            px = base[0] + math.cos(a) * L * t + (rnd.random() - 0.5) * S * 0.08
            py = base[1] + math.sin(a) * L * t + (rnd.random() - 0.5) * S * 0.08
            leaves.append((py, px, a + (rnd.random() - 0.5) * 1.6))
    leaves.sort()
    for py, px, la in leaves:
        ll = S * (0.085 + rnd.random() * 0.05)
        lw = ll * 0.45
        c = col(rnd.choice(("#3e5a26", "#4d6b2c", "#5a7a32", "#35501f", "#6a8636")), 0.3, rnd)
        pts = []
        for i in range(16):
            u = i / 15.0 * 2 * math.pi
            r = 1.0 + 0.12 * math.sin(u * 5)  # lobed edge
            x, y = math.cos(u) * ll * 0.5 * r, math.sin(u) * lw * 0.5 * r
            if x > 0: y *= (1 - x / (ll * 0.55)) ** 0.5 if x < ll * 0.55 else 0
            pts.append((px + x * math.cos(la) - y * math.sin(la), py + x * math.sin(la) + y * math.cos(la)))
        d.polygon(pts, fill=c)
        # midrib highlight
        d.line([(px - math.cos(la) * ll * 0.45, py - math.sin(la) * ll * 0.45), (px + math.cos(la) * ll * 0.45, py + math.sin(la) * ll * 0.45)],
               fill=tuple(min(255, int(v * 1.25)) for v in c[:3]) + (255,), width=SS)
    img = img.resize((N, N), Image.LANCZOS)
    return bleed(img)


if __name__ == "__main__":
    pine_card().save(os.path.join(OUT, "FoliageCardPine_A.png"))
    leaf_card().save(os.path.join(OUT, "FoliageCardLeaf_A.png"))
    print("wrote foliage cards")
