"""HD foliage cards for the Hogwarts HD scene -> Assets/Hogwarts/HD/Textures/FoliageCard{Pine,Leaf}_A.png
Same layout as the original cards (pine: branch along +U from the left edge; leaf: twig base at the bottom centre),
but the spray fills the card and is built from far more, finer needles and leaves."""
import math, os, random
from PIL import Image, ImageDraw, ImageFilter
import numpy as np

OUT = os.path.join(os.path.dirname(__file__), "..", "Assets", "Hogwarts", "HD", "Textures")
S, SS = 1024, 2
N = S * SS


def finish(img, base, name):
    img = img.resize((S, S), Image.LANCZOS)
    a = np.asarray(img).astype(np.float32)
    al = a[..., 3:] / 255
    rgb = np.where(al > 0.02, a[..., :3], base)          # un-fringed edges: foliage colour under the transparent area
    for _ in range(6):
        bl = np.asarray(Image.fromarray(np.uint8(rgb)).filter(ImageFilter.GaussianBlur(3))).astype(np.float32)
        rgb = np.where(al > 0.5, rgb, bl)
    Image.fromarray(np.uint8(np.concatenate([rgb, a[..., 3:]], -1))).save(os.path.join(OUT, name))
    print(name, "coverage %.2f" % (al > 0.45).mean())


def pine():
    r = random.Random(4)
    im = Image.new("RGBA", (N, N), (0, 0, 0, 0)); d = ImageDraw.Draw(im)

    def needles(x0, y0, x1, y1, ln, shade):
        L = math.hypot(x1 - x0, y1 - y0); ang = math.atan2(y1 - y0, x1 - x0)
        for i in range(int(L / 3.2)):
            t = i / (L / 3.2); x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            for s in (-1, 1):
                a = ang + s * r.uniform(0.45, 1.0); l = ln * r.uniform(0.7, 1.1) * (1 - 0.35 * t)
                v = shade * r.uniform(0.65, 1.2) * (0.8 + 0.35 * t)
                d.line((x, y, x + math.cos(a) * l, y + math.sin(a) * l), fill=(int(46 * v), int(74 * v), int(38 * v), 255), width=r.choice((4, 5, 6)))
        d.line((x0, y0, x1, y1), fill=(66, 50, 34, 255), width=5)

    cy = N / 2
    for layer, sh in ((0, 0.62), (1, 1.0)):              # a darker layer behind gives depth inside the spray
        k = 26
        for i in range(k):
            t = (i + 0.5 + r.uniform(-.3, .3)) / k
            x = N * (0.02 + 0.9 * t)
            half = N * 0.47 * min(1, 0.35 + t * 2.2) * (1 - max(0, t - 0.45) / 0.55 * 0.8)
            for s in (-1, 1):
                a = s * r.uniform(0.75, 1.05); l = half / abs(math.sin(a)) * r.uniform(0.82, 1.0)
                ex, ey = min(x + math.cos(a) * l, N * 0.985), cy + math.sin(a) * l
                needles(x, cy, ex, ey, 60, sh)
                for q in (0.4, 0.62, 0.8):               # side twigs
                    bx, by = x + (ex - x) * q, cy + (ey - cy) * q
                    needles(bx, by, min(bx + N * 0.09 * (1.1 - q), N - 8), by + s * N * 0.035, 44, sh * 1.05)
    needles(0, cy, N * 0.96, cy, 62, 1.0)
    d.line((0, cy, N * 0.9, cy), fill=(70, 52, 36, 255), width=12)
    finish(im, (36, 58, 30), "FoliageCardPine_A.png")


def leaf():
    r = random.Random(9)
    im = Image.new("RGBA", (N, N), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    bx, by = N / 2, N * 0.985
    tips = []
    for i in range(17):
        a = math.radians(-90 + (i - 8) * 9.5 + r.uniform(-4, 4)); l = N * r.uniform(0.62, 0.92) * (1 - abs(i - 8) / 8 * 0.28)
        ex, ey = bx + math.cos(a) * l, by + math.sin(a) * l
        d.line((bx, by, ex, ey), fill=(70, 54, 38, 255), width=9)
        tips.append((a, l))
    leaves = []
    for a, l in tips:
        for _ in range(95):
            t = r.uniform(0.2, 1.0) ** 0.8
            x, y = bx + math.cos(a) * l * t + r.gauss(0, N * 0.036), by + math.sin(a) * l * t + r.gauss(0, N * 0.036)
            leaves.append((r.random(), x, y, a + r.gauss(0, 0.9)))
    leaves.sort()
    for z, x, y, a in leaves:
        l, w = N * r.uniform(0.034, 0.052), N * r.uniform(0.013, 0.019)
        v = (0.5 + 0.65 * z) * r.uniform(0.85, 1.15); warm = r.uniform(0.9, 1.25)
        c, s = math.cos(a), math.sin(a); pts = []
        for k in range(14):
            th = k / 14 * 2 * math.pi; lob = 1 + 0.16 * math.cos(th * 5)
            u, q = math.cos(th) * l * 0.5 * lob, math.sin(th) * w * lob
            pts.append((min(max(x + u * c - q * s, 4), N - 4), min(max(y + u * s + q * c, 4), N - 4)))
        d.polygon(pts, fill=(int(72 * v * warm), int(92 * v), int(38 * v), 255))
        d.line((x - c * l * .4, y - s * l * .4, x + c * l * .4, y + s * l * .4), fill=(int(92 * v * warm), int(112 * v), int(54 * v), 255), width=2)
    finish(im, (54, 70, 30), "FoliageCardLeaf_A.png")


pine(); leaf()
