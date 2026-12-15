"""High-detail procedural texture set for the HD scene -> Assets/Hogwarts/HD/Textures.
<name>_A.png = albedo (RGB) + smoothness (A); <name>_N.png = tangent-space normal (OpenGL / Unity). All tile.
Every material is built height-first: the height field drives normal, cavity shading, wear and dirt."""
import os, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Assets", "Hogwarts", "HD", "Textures")


def vnoise(X, Y, per, seed):
    """Periodic value noise; X, Y in cells, per = cells per tile."""
    g = np.random.default_rng(seed).random((per, per)).astype(np.float32)
    x0, y0 = np.floor(X).astype(int), np.floor(Y).astype(int)
    fx, fy = X - x0, Y - y0
    fx, fy = fx * fx * fx * (fx * (fx * 6 - 15) + 10), fy * fy * fy * (fy * (fy * 6 - 15) + 10)
    a, b = x0 % per, y0 % per
    c, d = (x0 + 1) % per, (y0 + 1) % per
    return ((g[b, a] * (1 - fx) + g[b, c] * fx) * (1 - fy) + (g[d, a] * (1 - fx) + g[d, c] * fx) * fy) * 2 - 1


def grid(n):
    t = (np.arange(n, dtype=np.float32) + 0.5) / n
    return np.meshgrid(t, t)


def fbm(U, V, per, seed, octv=5, gain=0.5, ridged=False):
    s, a, t = 0, 1.0, 0
    for o in range(octv):
        q = vnoise(U * per * 2 ** o, V * per * 2 ** o, per * 2 ** o, seed + o * 13)
        if ridged:
            q = 1 - 2 * np.abs(q)
        s = s + a * q
        t += a
        a *= gain
    return s / t


def worley(U, V, per, seed, jit=0.9):
    """Periodic F1, F2 distances and cell ids."""
    r = np.random.default_rng(seed)
    px, py = r.random((per, per)) * jit + (1 - jit) / 2, r.random((per, per)) * jit + (1 - jit) / 2
    X, Y = U * per, V * per
    x0, y0 = np.floor(X).astype(int), np.floor(Y).astype(int)
    f1, f2, cid = np.full(X.shape, 9.0, np.float32), np.full(X.shape, 9.0, np.float32), np.zeros(X.shape, int)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            cx, cy = x0 + dx, y0 + dy
            a, b = cx % per, cy % per
            d = np.hypot(cx + px[b, a] - X, cy + py[b, a] - Y)
            m = d < f1
            f2 = np.where(m, f1, np.minimum(f2, d))
            cid = np.where(m, b * per + a, cid)
            f1 = np.where(m, d, f1)
    return f1, f2, cid


def blur(h, k):
    """Periodic gaussian blur through the FFT."""
    n = h.shape[0]
    f = np.fft.fftfreq(n)
    g = np.exp(-2 * (np.pi * k) ** 2 * f ** 2)
    return np.real(np.fft.ifft2(np.fft.fft2(h) * g[:, None] * g[None, :])).astype(np.float32)


def col(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], np.float32) / 255


