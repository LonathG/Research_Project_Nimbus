"""
Procedural, tileable PBR-ish textures for the Hogwarts environment.
Writes <name>_A.png (albedo RGB + smoothness in alpha) and <name>_N.png (tangent-space normal)
into Assets/Hogwarts/Textures.
"""
import os, math
import numpy as np
from PIL import Image

OUT = os.path.join(os.path.dirname(__file__), "..", "Assets", "Hogwarts", "Textures")
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)

def tnoise(n, cells, seed, octaves=4, gain=0.5):
    """tileable fbm value noise in [-1,1]"""
    r = np.random.default_rng(seed)
    out = np.zeros((n, n)); amp = 1; norm = 0
    for o in range(octaves):
        c = cells * 2 ** o
        g = r.random((c, c)) * 2 - 1
        y = np.arange(n) * c / n
        y0 = np.floor(y).astype(int); t = y - y0; t = t * t * (3 - 2 * t)
        y1 = (y0 + 1) % c
        a = g[y0][:, y0] * (1 - t)[None, :] + g[y0][:, y1] * t[None, :]
        b = g[y1][:, y0] * (1 - t)[None, :] + g[y1][:, y1] * t[None, :]
        out += amp * (a * (1 - t)[:, None] + b * t[:, None])
        norm += amp; amp *= gain
    return out / norm

def normal_from_height(h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5
    nx, ny, nz = -dx * strength, dy * strength, np.ones_like(h)
    l = np.sqrt(nx * nx + ny * ny + nz * nz)
    n = np.stack([nx / l, ny / l, nz / l], -1)
    return ((n * 0.5 + 0.5) * 255).astype(np.uint8)

def save(name, rgb, smooth, height=None, strength=4.0):
    rgb = np.clip(rgb, 0, 255).astype(np.uint8)
    a = np.clip(smooth * 255, 0, 255).astype(np.uint8)
    if a.ndim == 0:
        a = np.full(rgb.shape[:2], a, np.uint8)
    Image.fromarray(np.dstack([rgb, a]), "RGBA").save(os.path.join(OUT, name + "_A.png"))
    if height is not None:
        Image.fromarray(normal_from_height(height, strength), "RGB").save(os.path.join(OUT, name + "_N.png"))
    print("wrote", name)

def col(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)

def blend(a, b, t):
    return a * (1 - t[..., None]) + b * t[..., None]

# ------------------------------------------------------------ stone wall (ashlar), 4 m tile
def stone_wall(n=2048, name="StoneWall", base="#a2998a", rows=9):
    hmap = np.zeros((n, n)); tint = np.zeros((n, n, 3))
    rh = n // rows
    yy, xx = np.mgrid[0:n, 0:n]
    mortar = np.zeros((n, n))
    r = np.random.default_rng(11)
    for row in range(rows):
        y0 = row * rh; y1 = y0 + rh
        x = int(r.integers(0, n)); x_start = x
        while x < x_start + n:
            w = int(r.uniform(0.13, 0.27) * n)
            w = min(w, x_start + n - x)
            if w < 20:
                w = x_start + n - x
            xs = np.arange(x, x + w) % n
            block_tint = col(base) * r.uniform(0.86, 1.1) + r.normal(0, 5, 3)
            block_tint[0] += r.uniform(-6, 8)
            sub = np.ix_(np.arange(y0, y1), xs)
            # bevelled block height
            ly = (np.arange(y0, y1) - y0)[:, None] / rh
            lx = (np.arange(w))[None, :] / w
            edge = np.minimum(np.minimum(ly, 1 - ly) * rh, np.minimum(lx, 1 - lx) * w)
            hb = np.clip(edge / 7.0, 0, 1) ** 0.6 * (0.85 + 0.15 * r.random())
            hmap[sub] = hb
            tint[sub] = block_tint
            x += w
    tint[hmap < 0.05] = col("#6f675c")
    det = tnoise(n, 16, 21, 5)
    fine = tnoise(n, 64, 22, 3)
    h = hmap * 0.8 + det * 0.12 + fine * 0.06
    dirt = np.clip(tnoise(n, 6, 23, 3) * 1.4, 0, 1)
    rgb = tint * (0.9 + det[..., None] * 0.12 + fine[..., None] * 0.08)
    rgb = blend(rgb, col("#625b50"), dirt * 0.45)
    smooth = 0.18 + fine * 0.05
    save(name, rgb, smooth, h, 5.0)

# ------------------------------------------------------------ dressed trim stone, 2 m tile
def trim(n=512):
    det = tnoise(n, 8, 31, 5); fine = tnoise(n, 48, 32, 3)
    rgb = col("#b8ad98") * (0.94 + det[..., None] * 0.08 + fine[..., None] * 0.05)
    save("StoneTrim", rgb, 0.25 + fine * 0.04, det * 0.3 + fine * 0.1, 3.0)

# ------------------------------------------------------------ slate roof, 3 m tile
def slate(n=2048):
    rows = 14
    rh = n // rows
    h = np.zeros((n, n)); tint = np.zeros((n, n, 3))
    r = np.random.default_rng(41)
    for row in range(rows):
        y0 = row * rh
        off = (row % 2) * 0.5
        cols_ = 18
        cw = n / cols_
        for c in range(cols_):
            x0 = int((c + off) * cw) % n
            w = int(cw)
            xs = (np.arange(x0, x0 + w - 2)) % n
            ys = np.arange(y0, y0 + rh)
            ly = (ys - y0)[:, None] / rh
            hb = 0.3 + 0.7 * ly  # tile thicker at the lower edge (overlap)
            h[np.ix_(ys, xs)] = hb
            t = col("#4b4f58") * r.uniform(0.8, 1.15)
            t += np.array([r.uniform(-8, 6), r.uniform(-6, 6), r.uniform(-4, 10)])
            tint[np.ix_(ys, xs)] = t
    gap = h == 0
    tint[gap] = col("#2b3038")
    fine = tnoise(n, 64, 42, 3); det = tnoise(n, 10, 43, 4)
    lichen = np.clip(tnoise(n, 8, 44, 4) * 2 - 0.6, 0, 1)
    rgb = tint * (0.92 + fine[..., None] * 0.1)
    rgb = blend(rgb, col("#8c8c62"), lichen * 0.35)
    save("RoofSlate", rgb, 0.32 + fine * 0.06 - lichen * 0.15, h * 0.8 + fine * 0.1 + det * 0.05, 6.0)

# ------------------------------------------------------------ wood planks, 2 m tile
def wood(n=512, name="Wood", base="#6b4a2f"):
    yy, xx = np.mgrid[0:n, 0:n]
    planks = 6
    pw = n // planks
    pid = np.minimum(xx // pw, planks - 1)
    r = np.random.default_rng(51)
    tints = np.array([col(base) * r.uniform(0.8, 1.15) for _ in range(planks)])
    grain = np.sin((xx + tnoise(n, 4, 52, 3) * 40) * 0.35 + pid * 3) * 0.5 + 0.5
    fine = tnoise(n, 32, 53, 3)
    rgb = tints[pid] * (0.85 + grain[..., None] * 0.18 + fine[..., None] * 0.08)
    gapm = (xx % pw) < 3
    rgb[gapm] *= 0.45
    h = grain * 0.2 + fine * 0.1 - gapm * 0.8
    save(name, rgb, 0.22 + grain * 0.05, h, 3.0)

# ------------------------------------------------------------ leaded window (emissive), 256x512
def window():
    w, hgt = 256, 512
    yy, xx = np.mgrid[0:hgt, 0:w]
    u = xx / w; v = yy / hgt
    lat = (np.abs(((u * 6 + v * 12) % 1) - 0.5) < 0.04) | (np.abs(((u * 6 - v * 12) % 1) - 0.5) < 0.04)
    glow = 1 - np.abs(u - 0.5) * 0.6 - np.abs(v - 0.55) * 0.3
    warm = blend(np.broadcast_to(col("#ff9c3a"), (hgt, w, 3)).copy(), col("#ffd27a"), np.clip(glow, 0, 1))
    n = tnoise(256, 8, 61, 3)[np.minimum(yy // 2, 255), xx]
    warm *= (0.85 + n[..., None] * 0.2)
    frame = (u < 0.06) | (u > 0.94) | (v < 0.04) | (v > 0.96) | (np.abs(u - 0.5) < 0.025) | (np.abs(v - 0.5) < 0.02)
    rgb = warm.copy()
    rgb[lat] = col("#3a2c20")
    rgb[frame] = col("#2a2018")
    a = np.full((hgt, w), 0.8)
    img = np.dstack([np.clip(rgb, 0, 255).astype(np.uint8), (a * 255).astype(np.uint8)])
    Image.fromarray(img, "RGBA").save(os.path.join(OUT, "Window_A.png"))
    print("wrote Window")

# ------------------------------------------------------------ greenhouse glass, 2 m tile
def glass(n=512):
    yy, xx = np.mgrid[0:n, 0:n]
    frame = ((xx % (n // 4)) < 8) | ((yy % (n // 2)) < 8)
    fine = tnoise(n, 16, 71, 3)
    rgb = np.broadcast_to(col("#a9d6cf"), (n, n, 3)) * (0.9 + fine[..., None] * 0.1)
    rgb = rgb.copy(); rgb[frame] = col("#eef0ea")
    sm = np.where(frame, 0.4, 0.92)
    save("GreenhouseGlass", rgb, sm, frame * 1.0, 2.0)

# ------------------------------------------------------------ terrain layers
def grass(n=2048):
    a = tnoise(n, 6, 81, 5); b = tnoise(n, 48, 82, 3); c = tnoise(n, 160, 83, 2)
    rgb = blend(np.broadcast_to(col("#4f6229"), (n, n, 3)).copy(), col("#6e7a3a"), np.clip(a * 1.1 + 0.5, 0, 1))
    rgb = blend(rgb, col("#3b5222"), np.clip(b, 0, 1) * 0.45)
    rgb *= (0.88 + c[..., None] * 0.18)
    dry = np.clip(tnoise(n, 4, 84, 3) * 2 - 0.5, 0, 1)
    rgb = blend(rgb, col("#9a9558"), dry * 0.3)
    save("Grass", rgb, 0.12 + c * 0.04, b * 0.15 + c * 0.25, 1.4)

def forest_floor(n=1024):
    a = tnoise(n, 8, 91, 5); b = tnoise(n, 64, 92, 3); c = tnoise(n, 200, 93, 2)
    rgb = blend(np.broadcast_to(col("#4a5a2a"), (n, n, 3)).copy(), col("#6b5534"), np.clip(a + 0.5, 0, 1))
    rgb = blend(rgb, col("#3d5225"), np.clip(b, 0, 1) * 0.6)
    rgb *= (0.85 + c[..., None] * 0.2)
    save("ForestFloor", rgb, 0.1 + c * 0.03, b * 0.4 + c * 0.4, 3.5)

def rock(n=2048):
    yy, xx = np.mgrid[0:n, 0:n]
    a = tnoise(n, 4, 101, 6); b = tnoise(n, 24, 102, 4); c = tnoise(n, 96, 103, 2)
    strata = np.sin((yy / n) * 2 * math.pi * 9 + a * 6) * 0.5 + 0.5
    rgb = blend(np.broadcast_to(col("#6c665d"), (n, n, 3)).copy(), col("#9a9284"), np.clip(strata * 0.6 + b * 0.5 + 0.2, 0, 1))
    rgb *= (0.85 + c[..., None] * 0.15)
    moss = np.clip(tnoise(n, 6, 104, 4) * 2 - 0.4, 0, 1)
    rgb = blend(rgb, col("#5f6e3a"), moss * 0.3)
    h = a * 0.6 + strata * 0.3 + b * 0.25 + c * 0.1
    save("Rock", rgb, 0.2 + c * 0.05, h, 7.0)

def gravel(n=1024):
    a = tnoise(n, 6, 111, 4); c = tnoise(n, 256, 113, 2)
    # pebbles via cellular-ish thresholding
    peb = np.zeros((n, n))
    r = np.random.default_rng(114)
    yy, xx = np.mgrid[0:n, 0:n]
    for _ in range(1800):
        cx, cy = r.integers(0, n, 2); rad = r.uniform(4, 11)
        x0, x1 = int(cx - rad - 1), int(cx + rad + 2); y0, y1 = int(cy - rad - 1), int(cy + rad + 2)
        ys = np.arange(y0, y1) % n; xs = np.arange(x0, x1) % n
        Y, X = np.meshgrid(np.arange(y0, y1), np.arange(x0, x1), indexing="ij")
        d = 1 - ((X - cx) ** 2 + (Y - cy) ** 2) / rad ** 2
        sub = np.ix_(ys, xs)
        peb[sub] = np.maximum(peb[sub], np.clip(d, 0, 1) ** 0.5)
    rgb = blend(np.broadcast_to(col("#a8946c"), (n, n, 3)).copy(), col("#cbb991"), np.clip(a + 0.5, 0, 1))
    rgb *= (0.8 + peb[..., None] * 0.25 + c[..., None] * 0.08)
    save("Gravel", rgb, 0.18 + peb * 0.12, peb * 0.8 + c * 0.1, 4.0)

def flagstones(n=1024):
    # irregular paving for courtyards: jittered grid of slabs, 6 m tile
    cells = 8
    r = np.random.default_rng(121)
    yy, xx = np.mgrid[0:n, 0:n]
    pts = []
    for i in range(cells):
        for j in range(cells):
            pts.append(((i + 0.5 + r.uniform(-0.3, 0.3)) * n / cells, (j + 0.5 + r.uniform(-0.3, 0.3)) * n / cells))
    pts = np.array(pts)
    d1 = np.full((n, n), 1e9); d2 = np.full((n, n), 1e9); idx = np.zeros((n, n), int)
    for k, (px, py) in enumerate(pts):
        for ox in (-n, 0, n):
            for oy in (-n, 0, n):
                d = np.hypot(xx - px - ox, yy - py - oy)
                closer = d < d1
                d2 = np.where(closer, d1, np.minimum(d2, d))
                idx = np.where(closer, k, idx)
                d1 = np.where(closer, d, d1)
    edge = np.clip((d2 - d1) / 6, 0, 1)
    tints = np.array([col("#a89f8c") * r.uniform(0.82, 1.08) for _ in range(len(pts))])
    fine = tnoise(n, 48, 122, 3)
    rgb = tints[idx] * (0.9 + fine[..., None] * 0.1)
    rgb = blend(np.broadcast_to(col("#6e6656"), (n, n, 3)).copy(), rgb, edge)
    save("Flagstones", rgb, 0.22 + fine * 0.05, edge ** 0.5 * 0.8 + fine * 0.1, 4.0)

def bark(n=512):
    yy, xx = np.mgrid[0:n, 0:n]
    a = tnoise(n, 8, 131, 4)
    ridges = np.abs(np.sin(xx / n * 2 * math.pi * 10 + a * 3))
    rgb = blend(np.broadcast_to(col("#3b2c20"), (n, n, 3)).copy(), col("#6a5440"), ridges)
    save("Bark", rgb, 0.1, ridges * 0.7 + a * 0.2, 5.0)

def foliage(n=512, name="FoliagePine", c1="#2f4f2a", c2="#4f7a3a"):
    a = tnoise(n, 10, 141, 4); b = tnoise(n, 80, 142, 2)
    rgb = blend(np.broadcast_to(col(c1), (n, n, 3)).copy(), col(c2), np.clip(a + 0.5, 0, 1))
    rgb *= (0.8 + b[..., None] * 0.3)
    save(name, rgb, 0.15, a * 0.5 + b * 0.5, 5.0)

def water_normal(n=512):
    h = tnoise(n, 8, 151, 5, 0.55) + 0.5 * tnoise(n, 20, 152, 3)
    Image.fromarray(normal_from_height(h, 18.0), "RGB").save(os.path.join(OUT, "Water_N.png"))
    print("wrote Water_N")

def pitch(n=1024):
    yy, xx = np.mgrid[0:n, 0:n]
    stripes = ((xx // (n // 10)) % 2).astype(float)
    a = tnoise(n, 16, 161, 4); c = tnoise(n, 128, 162, 2)
    rgb = blend(np.broadcast_to(col("#4f8a32"), (n, n, 3)).copy(), col("#68a23e"), stripes * 0.8 + a * 0.1)
    rgb *= (0.92 + c[..., None] * 0.1)
    save("PitchGrass", rgb, 0.15, c * 0.3, 2.0)

def clock(n=256):
    yy, xx = np.mgrid[0:n, 0:n]
    u = (xx - n / 2) / (n / 2); v = (yy - n / 2) / (n / 2)
    r = np.hypot(u, v); ang = np.arctan2(v, u)
    rgb = np.broadcast_to(col("#f3e3b5"), (n, n, 3)).copy()
    rgb[(r > 0.86)] = col("#3a2e22")
    ticks = (r > 0.7) & (r < 0.84) & (np.abs(((ang / (2 * math.pi) * 12) % 1) - 0.5) > 0.46)
    rgb[ticks] = col("#2a2018")
    hand1 = (np.abs(u) < 0.03) & (v < 0) & (v > -0.6)
    hand2 = (np.abs(v + u * 0.0) < 0.03) & (u > 0) & (u < 0.45)
    rgb[hand1 | hand2] = col("#1a140e")
    save("ClockFace", rgb, 0.4)

def grass_blade(w=64, hgt=256):
    """Vertical gradient for ground-cover blades: dark, damp base -> sunlit straw-tinted tips (v = 0 at base)."""
    v = np.linspace(0, 1, hgt)[:, None, None]
    base, mid, tip = col("#3a4a22"), col("#687b33"), col("#b4ad66")
    rgb = np.where(v < 0.55, base + (mid - base) * (v / 0.55), mid + (tip - mid) * ((v - 0.55) / 0.45))
    rgb = np.broadcast_to(rgb, (hgt, w, 3)).copy()
    x = np.linspace(0, 1, w)[None, :, None]
    rgb *= 0.9 + 0.12 * np.sin(x * math.pi * 6) ** 2   # a few blade tones across U
    rgb = rgb[::-1]                                    # image row 0 = top = tip
    save("GrassBlade", rgb, 0.18)

if __name__ == "__main__":
    grass_blade()
    stone_wall(); trim(); slate(); wood(); wood(512, "WoodDark", "#3e2a1c"); window(); glass()
    grass(); forest_floor(); rock(); gravel(); flagstones(); bark()
    foliage(); foliage(512, "FoliageOak", "#3e6a2a", "#7a9a3c"); water_normal(); pitch(); clock()