def mix(a, b, t):
    t = np.clip(t, 0, 1)
    return a * (1 - t[..., None]) + b * t[..., None]


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def save(name, rgb, smooth, h, metres, depth):
    """h in 0..1 covers `depth` metres; the tile is `metres` wide, so normals are physically scaled."""
    n = h.shape[0]
    k = depth / (metres / n)
    dx, dy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * k, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * k
    l = 1 / np.sqrt(dx * dx + dy * dy + 1)
    N = np.stack([-dx * l, dy * l, l], -1)
    cav = np.clip((h - blur(h, n / 170)) * 1.2, -0.26, 0.14)        # cavity darkening, edge highlights
    cav2 = np.clip((h - blur(h, n / 45)) * 0.7, -0.2, 0.12)
    rgb = np.clip(rgb * (1 + cav + cav2)[..., None], 0, 1)
    a = np.clip(np.broadcast_to(smooth, h.shape), 0, 1)
    Image.fromarray((np.dstack([rgb, a]) * 255 + 0.5).astype(np.uint8), "RGBA").save(os.path.join(OUT, name + "_A.png"))
    Image.fromarray(((N * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8), "RGB").save(os.path.join(OUT, name + "_N.png"))
    print("wrote", name, flush=True)


def masonry(U, V, rows, wmin, wmax, seed, gap, warp=0.0, varrow=0.35):
    """Coursed stone: returns (distance to block edge in tile units, block id, local u, local v)."""
    r = np.random.default_rng(seed)
    hs = 1 + r.uniform(-varrow, varrow, rows)
    ys = np.concatenate([[0], np.cumsum(hs) / hs.sum()])
    U2 = U + fbm(U, V, 7, seed + 1, 3) * warp
    V2 = (V + fbm(U, V, 6, seed + 2, 3) * warp) % 1
    row = np.clip(np.searchsorted(ys, V2, side="right") - 1, 0, rows - 1)
    ed, bid, lu = np.zeros_like(U), np.zeros(U.shape, int), np.zeros_like(U)
    nid = 0
    for k in range(rows):
        ws = []
        while sum(ws) < 1:
            ws.append(r.uniform(wmin, wmax))
        ws = np.array(ws) / sum(ws)
        xs = np.concatenate([[0], np.cumsum(ws)])
        m = row == k
        u = (U2[m] + r.random()) % 1
        b = np.clip(np.searchsorted(xs, u, side="right") - 1, 0, len(ws) - 1)
        ed[m] = np.minimum(np.minimum(u - xs[b], xs[b + 1] - u), np.minimum(V2[m] - ys[k], ys[k + 1] - V2[m]))
        lu[m] = (u - xs[b]) / ws[b]
        bid[m] = nid + b
        nid += len(ws)
    return ed, bid, lu, (V2 - ys[row]) / (ys[row + 1] - ys[row]), nid


def stone_wall(n=2048):
    U, V = grid(n)
    ed, bid, lu, lv, nb = masonry(U, V, 13, 0.07, 0.19, 5, 0, 0.0035)
    r = np.random.default_rng(9)
    rough = fbm(U, V, 22, 31, 6, 0.6)
    pit = fbm(U, V, 70, 32, 3)
    ero = fbm(U, V, 9, 33, 4)
    e = ed * 5.0 + rough * 0.012 + np.clip(ero, 0, 1) * -0.012       # metres from the joint, chipped edges
    body = sstep(0.004, 0.030 + 0.02 * 0.5, e)
    tilt = (r.uniform(-1, 1, nb)[bid] * (lu - 0.5) + r.uniform(-1, 1, nb)[bid] * (lv - 0.5)) * 0.10
    lvl = r.uniform(-0.09, 0.09, nb)[bid]
    h = body * (0.72 + lvl + tilt) + rough * 0.10 * body + np.minimum(pit, 0) * 0.08 * body + fbm(U, V, 90, 34, 2) * 0.03
    chips = sstep(0.35, 0.6, fbm(U, V, 16, 35, 4)) * body
    h -= chips * 0.14
    hue = r.random(nb)[bid]
    val = r.normal(1, 0.075, nb)[bid]
    c = mix(np.broadcast_to(col("#8f8779"), U.shape + (3,)), col("#9b8f79"), sstep(0.45, 1.0, hue))
    c = mix(c, col("#84817a"), sstep(0.35, 0.0, hue))
    c = c * val[..., None] * (1 + rough * 0.10 + pit * 0.06)[..., None]
    c = mix(c, col("#b4a68c"), chips * 0.35)
    c = mix(c, col("#69645a") * (1 + pit[..., None] * 0.12), 1 - body)      # recessed lime mortar
    soot = sstep(0.05, 0.6, fbm(U, V, 3, 36, 5, 0.6))
    c = mix(c, c * col("#8d877e") * 1.25, soot * 0.6)
    lichen = sstep(0.42, 0.62, fbm(U, V, 12, 37, 5, 0.6)) * body
    c = mix(c, col("#a8a78e"), lichen * 0.35)
    save("StoneWall", c, 0.16 + body * 0.08 - lichen * 0.08, h, 5.0, 0.055)


def stone_trim(n=1024):
    U, V = grid(n)
    ed, bid, lu, lv, nb = masonry(U, V, 4, 0.28, 0.5, 15, 0, 0.001, 0.08)
    r = np.random.default_rng(19)
    rough, pit = fbm(U, V, 14, 41, 6, 0.6), fbm(U, V, 60, 42, 3)
    body = sstep(0.002, 0.012, ed * 2.5 + rough * 0.003)
    h = body * 0.75 + rough * 0.12 + np.minimum(pit, 0.1) * 0.10 + fbm(U, V, 7, 44, 3) * 0.08
    c = np.broadcast_to(col("#aba08a"), U.shape + (3,)) * r.normal(1, 0.045, nb)[bid][..., None] * (1 + rough * 0.10 + pit * 0.05)[..., None]
    c = mix(c, col("#7a7468"), (1 - body) * 0.7)
    c = mix(c, col("#6f6a60"), sstep(0.1, 0.65, fbm(U, V, 4, 45, 5, 0.6)) * 0.45)
    c = mix(c, col("#b7b49a"), sstep(0.4, 0.6, fbm(U, V, 10, 46, 5, 0.6)) * 0.3)
    save("StoneTrim", c, 0.2, h, 2.5, 0.022)


def slate(n=2048):
    U, V = grid(n)
    rows, r = 20, np.random.default_rng(51)
    vv = (1 - V) * rows                                             # V down the image = up the slope in UV
    wob = fbm(U, V, 30, 52, 3) * 0.06
    row = np.floor(vv + wob).astype(int) % rows
    lv = (vv + wob) % 1
    cols_ = 26
    uu = (U * cols_ + (row % 2) * 0.5 + r.uniform(-0.12, 0.12, rows)[row]) % cols_
    ci = np.floor(uu).astype(int)
    lu = uu - ci
    bid = row * cols_ + ci
    nb = rows * cols_
    R = lambda a, b: r.uniform(a, b, nb)[bid]
    side = np.minimum(lu, 1 - lu) + fbm(U, V, 60, 53, 2) * 0.02
    gap = sstep(0.012, 0.05, side)
    rough = fbm(U, V, 40, 54, 5, 0.6)
    cleave = fbm(U * 1, V, 18, 55, 4)
    # thick at the exposed lower edge, sliding under the course above
    h = gap * (0.30 + 0.55 * (1 - lv) * R(0.75, 1.1) + (lu - 0.5) * R(-0.14, 0.14)) + rough * 0.06 + cleave * 0.05 * gap
    edge = sstep(0.0, 0.07, lv + fbm(U, V, 50, 56, 3) * 0.03)
    h *= 0.35 + 0.65 * edge
    hue = r.random(nb)[bid]
    c = mix(np.broadcast_to(col("#4d5157"), U.shape + (3,)), col("#5d5650"), sstep(0.6, 1, hue))
    c = mix(c, col("#434b4c"), sstep(0.3, 0, hue))
    c = c * r.normal(1, 0.11, nb)[bid][..., None] * (1 + rough * 0.14 + cleave * 0.08)[..., None]
    c = mix(c, col("#1f2123"), (1 - gap) * 0.8)
    c = mix(c, col("#777a62"), sstep(0.35, 0.62, fbm(U, V, 14, 57, 5, 0.62)) * 0.4)
    c = mix(c, col("#4b5234"), sstep(0.3, 0.7, fbm(U, V, 5, 58, 5, 0.6)) * (1 - lv) * 0.0 + sstep(0.4, 0.7, fbm(U, V, 6, 59, 5)) * 0.35)
    save("RoofSlate", c, 0.34 + rough * 0.08, h, 4.0, 0.035)


def rock(n=2048):
    """Bedded, fractured cliff rock: tilted strata stepped like broken shelves, sparse joints, rough grain."""
    U, V = grid(n)
    w1, w2 = fbm(U, V, 3, 61, 6, 0.55), fbm(U, V, 4, 62, 6, 0.55)
    wu, wv = U + w1 * 0.05, V + w2 * 0.045
    bed = wv * 9 + fbm(U, V, 2, 60, 5, 0.5) * 1.1                        # nine beds per tile, whole number so it tiles
    bi = np.floor(bed).astype(int) % 9
    bf = bed - np.floor(bed)
    r = np.random.default_rng(67)
    prot = r.uniform(-1, 1, 9)
    shelf = prot[bi] * sstep(0, 0.12, bf) * sstep(1, 0.88, bf) * 0.14
    lam = fbm(wu * 1, (bed / 9 * 5) % 1, 10, 63, 4, 0.6)
    big = fbm(wu, wv, 3, 64, 7, 0.58, True)
    f1, f2, gid = worley(wu + w2 * 0.05, wv * 1.0 + w1 * 0.03, 7, 65)
    facet = r.uniform(-1, 1, 49)[gid]
    jm = sstep(-0.1, 0.35, fbm(U, V, 4, 66, 4))                            # joints appear only in places
    joint = (1 - sstep(0.0, 0.05, f2 - f1 + np.abs(fbm(U, V, 30, 68, 4)) * 0.05)) * jm
    fine = fbm(U, V, 36, 69, 6, 0.65)
    seam = (1 - sstep(0.0, 0.10, np.minimum(bf, 1 - bf))) * sstep(-0.3, 0.3, fbm(U, V, 5, 73, 4))
    h = 0.5 + shelf + big * 0.20 + facet * 0.05 + lam * 0.10 + fine * 0.10 - joint * 0.16 - seam * 0.14
    c = mix(np.broadcast_to(col("#6f675c"), U.shape + (3,)), col("#93866f"), sstep(-0.35, 0.55, prot[bi] * 0.4 + lam * 0.6 + fine * 0.3))
    c = mix(c, col("#57534d"), sstep(0.05, 0.6, fbm(U, V, 4, 70, 6, 0.6)) * 0.6)
    c = mix(c, col("#8a6c4e"), sstep(0.2, 0.7, fbm(U, V, 5, 71, 6, 0.6)) * 0.4)
    c = c * (1 + fine * 0.22 + facet * 0.05 + big * 0.12)[..., None]
    c = mix(c, col("#39342d"), joint * 0.5 + seam * 0.4)
    c = mix(c, col("#a3a189"), sstep(0.38, 0.6, fbm(U, V, 14, 72, 5, 0.62)) * 0.35)
    save("Rock", c, 0.17 + fine * 0.05, h, 8.0, 0.34)


def flagstones(n=2048):
    U, V = grid(n)
    ed, bid, lu, lv, nb = masonry(U, V, 8, 0.09, 0.22, 75, 0, 0.004, 0.3)
    r = np.random.default_rng(76)
    rough, fine = fbm(U, V, 14, 77, 5, 0.55), fbm(U, V, 80, 78, 3)
    body = sstep(0.006, 0.04, ed * 6 + rough * 0.012)
    h = body * (0.75 + r.uniform(-0.08, 0.08, nb)[bid] + (lu - 0.5) * r.uniform(-0.1, 0.1, nb)[bid]) + rough * 0.09 * body + fine * 0.04
    c = np.broadcast_to(col("#8d8575"), U.shape + (3,)) * r.normal(1, 0.09, nb)[bid][..., None] * (1 + rough * 0.12 + fine * 0.07)[..., None]
    c = mix(c, col("#4d4a38"), (1 - body) * 0.9)
    c = mix(c, col("#56603a"), (1 - sstep(0.0, 0.10, ed * 6)) * sstep(-0.1, 0.4, fbm(U, V, 5, 79, 4)) * 0.8)
    wet = sstep(0.15, 0.55, fbm(U, V, 3, 80, 4))
    save("Flagstones", c * (1 - wet * 0.14)[..., None], 0.2 + body * 0.10 + wet * 0.22, h, 6.0, 0.035)


def wood(name, base, dark, seed, n=1024):
    U, V = grid(n)
    pl, r = 9, np.random.default_rng(seed)
    xs = np.concatenate([[0], np.cumsum(r.uniform(0.8, 1.25, pl))])
    xs /= xs[-1]
    p = np.clip(np.searchsorted(xs, U, side="right") - 1, 0, pl - 1)
    ed = np.minimum(U - xs[p], xs[p + 1] - U)
    off = r.random(pl)[p]
    grain = fbm(U * 1.0, (V * 0.125 * 1 + off) % 1, 48, seed + 1, 4, 0.6)
    ring = np.sin((U * 60 + fbm(U, (V + off) % 1, 4, seed + 2, 3) * 5 + off * 9) * 2 * np.pi * 0.5)
    gap = sstep(0.0015, 0.006, ed)
    h = gap * (0.7 + r.uniform(-0.1, 0.1, pl)[p]) + grain * 0.14 + ring * 0.04
    c = mix(np.broadcast_to(col(base), U.shape + (3,)), col(dark), sstep(-0.2, 0.5, grain) * 0.6 + ring * 0.1)
    c = c * r.normal(1, 0.1, pl)[p][..., None]
    c = mix(c, col("#7d776c"), sstep(0.1, 0.6, fbm(U, V, 5, seed + 5, 4)) * 0.3)         # silvered by weather
    save(name, c * (0.35 + 0.65 * gap)[..., None], 0.2 + grain * 0.06, h, 2.0, 0.012)


def windows(n=1024):
    """Leaded quarries, 1.6 m tile: one warm-lit, one dark and reflective."""
    U, V = grid(n)
    k = 7
    a, b = (U * k + V * k) , (U * k - V * k)
    wob = fbm(U, V, 10, 81, 3) * 0.02
    la, lb = (a + wob) % 1, (b + wob) % 1
    ed = np.minimum(np.minimum(la, 1 - la), np.minimum(lb, 1 - lb))
    ia, ib = np.floor(a + wob).astype(int) % (2 * k), np.floor(b + wob).astype(int) % (2 * k)
    r = np.random.default_rng(82)
    q = r.random((2 * k, 2 * k))[ia, ib]
    q2 = r.random((2 * k, 2 * k, 2))[ia, ib]
    bars = np.minimum(np.abs(((V * 2) % 1) - 0.5), 1)
    lead = np.maximum(1 - sstep(0.05, 0.085, ed), 1 - sstep(0.018, 0.028, bars))
    seeds = fbm(U, V, 24, 83, 4)
    h = 0.4 + lead * 0.5 + (1 - lead) * ((la - 0.5) * (q2[..., 0] - 0.5) + (lb - 0.5) * (q2[..., 1] - 0.5)) * 0.5 + seeds * 0.03
    cloud = fbm(U, V, 2, 84, 4)
    warm = mix(np.broadcast_to(col("#d9822f"), U.shape + (3,)), col("#ffd08a"), 0.45 + cloud * 0.9 + (q - 0.5) * 0.5)
    warm = warm * (0.62 + q * 0.38 + seeds * 0.10)[..., None]
    warm = mix(warm, col("#a8432a"), (q > 0.93) * 0.6)
    warm = mix(warm, col("#1a1512"), lead)
    save("WindowLit", warm, 0.82 - lead * 0.45, h, 1.6, 0.010)
    dk = mix(np.broadcast_to(col("#141a20"), U.shape + (3,)), col("#33424b"), q * 0.8 + cloud * 0.3)
    dk = mix(dk, col("#2c3a2e"), (q > 0.88) * 0.7)
    dk = mix(dk, col("#24211e"), lead)
    save("WindowDark", dk, 0.93 - lead * 0.55, h, 1.6, 0.010)


def grass(n=2048):
    U, V = grid(n)
    a, b, c_ = fbm(U, V, 4, 91, 6, 0.55), fbm(U, V, 40, 92, 4, 0.6), fbm(U, V, 130, 93, 3, 0.7)
    f1, f2, gid = worley(U + b * 0.004, V + c_ * 0.004, 90, 94)
    tuft = 1 - sstep(0, 0.75, f1)
    tone = np.random.default_rng(95).random(8100)[gid]
    h = 0.35 + tuft * 0.35 + c_ * 0.25 + b * 0.1
    c = mix(np.broadcast_to(col("#4b5628"), U.shape + (3,)), col("#78793c"), sstep(-0.4, 0.5, a + (tone - 0.5) * 0.7))
    c = mix(c, col("#8f8650"), sstep(0.15, 0.7, fbm(U, V, 7, 96, 5) + (tone - 0.5) * 0.4) * 0.55)
    c = mix(c, col("#39421f"), sstep(0.1, 0.7, b) * 0.4)
    c = c * (0.90 + tuft * 0.10 + c_ * 0.14)[..., None]
    c = mix(c, col("#5c4c36"), sstep(0.45, 0.65, fbm(U, V, 9, 97, 5, 0.6)) * 0.5)
    save("Grass", c, 0.06 + c_ * 0.02, h, 8.0, 0.035)


def forest_floor(n=2048):
    U, V = grid(n)
    h, c = 0.2 + fbm(U, V, 6, 101, 6, 0.55) * 0.2, np.broadcast_to(col("#4a3a28"), U.shape + (3,)).copy()
    for i, (per, pal) in enumerate(((60, "#6b4c2c"), (75, "#7b5f38"), (95, "#5a4a30"))):       # leaf litter in layers
        f1, f2, gid = worley(U + fbm(U, V, 20, 110 + i, 3) * 0.008, V, per, 120 + i)
        t = np.random.default_rng(130 + i).random(per * per)[gid]
        m = (t > 0.45) * sstep(0.02, 0.10, f2 - f1)
        h = np.maximum(h, m * (0.35 + 0.25 * t + (0.5 - f1) * 0.15))
        c = mix(c, col(pal) * (0.7 + t[..., None] * 0.6), m * 0.9)
    moss = sstep(0.05, 0.4, fbm(U, V, 5, 140, 6, 0.6))
    fine = fbm(U, V, 120, 141, 3, 0.7)
    c = mix(c, col("#4c5a28") * (1 + fine[..., None] * 0.35), moss * 0.8)
    save("ForestFloor", c * (1 + fine * 0.12)[..., None], 0.12, h + moss * fine * 0.15, 6.0, 0.07)


def gravel(n=2048):
    U, V = grid(n)
    h, c = np.full(U.shape, 0.1, np.float32) + fbm(U, V, 8, 151, 5) * 0.08, np.broadcast_to(col("#6f6350"), U.shape + (3,)).copy()
    for i, (per, amp) in enumerate(((110, 0.28), (60, 0.5), (34, 0.75))):
        f1, f2, gid = worley(U, V, per, 160 + i)
        t = np.random.default_rng(170 + i).random(per * per)
        rad = 0.28 + 0.22 * t[gid]
        m = (t[gid] > (0.15, 0.45, 0.78)[i]) * sstep(rad, rad * 0.75, f1)
        hh = amp * np.sqrt(np.clip(1 - (f1 / rad) ** 2, 0, 1))
        pal = mix(np.broadcast_to(col("#8a7f6d"), U.shape + (3,)), col("#aa9c82"), t[gid]) * (0.75 + 0.4 * ((t[gid] * 7.3) % 1))[..., None]
        up = (hh > h) * m
        c = mix(c, pal, up)
        h = np.where(up > 0.3, np.maximum(h, hh), h)
    dust = sstep(0.0, 0.6, fbm(U, V, 4, 180, 5))
    c = mix(c, col("#7d6f58"), dust * 0.45)
    save("Gravel", c * (1 + fbm(U, V, 90, 181, 3) * 0.12)[..., None], 0.15, h, 4.0, 0.05)


JOBS = [(stone_wall,), (stone_trim,), (slate,), (rock,), (flagstones,), (wood, "Wood", "#8a6a48", "#5a4028", 201), (wood, "WoodDark", "#57402d", "#2f2219", 221),
        (windows,), (grass,), (forest_floor,), (gravel,)]


def run(i):
    JOBS[i][0](*JOBS[i][1:])


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    sel = [i for i, j in enumerate(JOBS) if len(sys.argv) < 2 or j[0].__name__ in sys.argv[1:]]
    with ProcessPoolExecutor(6) as ex:
        list(ex.map(run, sel))
