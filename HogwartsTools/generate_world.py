"""
Hogwarts world generator.

Reads Assets/Hogwarts/Map/HogwartsLayout.json (the single blueprint) and writes:
  Assets/Hogwarts/Terrain/heights.bytes   float32 [heightRes x heightRes], rows = +Z, metres
  Assets/Hogwarts/Terrain/splat.bytes     uint8 RGBA [splatRes x splatRes], rows = +Z
                                          R grass, G forest floor, B rock, A path/sand
  Assets/Hogwarts/Terrain/trees.csv       x,z,type,scale,rotation  (type 0 pine,1 oak,2 fir,3 bush)
  Assets/Hogwarts/Map/Hogwarts_TopDown_Map.png        (4400 px, the blueprint map)
  Assets/Hogwarts/Map/Hogwarts_TopDown_Map_2048.png   (preview)

Because terrain, vegetation and map all come from the same data, the 3D scene and the
map line up exactly.
"""
import json, math, os, sys, csv
import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
LAYOUT = os.path.join(ROOT, "Assets/Hogwarts/Map/HogwartsLayout.json")
HD = "--hd" in sys.argv        # landscape for Hogwarts_VR_HD.unity: same layout, eroded rock, denser forest; written next to it, no map
TERR_DIR = os.path.join(ROOT, "Assets/Hogwarts/HD/Terrain" if HD else "Assets/Hogwarts/Terrain")
MAP_DIR = os.path.join(ROOT, "Assets/Hogwarts/Map")
os.makedirs(TERR_DIR, exist_ok=True)

L = json.load(open(LAYOUT))

def chaikin(pts, it=3):
    for _ in range(it):
        out = []
        for i in range(len(pts)):
            a = pts[i]; b = pts[(i + 1) % len(pts)]
            out.append([a[0] * 0.75 + b[0] * 0.25, a[1] * 0.75 + b[1] * 0.25])
            out.append([a[0] * 0.25 + b[0] * 0.75, a[1] * 0.25 + b[1] * 0.75])
        pts = out
    return pts

for key in ("lake", "forest", "castlePlateau"):
    L[key] = chaikin(L[key], 3 if key != "castlePlateau" else 2)
for _lg in L.get("ledges", []):
    _lg["points"] = chaikin(_lg["points"], 2)
W = L["world"]
SIZE = W["size"]; HALF = SIZE / 2
HN = W["heightRes"]; SN = W["splatRes"]
WATER = W["waterLevel"]; CASTLE = W["castleLevel"]
rng = np.random.default_rng(1977)

# ---------------------------------------------------------------- helpers
def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)

def grid(n):
    c = np.linspace(-HALF, HALF, n)
    X, Z = np.meshgrid(c, c)  # rows = z ascending
    return X, Z

def value_noise(X, Z, cell, seed):
    r = np.random.default_rng(seed)
    n = int(SIZE / cell) + 4
    g = r.random((n, n)) * 2 - 1
    cx = (X + HALF) / cell + 1
    cz = (Z + HALF) / cell + 1
    return ndimage.map_coordinates(g, [cz, cx], order=3, mode="nearest")

def fbm(X, Z, cell, octaves, seed, gain=0.5):
    total = np.zeros_like(X); amp = 1.0; norm = 0
    for o in range(octaves):
        total += amp * value_noise(X, Z, cell / (2 ** o), seed + o * 31)
        norm += amp; amp *= gain
    return total / norm

def ridged(X, Z, cell, octaves, seed):
    total = np.zeros_like(X); amp = 1.0; norm = 0
    for o in range(octaves):
        n = 1 - np.abs(value_noise(X, Z, cell / (2 ** o), seed + o * 17))
        total += amp * n * n; norm += amp; amp *= 0.5
    return total / norm

def to_px(x, z, n):
    """world -> fractional pixel in an n x n grid covering the world (row 0 = z min)"""
    return (np.asarray(x) + HALF) / SIZE * (n - 1), (np.asarray(z) + HALF) / SIZE * (n - 1)

def poly_mask(points, n, supersample=1):
    img = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(img)
    pts = [tuple(v) for v in zip(*to_px([p[0] for p in points], [p[1] for p in points], n))]
    d.polygon(pts, fill=255)
    return np.array(img) > 127  # row index = z pixel (row 0 = z min, since we used z px directly)

def signed_dist(mask, cell):
    inside = ndimage.distance_transform_edt(mask) * cell
    outside = ndimage.distance_transform_edt(~mask) * cell
    return outside - inside  # negative inside

def polyline_dist(points, n, cell):
    img = Image.new("L", (n, n), 255)
    d = ImageDraw.Draw(img)
    pts = [tuple(v) for v in zip(*to_px([p[0] for p in points], [p[1] for p in points], n))]
    d.line(pts, fill=0, width=1)
    return ndimage.distance_transform_edt(np.array(img) > 0) * cell

def paths_dist(paths, n, cell):
    """distance to the nearest path edge (negative inside path)"""
    best = np.full((n, n), 1e9)
    for p in paths:
        dd = polyline_dist(p["pts"], n, cell) - p["w"] / 2
        best = np.minimum(best, dd)
    return best

# ---------------------------------------------------------------- heightmap
def mesa_d(ms, X, Z):
    """Normalised distance from a mesa centre, with a ragged, buttressed outline (not a round cake)."""
    dx, dz = (X - ms["x"]) / ms["r"], (Z - ms["z"]) / (ms["r"] * 0.72)
    return np.hypot(dx, dz) + fbm(X, Z, 120, 3, 141) * 0.35 + fbm(X, Z, 32, 2, 142) * 0.12


def warped_crag(X, Z, cell, seed):
    """Ridged rock relief with a warped domain: broken buttresses and gullies instead of smooth folds."""
    wx = X + fbm(X, Z, cell * 1.6, 3, seed + 1) * cell * 0.55
    wz = Z + fbm(X, Z, cell * 1.6, 3, seed + 2) * cell * 0.55
    fold = lambda a: np.where(a > HALF, 2 * HALF - a, np.where(a < -HALF, -2 * HALF - a, a))
    return ridged(fold(wx), fold(wz), cell, 6, seed)


def erode(h, mask, drops=420000, steps=70, seed=5):
    """Vectorised droplet erosion (carves gullies, lays scree and fans) weighted by mask (0 = leave untouched)."""
    r = np.random.default_rng(seed); n = h.shape[0]; cell = SIZE / (n - 1)
    h = h.astype(np.float64).copy(); prob = (mask ** 0.7).ravel(); prob /= prob.sum()
    for batch in range(14):
        k = r.choice(prob.size, drops // 14, p=prob)
        pz, px = (k // n) + r.random(k.size), (k % n) + r.random(k.size)
        dx = np.zeros(k.size); dz = np.zeros(k.size); vel = np.ones(k.size); wat = np.ones(k.size); sed = np.zeros(k.size)
        for _ in range(steps):
            ix, iz = np.clip(px.astype(int), 0, n - 2), np.clip(pz.astype(int), 0, n - 2); fx, fz = px - ix, pz - iz
            a, b, c, d = h[iz, ix], h[iz, ix + 1], h[iz + 1, ix], h[iz + 1, ix + 1]
            gx = (b - a) * (1 - fz) + (d - c) * fz; gz = (c - a) * (1 - fx) + (d - b) * fx
            h0 = a * (1 - fx) * (1 - fz) + b * fx * (1 - fz) + c * (1 - fx) * fz + d * fx * fz
            dx = dx * 0.25 - gx * 0.75; dz = dz * 0.25 - gz * 0.75
            l = np.hypot(dx, dz) + 1e-9; dx /= l; dz /= l
            qx, qz = np.clip(px + dx, 0, n - 1.001), np.clip(pz + dz, 0, n - 1.001)
            jx, jz = qx.astype(int), qz.astype(int); ux, uz = qx - jx, qz - jz
            h1 = h[jz, jx] * (1 - ux) * (1 - uz) + h[jz, jx + 1] * ux * (1 - uz) + h[jz + 1, jx] * (1 - ux) * uz + h[jz + 1, jx + 1] * ux * uz
            dh = h1 - h0
            cap = np.maximum(-dh / cell, 0.02) * vel * wat * 5.0
            dep = np.where(dh > 0, np.minimum(dh, sed), np.where(sed > cap, (sed - cap) * 0.12, -np.minimum((cap - sed) * 0.28, -dh)))
            m = mask[iz, ix]; dep = dep * m
            for oz, ox, w in ((0, 0, (1 - fx) * (1 - fz)), (0, 1, fx * (1 - fz)), (1, 0, (1 - fx) * fz), (1, 1, fx * fz)):
                np.add.at(h, (iz + oz, ix + ox), dep * w * 0.6)
            sed = np.maximum(sed - dep, 0); vel = np.sqrt(np.maximum(vel * vel - dh * 0.35, 0.05)).clip(0, 4); wat *= 0.975
            px, pz = qx, qz
    sm = ndimage.gaussian_filter(h, 0.8)                         # droplets leave single-cell spikes
    return h * (1 - mask) + (sm * 0.7 + h * 0.3) * mask


def build_heights():
    X, Z = grid(HN)
    cell = SIZE / (HN - 1)
    h = 36 + fbm(X, Z, 420, 4, 11) * 9 + fbm(X, Z, 110, 3, 23) * 2.5
    # mountains ring
    r = np.hypot(X, Z - 80)
    rn = r + fbm(X, Z, 520, 3, 41) * 190
    m = smoothstep(860, 1450, rn)
    if HD:
        h += m * (120 + 130 * fbm(X, Z, 600, 2, 53)) + m * (warped_crag(X, Z, 420, 61) - 0.35) * 330
        wild = m.copy()
    else:
        h += m * (185 + 120 * fbm(X, Z, 600, 2, 53)) + m * ridged(X, Z, 300, 5, 61) * 120
    # hills
    for hl in L["hills"]:
        d2 = ((X - hl["x"]) ** 2 + (Z - hl["z"]) ** 2) / (hl["r"] ** 2)
        h += hl["h"] * np.exp(-d2 * 2.2)
    # tall rocky peaks (ridged, so the slopes read as rock)
    for pk in L.get("peaks", []):
        d2 = ((X - pk["x"]) ** 2 + (Z - pk["z"]) ** 2) / (pk["r"] ** 2)
        g = np.exp(-d2 * 2.0)
        if HD:
            h += pk["h"] * g * (0.35 + 1.0 * warped_crag(X, Z, 210, 131)) + smoothstep(0.05, 0.5, g) * warped_crag(X, Z, 60, 137) * 34
            wild = np.maximum(wild, smoothstep(0.02, 0.25, g))
        else:
            h += pk["h"] * g * (0.7 + 0.6 * ridged(X, Z, 90, 4, 131)) + g * ridged(X, Z, 35, 3, 137) * 25
    # flat-topped mesas with layered, stepped flanks
    for ms in L.get("mesas", []):
        d = mesa_d(ms, X, Z)
        if HD:                                                   # broken rock massif with a wooded, uneven crown
            p = smoothstep(1.5, 0.25, d)
            crag = warped_crag(X, Z, 130, 143)
            h += ms["h"] * 0.8 * p * (0.45 + 0.75 * crag) + smoothstep(0.1, 0.5, p) * (warped_crag(X, Z, 38, 147) - 0.5) * 22
            wild = np.maximum(wild, smoothstep(0.05, 0.35, p))
            continue
        p = np.clip((1.05 - d) / 0.35, 0, 1)                     # 0 outside, 1 on the top
        steps = np.floor(p * 5 + fbm(X, Z, 25, 2, 143) * 0.3) / 5
        prof = np.clip(steps * 0.8 + p * 0.2, 0, 1) ** 0.8
        h = np.maximum(h, ms["h"] * prof + fbm(X, Z, 20, 2, 147) * 2 * prof)
    if HD:
        h = erode(h, np.clip(wild, 0, 1))
    # micro detail
    h += fbm(X, Z, 35, 3, 71) * 0.9
    # flats
    for f in L["flats"]:
        d = np.hypot(X - f["x"], Z - f["z"])
        if f["blend"] <= 0:
            w = (d < f["r"]).astype(float)
        else:
            w = 1 - smoothstep(f["r"], f["r"] + f["blend"], d)
        h = h * (1 - w) + f["h"] * w
        if HD and f["name"] == "Overlook":                       # keep the view open: the hilltop never rises above the terrace
            h = np.where(d > f["r"], np.minimum(h, f["h"] - 0.6 - np.clip(d - f["r"], 0, 60) * 0.10 + np.clip(d - 78, 0, 1e4) * 2), h)
    # lake
    lake = poly_mask(L["lake"], HN)
    sdl = signed_dist(lake, cell)
    if HD:
        sdl = ndimage.gaussian_filter(sdl, 3) + fbm(X, Z, 28, 3, 83) * 2.2          # natural waterline instead of grid steps
    depth = np.clip(-sdl / 110, 0, 1)
    lake_h = WATER - 1.0 - (depth ** 0.7) * 15 + fbm(X, Z, 60, 2, 81) * 0.8
    bank = (WATER + 0.9 + sdl * 0.04) * (1 - smoothstep(0, 75, sdl)) + h * smoothstep(0, 75, sdl)
    h = np.where(sdl < 0, np.minimum(lake_h, WATER - 0.6), bank)
    for il in L.get("islets", []):
        d = np.hypot(X - il["x"], Z - il["z"]) / il["r"] + fbm(X, Z, 6, 2, 151) * 0.25
        bump = WATER - 2 + (il["h"] + 2) * np.clip(1 - d, 0, 1) ** 0.6 + fbm(X, Z, 3, 2, 153) * 0.8 * (d < 1)
        h = np.where(d < 1.4, np.maximum(h, bump), h)
    # ravine
    rv = L["ravine"]
    dr = polyline_dist(rv["points"], HN, cell)
    carve = rv["bottom"] + np.maximum(dr - 5, 0) ** 1.35 * 0.85 + fbm(X, Z, 40, 2, 91) * 1.5
    h = np.minimum(h, carve)
    # castle plateau with rocky cliff falloff, then the lower rock ledges (east wing)
    for pts, top in [(L["castlePlateau"], CASTLE)] + [(lg["points"], lg["h"]) for lg in L.get("ledges", [])]:
        h = apply_plateau(h, pts, top, X, Z, cell)
    sdc = signed_dist(plateau_mask(HN), cell)
    # bridge landings: keep ground under bridge ends close to deck heights
    for b in L["bridges"]:
        if b["type"] == "stairs" or b.get("noLanding"):
            continue
        for end in (b["to"],):
            d = np.hypot(X - end[0], Z - end[1])
            ww = 1 - smoothstep(10, 40, d)
            h = h * (1 - ww) + (end[2] - 0.4) * ww
    return np.clip(h, 0, W["maxHeight"] - 1).astype(np.float32), sdl, dr, sdc


def plateau_mask(n):
    m = poly_mask(L["castlePlateau"], n)
    for lg in L.get("ledges", []):
        m |= poly_mask(lg["points"], n)
    return m


def apply_plateau(h, pts, top, X, Z, cell):
    cm = poly_mask(pts, HN)
    sdc = signed_dist(cm, cell)
    # steep, ledged rock faces (reads as a crag the castle grows out of) instead of a grassy mound
    rock = fbm(X, Z, 18, 3, 101)
    jag = fbm(X, Z, 7, 2, 103)
    # sheer drop just outside the plateau edge: the Blender cliff wall (blender_cliffs.py) forms the rock face
    width = np.clip(2.5 + rock * 1.0, 1.5, 4.0)
    inset = 5.5 if HD else 1.5                                   # HD: drop behind the Blender cliff face, never through it
    t = np.clip((sdc + inset) / width, 0, 1)
    ledges = np.floor(t * 4 + jag * 0.8) / 4            # 3-4 stepped ledges down the face
    t = np.where(t >= 1, 1.0, np.clip(t * 0.55 + ledges * 0.45, 0, 1))   # ledges only inside the band
    w = 1 - t ** 0.6
    h = h * (1 - w) + (top - 0.3) * w + (w * (1 - w) * 4) * (rock * 4 + jag * 2)
    h = np.where(sdc < -inset, top - (0.8 if HD else 0.3), h)
    if HD:
        h = np.where((sdc > -inset + 4) & (sdc < 6), np.minimum(h, top - 12), h)
    return h

# ---------------------------------------------------------------- splat
def build_splat(H, X, Z):
    cell = SIZE / (SN - 1)
    gy, gx = np.gradient(H, cell)
    slope = np.degrees(np.arctan(np.hypot(gx, gy)))
    lake = poly_mask(L["lake"], SN)
    sdl = signed_dist(lake, cell)
    forest = poly_mask(L["forest"], SN)
    sdf = signed_dist(forest, cell)
    pd = paths_dist(L["paths"], SN, cell)
    sdc = signed_dist(plateau_mask(SN), cell)
    n1 = fbm(X, Z, 70, 3, 201)
    n2 = fbm(X, Z, 25, 2, 211)

    rock = smoothstep(24, 36, slope + n2 * 6) + smoothstep(250, 330, H + n1 * 40)
    # bare layered rock on mesa flanks and on the tall peak
    if HD:                                                       # rock only where it is steep or high; grass and forest climb the rest
        hp = H - ndimage.gaussian_filter(H, 6)
        rock = smoothstep(31, 43, slope + n2 * 7 + hp * 1.2) + smoothstep(300, 380, H + n1 * 60 + hp * 4) * 0.9
    for ms in [] if HD else L.get("mesas", []):
        d = mesa_d(ms, X, Z)
        rock = np.maximum(rock, smoothstep(0.66, 0.74, d) * (1 - smoothstep(1.04, 1.12, d)))
    for pk in [] if HD else L.get("peaks", []):
        g = np.exp(-((X - pk["x"]) ** 2 + (Z - pk["z"]) ** 2) / (pk["r"] ** 2) * 2.0)
        rock = np.maximum(rock, smoothstep(0.1, 0.3, g + n1 * 0.12))
    rock = np.clip(rock, 0, 1)
    sand = (1 - smoothstep(1.5, 7 + n2 * 3, sdl)) * (1 - smoothstep(25, 30, slope))
    path = 1 - smoothstep(-0.8, 1.2 + n2 * 0.6, pd)
    if HD:
        path *= 1 - smoothstep(26, 36, slope)
    plateau = 1 - smoothstep(-6, 2, sdc)
    gravel = np.clip(np.maximum.reduce([sand, path, plateau * 0.85]), 0, 1)
    ffloor = (1 - smoothstep(-40, 30 + n1 * 30, sdf)) * 0.9
    ffloor = np.maximum(ffloor, smoothstep(0.25, 0.6, n1) * 0.55)
    ffloor *= (1 - smoothstep(330, 420, H))

    a = gravel
    b = rock * (1 - a)
    g = ffloor * (1 - a) * (1 - b)
    r = np.clip(1 - a - b - g, 0, 1)
    s = r + g + b + a + 1e-6
    out = np.stack([r / s, g / s, b / s, a / s], -1)
    return (out * 255).round().astype(np.uint8), slope, sdl, sdf, pd, sdc

# ---------------------------------------------------------------- trees
def build_trees(H, slope, sdl, sdf, pd, sdc):
    cell = SIZE / (SN - 1)
    dr = polyline_dist(L["ravine"]["points"], SN, cell)

    def sample(arr, x, z):
        px, pz = to_px(x, z, arr.shape[0])
        return ndimage.map_coordinates(arr, [pz, px], order=1, mode="nearest")

    trees = []
    # candidate jittered grid
    for spacing, region in (((7.6, "forest"), (13.5, "grounds")) if HD else ((9.5, "forest"), (26.0, "grounds"))):
        xs = np.arange(-1450, 1450, spacing)
        X, Z = np.meshgrid(xs, xs)
        X = X + rng.uniform(-0.45, 0.45, X.shape) * spacing
        Z = Z + rng.uniform(-0.45, 0.45, Z.shape) * spacing
        X = X.ravel(); Z = Z.ravel()
        f = sample(sdf, X, Z)
        if region == "forest":
            keep = f < -6 + rng.uniform(-10, 10, X.shape)
            if HD:                                               # full density at the forest edge and round the paths, thinner where nobody can see in
                keep &= (f > -70) | (sample(pd, X, Z) < 60) | (rng.random(X.shape) < 0.42)
        else:
            clump = value_noise(X, Z, 140, 333)
            keep = (f > 0) & (clump > 0.28) & (rng.random(X.shape) < 0.75)
            # light scattering on lower mountain slopes
            r = np.hypot(X, Z - 80)
            if HD:                                               # woods climb the valley sides in stands, thinning upward; meadows keep their clumps
                stand = fbm(X, Z, 170, 3, 335)
                wood = smoothstep(-0.12, 0.22, stand + smoothstep(640, 900, r) * 0.28)
                near = np.minimum.reduce([np.hypot(X - ms["x"], Z - ms["z"]) / ms["r"] for ms in L["mesas"]] + [np.hypot(X - pk["x"], Z - pk["z"]) / pk["r"] for pk in L["peaks"]])
                dens = np.where((r > 640) | (near < 1.5), wood * 0.8, smoothstep(0.2, 0.5, clump) * 0.3)
                keep = (f > 0) & (rng.random(X.shape) < dens)
            else:
                keep |= (r > 820) & (rng.random(X.shape) < 0.35) & (f > 0)
        X, Z = X[keep], Z[keep]
        h = sample(H, X, Z); s = sample(slope, X, Z)
        ok = (sample(sdl, X, Z) > 5) & (sample(sdc, X, Z) > 18) & (sample(pd, X, Z) > 3.5) \
            & (sample(dr, X, Z) > 10) & (s < (40 if HD else 36)) & (h < (330 if HD else 300)) & (np.abs(X) < 1420) & (np.abs(Z) < 1420)
        # keep clear of sites
        for site in L["sites"]:
            rad = {"pitch": 125, "greenhouse": 30, "hut": 30, "stonecircle": 30, "gardens": 55,
                   "overlook": 32, "boathouse": 22}.get(site["type"], 25)
            ok &= np.hypot(X - site["x"], Z - site["z"]) > rad
        for f2 in L["flats"]:
            if f2["name"] in ("NorthGrounds",):
                ok &= np.hypot(X - f2["x"], Z - f2["z"]) > f2["r"] + 10
        # viewpoint sightline toward the castle stays open
        vx, vz = L["vr"]["start"]["x"], L["vr"]["start"]["z"]
        t = np.clip(((X - vx) * (0 - vx) + (Z - vz) * (0 - vz)) / (vx * vx + vz * vz), 0, 1)
        dline = np.hypot(X - (vx + t * (0 - vx)), Z - (vz + t * (0 - vz)))
        ok &= ~((dline < 60 + t * 60) & (t < 0.9))
        X, Z, h = X[ok], Z[ok], h[ok]
        for x, z, hh in zip(X, Z, h):
            if region == "forest":
                typ = rng.choice([0, 2, 2, 1], p=[0.25, 0.3, 0.25, 0.2])
                sc = rng.uniform(0.85, 1.35)
            else:
                typ = rng.choice([1, 0, 3], p=[0.55, 0.2, 0.25])
                sc = rng.uniform(0.75, 1.2)
            if HD and region == "grounds" and (math.hypot(x, z - 80) > 640 or hh > 75):
                typ = int(rng.choice([0, 2, 1], p=[0.45, 0.42, 0.13])); sc = rng.uniform(0.7, 1.25)
            if hh > 220:
                typ = 0
            trees.append((float(x), float(z), int(typ), float(sc), float(rng.uniform(0, 360))))
    return trees

# ---------------------------------------------------------------- map
MAP_EXT = 1150.0
MAP_PX = 4096
BORDER = 152
CANVAS = MAP_PX + 2 * BORDER
MPP = 2 * MAP_EXT / MAP_PX

def mp(x, z):
    return (BORDER + (x + MAP_EXT) / MPP, BORDER + (MAP_EXT - z) / MPP)

def font(name, size):
    return ImageFont.truetype(os.path.join("C:/Windows/Fonts", name), size)

def render_map(H, trees):
    print("rendering map...")
    xs = np.linspace(-MAP_EXT, MAP_EXT, MAP_PX)
    X, Z = np.meshgrid(xs, xs[::-1])  # image rows: north at top
    px, pz = to_px(X, Z, HN)
    h = ndimage.map_coordinates(H, [pz, px], order=1)
    cell = MPP
    gy, gx = np.gradient(h, cell)
    gy = -gy  # image rows go south
    slope = np.degrees(np.arctan(np.hypot(gx, gy)))
    # hillshade, light from north-west
    az, alt = math.radians(315), math.radians(42)
    sl = np.arctan(np.hypot(gx, gy))
    aspect = np.arctan2(gy, -gx)
    shade = np.sin(alt) * np.cos(sl) + np.cos(alt) * np.sin(sl) * np.cos(az - aspect)
    shade = np.clip(shade, 0, 1)

    lake = poly_mask(L["lake"], HN)
    sdl_full = signed_dist(lake, SIZE / (HN - 1))
    sdl = ndimage.map_coordinates(sdl_full, [pz, px], order=1)
    forest = poly_mask(L["forest"], HN)
    sdf = ndimage.map_coordinates(signed_dist(forest, SIZE / (HN - 1)), [pz, px], order=1)
    cm = poly_mask(L["castlePlateau"], HN)
    sdc = ndimage.map_coordinates(signed_dist(cm, SIZE / (HN - 1)), [pz, px], order=1)
    n = fbm(X, Z, 60, 3, 501)

    def lerp(a, b, t):
        t = t[..., None]
        return a * (1 - t) + b * t
    C = lambda hexs: np.array([int(hexs[i:i + 2], 16) for i in (1, 3, 5)], float)
    col = np.zeros(h.shape + (3,))
    col[:] = C("#86a95c")
    col = lerp(col, C("#9db567"), smoothstep(40, 90, h + n * 8))
    col = lerp(col, C("#7d9a55"), smoothstep(0.2, 0.6, n) * 0.5)
    col = lerp(col, C("#a99c7b"), smoothstep(130, 240, h))
    col = lerp(col, C("#8f8471"), smoothstep(28, 42, slope))
    col = lerp(col, C("#c6bfae"), smoothstep(290, 350, h))
    col = lerp(col, C("#f6f4ee"), smoothstep(355, 395, h + n * 25))
    col = lerp(col, C("#4f7a3e"), (1 - smoothstep(-30, 25, sdf)) * (1 - smoothstep(260, 330, h)) * 0.85)
    col = lerp(col, C("#d8c9a2"), (1 - smoothstep(0, 6, sdl)) * (sdl > 0))
    # castle plateau paving
    col = lerp(col, C("#cbbf9f"), 1 - smoothstep(-6, 0, sdc))
    # lighting
    lit = 0.62 + 0.55 * shade
    col = col * lit[..., None]
    # lake
    depth = np.clip(-sdl / 140, 0, 1)
    water = lerp(np.broadcast_to(C("#6fa8c6"), col.shape).copy(), C("#24537d"), depth ** 0.6)
    col = np.where((sdl < 0)[..., None], water, col)
    # shoreline ripple contours
    for d0, a in ((-10, 0.35), (-24, 0.22), (-42, 0.13)):
        band = np.exp(-((sdl - d0) / 1.6) ** 2)
        col = col * (1 - band[..., None] * a) + np.array([215, 235, 245]) * band[..., None] * a
    col = np.where((np.abs(sdl) < 1.4)[..., None], C("#3b5e6e"), col)
    img = Image.fromarray(np.clip(col, 0, 255).astype(np.uint8), "RGB")

    # place onto parchment canvas
    canvas = Image.new("RGB", (CANVAS, CANVAS), (236, 224, 192))
    pn = (fbm(*np.meshgrid(np.linspace(-1500, 1500, CANVAS // 4), np.linspace(-1500, 1500, CANVAS // 4)), 300, 3, 777) * 18).astype(np.int16)
    parch = np.array(canvas.resize((CANVAS // 4, CANVAS // 4))).astype(np.int16) + pn[..., None]
    canvas = Image.fromarray(np.clip(parch, 0, 255).astype(np.uint8)).resize((CANVAS, CANVAS), Image.BICUBIC)
    canvas.paste(img, (BORDER, BORDER))
    d = ImageDraw.Draw(canvas, "RGBA")

    def S(m):  # metres to px
        return m / MPP

    # ravine stream
    rv = [mp(*p) for p in L["ravine"]["points"]]
    d.line(rv, fill=(70, 120, 150, 255), width=int(S(3.5)), joint="curve")

    # trees as canopy dots
    print("  trees:", len(trees))
    tcol = {0: ((46, 84, 46), 4.2), 1: ((74, 112, 52), 5.2), 2: ((34, 70, 44), 4.8), 3: ((92, 128, 60), 2.4)}
    for x, z, t, s, _ in trees:
        if abs(x) > MAP_EXT or abs(z) > MAP_EXT:
            continue
        c, rad = tcol[t]
        rr = S(rad * s)
        cx, cy = mp(x, z)
        d.ellipse([cx - rr + rr * 0.35, cy - rr + rr * 0.35, cx + rr + rr * 0.35, cy + rr + rr * 0.35], fill=(20, 35, 20, 70))
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=c + (255,), outline=(c[0] // 2, c[1] // 2, c[2] // 2, 200))
        d.ellipse([cx - rr * 0.55, cy - rr * 0.6, cx - rr * 0.05, cy - rr * 0.1], fill=(min(c[0] + 40, 255), min(c[1] + 45, 255), min(c[2] + 30, 255), 160))

    # paths
    for p in L["paths"]:
        pts = [mp(*q) for q in p["pts"]]
        d.line(pts, fill=(120, 92, 52, 255), width=max(4, int(S(p["w"] + 2))), joint="curve")
    for p in L["paths"]:
        pts = [mp(*q) for q in p["pts"]]
        d.line(pts, fill=(226, 205, 150, 255), width=max(2, int(S(p["w"]))), joint="curve")

    draw_structures(d, S)
    draw_labels(canvas, d, S)
    draw_frame(canvas, d, S)
    return canvas

def rect_pts(x, z, w, dd, rot=0):
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    out = []
    for lx, lz in ((-w / 2, -dd / 2), (w / 2, -dd / 2), (w / 2, dd / 2), (-w / 2, dd / 2)):
        out.append((x + lx * c + lz * s, z - lx * s + lz * c))
    return out

SLATE = (78, 88, 108)
SLATE_L = (110, 122, 142)
SLATE_D = (54, 62, 80)
STONE = (200, 190, 168)

def shadow_poly(d, pts_world, S, off=2.5):
    pts = [mp(x + off, z - off) for x, z in pts_world]
    d.polygon(pts, fill=(25, 25, 30, 90))

def draw_wing(d, S, b):
    x, z, w, dd = b["x"], b["z"], b["w"], b["d"]
    off = b.get("h", 20) * 0.12
    shadow_poly(d, rect_pts(x, z, w, dd), S, off)
    if b.get("roof") == "crenel":
        d.polygon([mp(*p) for p in rect_pts(x, z, w, dd)], fill=STONE + (255,), outline=(90, 80, 70, 255))
        d.polygon([mp(*p) for p in rect_pts(x, z, w - 3, dd - 3)], fill=(168, 158, 138, 255))
        if b.get("gate"):
            d.rectangle([*mp(x - 3, z + dd / 2), *mp(x + 3, z - dd / 2)], fill=(120, 110, 95, 255))
        return
    long_x = w >= dd
    if long_x:
        a = rect_pts(x, z + dd / 4, w, dd / 2); bb = rect_pts(x, z - dd / 4, w, dd / 2)
        ridge = [mp(x - w / 2, z), mp(x + w / 2, z)]
    else:
        a = rect_pts(x - w / 4, z, w / 2, dd); bb = rect_pts(x + w / 4, z, w / 2, dd)
        ridge = [mp(x, z - dd / 2), mp(x, z + dd / 2)]
    d.polygon([mp(*p) for p in a], fill=SLATE_L + (255,))
    d.polygon([mp(*p) for p in bb], fill=SLATE_D + (255,))
    if b.get("roof") == "hip":
        cx, cz = x, z
        for corner in rect_pts(x, z, w, dd):
            d.line([mp(*corner), mp(cx, cz)], fill=(40, 46, 60, 255), width=2)
    d.line(ridge, fill=(160, 170, 185, 255), width=max(2, int(S(1.0))))
    d.polygon([mp(*p) for p in rect_pts(x, z, w, dd)], outline=(35, 40, 52, 255))
    # chimneys / dormers dots
    n = int(max(w, dd) // 14)
    for i in range(n):
        t = (i + 0.5) / n - 0.5
        px_ = x + (t * w if long_x else 0); pz_ = z + (0 if long_x else t * dd)
        cx_, cy_ = mp(px_, pz_)
        r = S(1.2)
        d.rectangle([cx_ - r, cy_ - r, cx_ + r, cy_ + r], fill=(150, 120, 100, 255))

def draw_rtower(d, S, b):
    x, z, r = b["x"], b["z"], b["r"]
    off = b["h"] * 0.12
    cx, cy = mp(x + off, z - off)
    rr = S(r)
    d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=(25, 25, 30, 90))
    cx, cy = mp(x, z)
    d.ellipse([cx - rr - 2, cy - rr - 2, cx + rr + 2, cy + rr + 2], fill=STONE + (255,))
    steps = 10
    for i in range(steps):
        t = 1 - i / steps
        k = 0.65 + 0.5 * (i / steps)
        c = tuple(int(v * k) for v in SLATE)
        o = (1 - t) * rr * 0.25
        d.ellipse([cx - rr * t - o, cy - rr * t - o, cx + rr * t - o, cy + rr * t - o], fill=c + (255,))
    d.ellipse([cx - 3, cy - 3, cx + 3, cy + 3], fill=(212, 175, 90, 255))

def draw_stower(d, S, b):
    x, z, w = b["x"], b["z"], b["w"]
    shadow_poly(d, rect_pts(x, z, w, w), S, b["h"] * 0.12)
    pts = [mp(*p) for p in rect_pts(x, z, w, w)]
    c = mp(x, z)
    shades = [SLATE_L, SLATE, SLATE_D, SLATE]
    for i in range(4):
        d.polygon([pts[i], pts[(i + 1) % 4], c], fill=shades[i] + (255,))
    d.polygon(pts, outline=(35, 40, 52, 255))
    d.ellipse([c[0] - 3, c[1] - 3, c[0] + 3, c[1] + 3], fill=(212, 175, 90, 255))
    if b.get("clock"):
        for dx, dz in ((0, w / 2), (0, -w / 2), (w / 2, 0), (-w / 2, 0)):
            p = mp(x + dx, z + dz)
            d.ellipse([p[0] - 5, p[1] - 5, p[0] + 5, p[1] + 5], fill=(240, 220, 160, 255), outline=(60, 50, 30, 255))

def draw_court(d, S, b):
    x, z, w, dd = b["x"], b["z"], b["w"], b["d"]
    d.polygon([mp(*p) for p in rect_pts(x, z, w, dd)], fill=(214, 204, 178, 255))
    # paving grid
    for i in range(1, int(w // 6)):
        xx = x - w / 2 + i * 6
        d.line([mp(xx, z - dd / 2), mp(xx, z + dd / 2)], fill=(190, 178, 150, 255), width=1)
    for i in range(1, int(dd // 6)):
        zz = z - dd / 2 + i * 6
        d.line([mp(x - w / 2, zz), mp(x + w / 2, zz)], fill=(190, 178, 150, 255), width=1)
    if b.get("arcade"):
        d.polygon([mp(*p) for p in rect_pts(x, z, w - 8, dd - 8)], fill=(110, 150, 80, 255), outline=(150, 140, 120, 255))
        d.line([mp(x - w / 2 + 4, z), mp(x + w / 2 - 4, z)], fill=(214, 204, 178, 255), width=int(S(2)))
        d.line([mp(x, z - dd / 2 + 4), mp(x, z + dd / 2 - 4)], fill=(214, 204, 178, 255), width=int(S(2)))
    if b.get("fountain"):
        cx, cy = mp(x, z); r = S(4.5)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(170, 160, 140, 255), outline=(100, 90, 80, 255), width=2)
        r2 = S(3.3)
        d.ellipse([cx - r2, cy - r2, cx + r2, cy + r2], fill=(90, 150, 185, 255))

def draw_wall(d, S, b):
    pts = [mp(*p) for p in b["points"]]
    d.line(pts, fill=(80, 72, 62, 255), width=int(S(4)) + 2, joint="curve")
    d.line(pts, fill=STONE + (255,), width=int(S(3)), joint="curve")
    for p in b["points"]:
        cx, cy = mp(*p); r = S(3.5)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=SLATE + (255,), outline=(40, 40, 50, 255))

def draw_structures(d, S):
    order = {"court": 0, "wall": 1, "wing": 2, "stower": 3, "rtower": 4}
    for b in sorted(L["castle"], key=lambda b: order[b["type"]]):
        {"court": draw_court, "wall": draw_wall, "wing": draw_wing, "stower": draw_stower, "rtower": draw_rtower}[b["type"]](d, S, b)
    for br in L["bridges"]:
        a, b2 = br["from"], br["to"]
        p0, p1 = mp(a[0], a[1]), mp(b2[0], b2[1])
        if br["type"] == "viaduct":
            d.line([p0, p1], fill=(70, 62, 55, 255), width=int(S(br["width"] + 2)))
            d.line([p0, p1], fill=STONE + (255,), width=int(S(br["width"])))
            steps = int(math.dist(a[:2], b2[:2]) // 14)
            for i in range(1, steps):
                t = i / steps
                x = a[0] + (b2[0] - a[0]) * t; z = a[1] + (b2[1] - a[1]) * t
                q0 = mp(x - br["width"] / 2 - 1.5, z); q1 = mp(x + br["width"] / 2 + 1.5, z)
                d.line([q0, q1], fill=(90, 80, 70, 255), width=3)
        elif br["type"] == "covered":
            d.line([p0, p1], fill=(60, 40, 25, 255), width=int(S(br["width"] + 2)))
            d.line([p0, p1], fill=(130, 88, 56, 255), width=int(S(br["width"])))
            d.line([p0, p1], fill=(170, 120, 80, 255), width=2)
        else:
            d.line([p0, p1], fill=(80, 70, 60, 255), width=int(S(br["width"] + 1.5)))
            d.line([p0, p1], fill=(205, 195, 175, 255), width=int(S(br["width"])))
            steps = int(math.dist(a[:2], b2[:2]) // 3)
            for i in range(steps):
                t = i / steps
                x = a[0] + (b2[0] - a[0]) * t; z = a[1] + (b2[1] - a[1]) * t
                dx, dz = b2[1] - a[1], -(b2[0] - a[0]); ln = math.hypot(dx, dz)
                dx, dz = dx / ln * br["width"] / 2, dz / ln * br["width"] / 2
                d.line([mp(x - dx, z - dz), mp(x + dx, z + dz)], fill=(150, 140, 120, 255), width=1)
    for s in L["sites"]:
        t = s["type"]
        x, z = s["x"], s["z"]
        if t == "greenhouse":
            pts = rect_pts(x, z, s["w"], s["d"], s.get("rot", 0))
            shadow_poly(d, pts, S, 1.2)
            d.polygon([mp(*p) for p in pts], fill=(190, 228, 220, 255), outline=(240, 245, 240, 255))
            long_x = s["w"] > s["d"]
            n = int(max(s["w"], s["d"]) // 2.5)
            for i in range(1, n):
                tt = i / n - 0.5
                if long_x:
                    d.line([mp(x + tt * s["w"], z - s["d"] / 2), mp(x + tt * s["w"], z + s["d"] / 2)], fill=(250, 252, 250, 255), width=1)
                else:
                    d.line([mp(x - s["w"] / 2, z + tt * s["d"]), mp(x + s["w"] / 2, z + tt * s["d"])], fill=(250, 252, 250, 255), width=1)
            if long_x:
                d.line([mp(x - s["w"] / 2, z), mp(x + s["w"] / 2, z)], fill=(255, 255, 255, 255), width=2)
            else:
                d.line([mp(x, z - s["d"] / 2), mp(x, z + s["d"] / 2)], fill=(255, 255, 255, 255), width=2)
        elif t == "hut":
            cx, cy = mp(x, z); r = S(5.5)
            d.ellipse([cx - r + 3, cy - r + 3, cx + r + 3, cy + r + 3], fill=(25, 25, 30, 90))
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(120, 84, 52, 255), outline=(60, 40, 25, 255), width=2)
            d.ellipse([cx - r * 0.5, cy - r * 0.5, cx + r * 0.5, cy + r * 0.5], fill=(150, 108, 70, 255))
            c2 = mp(x + 3.5, z + 2); d.rectangle([c2[0] - 4, c2[1] - 4, c2[0] + 4, c2[1] + 4], fill=(120, 110, 100, 255))
            for i in range(26):
                px_ = x + 12 + rng.uniform(-6, 9); pz_ = z - 16 + rng.uniform(-6, 6)
                c3 = mp(px_, pz_); rp = S(0.9)
                d.ellipse([c3[0] - rp, c3[1] - rp, c3[0] + rp, c3[1] + rp], fill=(232, 128, 30, 255))
            fence = rect_pts(x + 12, z - 16, 20, 14)
            d.polygon([mp(*p) for p in fence], outline=(110, 80, 50, 255))
        elif t == "boathouse":
            pts = rect_pts(x, z, 14, 22)
            shadow_poly(d, pts, S, 1.5)
            d.polygon([mp(*p) for p in rect_pts(x, z - 14, 4, 12)], fill=(150, 110, 70, 255))
            d.polygon([mp(*p) for p in rect_pts(x - 3.5, z, 7, 22)], fill=(122, 82, 50, 255))
            d.polygon([mp(*p) for p in rect_pts(x + 3.5, z, 7, 22)], fill=(95, 62, 38, 255))
            d.polygon([mp(*p) for p in pts], outline=(50, 32, 20, 255))
        elif t == "pitch":
            draw_pitch(d, S, s)
        elif t == "stonecircle":
            cx, cy = mp(x, z)
            for i in range(12):
                a = i / 12 * 2 * math.pi
                p = mp(x + math.cos(a) * s["r"], z + math.sin(a) * s["r"])
                r = S(1.6)
                d.rectangle([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=(150, 145, 135, 255), outline=(70, 65, 60, 255))
        elif t == "gardens":
            w, dd = s["w"], s["d"]
            d.polygon([mp(*p) for p in rect_pts(x, z, w, dd)], fill=(150, 175, 100, 255))
            for i in range(3):
                for j in range(2):
                    cx_ = x - w / 2 + (i + 0.5) * w / 3; cz_ = z - dd / 2 + (j + 0.5) * dd / 2
                    pts = rect_pts(cx_, cz_, w / 3 - 6, dd / 2 - 6)
                    d.polygon([mp(*p) for p in pts], fill=(70, 110, 55, 255), outline=(45, 75, 38, 255))
                    c = mp(cx_, cz_); r = S(2.5)
                    d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=(200, 90, 120, 255))
            c = mp(x, z); r = S(4)
            d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=(90, 150, 185, 255), outline=(180, 170, 150, 255), width=3)
        elif t == "overlook":
            c = mp(x, z); r = S(9)
            d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=(205, 195, 175, 255), outline=(90, 80, 70, 255), width=3)
            # view cone toward castle
            yaw = math.radians(L["vr"]["start"]["yaw"])
            for k in (-0.35, 0.35):
                ex = x + math.sin(yaw + k) * 120; ez = z + math.cos(yaw + k) * 120
                d.line([c, mp(ex, ez)], fill=(180, 40, 40, 200), width=3)
            star(d, c, S(6), (190, 40, 40, 255))

def star(d, c, r, fill):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((c[0] + math.cos(a) * rr, c[1] + math.sin(a) * rr))
    d.polygon(pts, fill=fill, outline=(60, 10, 10, 255))

def draw_pitch(d, S, s):
    x, z, rot = s["x"], s["z"], s["rot"]
    L_, W_ = s["length"], s["width"]
    def P(lx, lz):
        c, sn = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        return mp(x + lx * c + lz * sn, z - lx * sn + lz * c)
    ring = [P(math.cos(a) * (L_ / 2 + 14), math.sin(a) * (W_ / 2 + 14)) for a in np.linspace(0, 2 * math.pi, 80)]
    d.polygon(ring, fill=(196, 178, 130, 255))
    field = [P(math.cos(a) * L_ / 2, math.sin(a) * W_ / 2) for a in np.linspace(0, 2 * math.pi, 80)]
    d.polygon(field, fill=(96, 150, 70, 255))
    for i in range(-7, 8):
        pts = []
        for a in np.linspace(-1, 1, 2):
            pass
        lx = i * L_ / 15
        hw = W_ / 2 * math.sqrt(max(0, 1 - (lx / (L_ / 2)) ** 2))
        if i % 2 == 0:
            d.line([P(lx - L_ / 30, 0), P(lx + L_ / 30, 0)], fill=(96, 150, 70, 0))
        d.line([P(lx, -hw), P(lx, hw)], fill=(110, 165, 80, 255), width=int(S(L_ / 15)) if i % 2 == 0 else 1)
    d.polygon(field, outline=(245, 245, 235, 255))
    d.line([P(0, -W_ / 2), P(0, W_ / 2)], fill=(245, 245, 235, 255), width=2)
    cx, cy = P(0, 0); r = S(9)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(245, 245, 235, 255), width=2)
    for end in (-1, 1):
        for k in (-1, 0, 1):
            p = P(end * (L_ / 2 - 9), k * 7)
            rr = S(1.6)
            d.ellipse([p[0] - rr, p[1] - rr, p[0] + rr, p[1] + rr], fill=(212, 175, 60, 255), outline=(80, 60, 20, 255))
    cols = [(160, 40, 40), (220, 180, 50), (40, 70, 150), (40, 110, 60)]
    for i in range(12):
        a = i / 12 * 2 * math.pi + 0.13
        p = P(math.cos(a) * (L_ / 2 + 12), math.sin(a) * (W_ / 2 + 12))
        rr = S(4.5)
        d.ellipse([p[0] - rr + 3, p[1] - rr + 3, p[0] + rr + 3, p[1] + rr + 3], fill=(25, 25, 30, 90))
        d.ellipse([p[0] - rr, p[1] - rr, p[0] + rr, p[1] + rr], fill=cols[i % 4] + (255,), outline=(40, 30, 20, 255), width=2)

def text_halo(d, xy, txt, f, fill, halo=(244, 236, 210), hw=5, anchor="mm", spacing=0):
    if spacing:
        txt = (" " * spacing).join(txt)
    d.text(xy, txt, font=f, fill=fill, anchor=anchor, stroke_width=hw, stroke_fill=halo)

def draw_labels(canvas, d, S):
    big = font("georgiaz.ttf", 88)
    med = font("georgiaz.ttf", 50)
    small = font("georgiai.ttf", 40)
    area = font("palabi.ttf", 120)
    text_halo(d, mp(-150, -400), "BLACK LAKE", area, (34, 66, 104), (220, 236, 244), 7, spacing=1)
    text_halo(d, mp(820, 260), "FORBIDDEN", area, (24, 52, 28), (210, 226, 196), 7, spacing=1)
    text_halo(d, mp(820, 150), "FOREST", area, (24, 52, 28), (210, 226, 196), 7, spacing=1)
    text_halo(d, mp(-380, 250), "HOGWARTS CASTLE", big, (60, 30, 20), (246, 236, 208), 7)
    for txt, x, z in (("NORTHERN HIGHLANDS", 380, 1060), ("WESTERN PEAKS", -980, 120), ("SOUTHERN FELLS", 120, -1020), ("EASTERN RIDGE", 1020, -380)):
        text_halo(d, mp(x, z), txt, med, (88, 70, 50), (246, 240, 226), 6, spacing=1)
    text_halo(d, mp(-480, 650), "Open Grounds", small, (50, 70, 30), (236, 240, 214), 5)
    text_halo(d, mp(-260, -40), "Castle Cliffs", small, (70, 55, 40), (240, 232, 214), 5)
    text_halo(d, mp(240, 175), "Ravine", small, (40, 70, 90), (236, 240, 240), 5)
    # site / castle labels with leader lines
    labels = [(b, b.get("label")) for b in L["castle"] + L["sites"] if b.get("label")]
    offs = {
        "AstronomyTower": (-170, -40), "GreatHall": (165, -72), "CentralSpire": (40, 70), "ClockCourt": (130, 70),
        "ClockTower": (120, -75), "CloisterCourt": (-165, 10), "RavenclawTower": (-120, 95), "ViaductCourt": (-140, 80),
        "GryffindorTower": (100, 40), "Boathouse": (-80, -60), "Greenhouse2": (0, 50), "HagridsHut": (60, 40),
        "Pitch": (0, 125), "StoneCircle": (-100, 40), "Gardens": (0, 55), "Overlook": (60, -70),
    }
    for b, txt in labels:
        ox, oz = offs.get(b["id"], (0, 40))
        tx, tz = b["x"] + ox, b["z"] + oz
        d.line([mp(b["x"], b["z"]), mp(tx, tz)], fill=(60, 40, 30, 200), width=3)
        f = med if b["id"] in ("Pitch",) else small
        text_halo(d, mp(tx, tz), txt, f, (52, 30, 22))
    for br in L["bridges"]:
        if br.get("label"):
            a, b2 = br["from"], br["to"]
            mx, mz = (a[0] + b2[0]) / 2, (a[1] + b2[1]) / 2
            if br["id"] == "Viaduct":
                tx, tz = mx + 90, mz + 10
            else:
                tx, tz = mx + 30, mz - 25
            d.line([mp(mx, mz), mp(tx, tz)], fill=(60, 40, 30, 200), width=3)
            text_halo(d, mp(tx, tz), br["label"], small, (52, 30, 22))
    for p in L["paths"]:
        if p.get("label"):
            pts = p["pts"]; q = pts[len(pts) // 2]
            text_halo(d, mp(q[0] + 30, q[1]), p["label"], font("georgiai.ttf", 34), (100, 70, 30), anchor="lm")

def draw_frame(canvas, d, S):
    # grid ticks (world coordinates, 100 m)
    tick = font("georgia.ttf", 26)
    for v in range(-1100, 1101, 100):
        x0, _ = mp(v, 0); _, y0 = mp(0, v)
        d.line([(x0, BORDER), (x0, BORDER + MAP_PX)], fill=(255, 255, 255, 26), width=1)
        d.line([(BORDER, y0), (BORDER + MAP_PX, y0)], fill=(255, 255, 255, 26), width=1)
        if v % 200 == 0:
            d.text((x0, BORDER - 28), f"{v}", font=tick, fill=(90, 70, 50), anchor="mm")
            d.text((x0, BORDER + MAP_PX + 28), f"{v}", font=tick, fill=(90, 70, 50), anchor="mm")
            d.text((BORDER - 30, y0), f"{v}", font=tick, fill=(90, 70, 50), anchor="mm")
            d.text((BORDER + MAP_PX + 30, y0), f"{v}", font=tick, fill=(90, 70, 50), anchor="mm")
    # borders
    d.rectangle([BORDER - 8, BORDER - 8, BORDER + MAP_PX + 8, BORDER + MAP_PX + 8], outline=(70, 45, 25), width=6)
    d.rectangle([BORDER - 60, BORDER - 60, BORDER + MAP_PX + 60, BORDER + MAP_PX + 60], outline=(70, 45, 25), width=10)
    d.rectangle([BORDER - 72, BORDER - 72, BORDER + MAP_PX + 72, BORDER + MAP_PX + 72], outline=(150, 115, 60), width=3)
    # title cartouche
    tx0, ty0 = BORDER + 60, BORDER + 60
    d.rounded_rectangle([tx0, ty0, tx0 + 1500, ty0 + 330], 30, fill=(244, 234, 206, 238), outline=(80, 50, 28), width=6)
    d.rounded_rectangle([tx0 + 14, ty0 + 14, tx0 + 1486, ty0 + 316], 22, outline=(160, 120, 70), width=2)
    d.text((tx0 + 750, ty0 + 105), "Hogwarts Castle & Grounds", font=font("georgiaz.ttf", 104), fill=(70, 32, 20), anchor="mm")
    d.text((tx0 + 750, ty0 + 205), "Top-down construction blueprint  \u2022  VR environment", font=font("georgiai.ttf", 50), fill=(90, 60, 40), anchor="mm")
    d.text((tx0 + 750, ty0 + 270), "Orthographic 90\u00b0 view  \u2022  world metres (X east, Z north)  \u2022  grid 100 m", font=font("georgia.ttf", 34), fill=(110, 80, 55), anchor="mm")
    # scale bar
    sx, sy = BORDER + 90, BORDER + MAP_PX - 140
    d.rounded_rectangle([sx - 30, sy - 70, sx + S(500) + 60, sy + 70], 16, fill=(244, 234, 206, 230), outline=(80, 50, 28), width=4)
    for i in range(5):
        x0 = sx + S(100 * i); x1 = sx + S(100 * (i + 1))
        d.rectangle([x0, sy - 10, x1, sy + 10], fill=(60, 40, 25) if i % 2 == 0 else (240, 230, 200), outline=(60, 40, 25), width=2)
        d.text((x0, sy + 38), f"{100 * i}", font=tick, fill=(60, 40, 25), anchor="mm")
    d.text((sx + S(500), sy + 38), "500 m", font=tick, fill=(60, 40, 25), anchor="mm")
    d.text((sx + S(250), sy - 40), "Scale", font=font("georgiai.ttf", 34), fill=(60, 40, 25), anchor="mm")
    # compass rose
    cx, cy, R = BORDER + MAP_PX - 260, BORDER + MAP_PX - 300, 170
    d.ellipse([cx - R - 30, cy - R - 30, cx + R + 30, cy + R + 30], fill=(244, 234, 206, 220), outline=(80, 50, 28), width=5)
    d.ellipse([cx - R * 0.75, cy - R * 0.75, cx + R * 0.75, cy + R * 0.75], outline=(150, 115, 60), width=3)
    for i in range(8):
        a = i * math.pi / 4 - math.pi / 2
        rr = R if i % 2 == 0 else R * 0.55
        tip = (cx + math.cos(a) * rr, cy + math.sin(a) * rr)
        l = (cx + math.cos(a - math.pi / 2) * R * 0.12, cy + math.sin(a - math.pi / 2) * R * 0.12)
        r = (cx + math.cos(a + math.pi / 2) * R * 0.12, cy + math.sin(a + math.pi / 2) * R * 0.12)
        d.polygon([tip, l, (cx, cy)], fill=(70, 40, 25))
        d.polygon([tip, r, (cx, cy)], fill=(200, 160, 90) if i else (170, 40, 40))
    for lab, a in (("N", -math.pi / 2), ("E", 0), ("S", math.pi / 2), ("W", math.pi)):
        d.text((cx + math.cos(a) * (R + 2), cy + math.sin(a) * (R + 2)), lab, font=font("georgiab.ttf", 46), fill=(70, 32, 20), anchor="mm", stroke_width=4, stroke_fill=(244, 234, 206))
    # legend
    lx, ly = BORDER + MAP_PX - 760, BORDER + 60
    items = [((78, 88, 108), "Castle roofs (slate)"), ((214, 204, 178), "Courtyards / paving"), ((200, 190, 168), "Stone bridges & walls"),
             ((130, 88, 56), "Covered wooden bridge"), ((226, 205, 150), "Paths & roads"), ((190, 228, 220), "Glass greenhouses"),
             ((96, 150, 70), "Quidditch pitch"), ((36, 74, 44), "Forest canopy"), ((45, 90, 130), "Black Lake"),
             ((160, 150, 130), "Mountains (hill-shaded)"), ((190, 40, 40), "VR start point")]
    d.rounded_rectangle([lx, ly, lx + 700, ly + 90 + 62 * len(items)], 24, fill=(244, 234, 206, 238), outline=(80, 50, 28), width=5)
    d.text((lx + 350, ly + 48), "Legend", font=font("georgiaz.ttf", 56), fill=(70, 32, 20), anchor="mm")
    lf = font("georgia.ttf", 34)
    for i, (c, t) in enumerate(items):
        y = ly + 110 + i * 62
        d.rounded_rectangle([lx + 40, y - 20, lx + 110, y + 20], 6, fill=c, outline=(50, 35, 25), width=2)
        d.text((lx + 135, y), t, font=lf, fill=(50, 35, 25), anchor="lm")

# ---------------------------------------------------------------- main
def main():
    print("heights...")
    H, *_ = build_heights()
    H.astype("<f4").tofile(os.path.join(TERR_DIR, "heights.bytes"))
    print("  height range", float(H.min()), float(H.max()))
    print("splat...")
    Hs = ndimage.zoom(H, SN / HN, order=1)[:SN, :SN]
    X, Z = grid(SN)
    splat, slope, sdl, sdf, pd, sdc = build_splat(Hs, X, Z)
    splat.tofile(os.path.join(TERR_DIR, "splat.bytes"))
    print("trees...")
    trees = build_trees(Hs, slope, sdl, sdf, pd, sdc)
    with open(os.path.join(TERR_DIR, "trees.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        for t in trees:
            w.writerow([f"{t[0]:.2f}", f"{t[1]:.2f}", t[2], f"{t[3]:.3f}", f"{t[4]:.1f}"])
    print("  trees", len(trees))
    if HD or "--nomap" in sys.argv:
        return
    img = render_map(H, trees)
    img.save(os.path.join(MAP_DIR, "Hogwarts_TopDown_Map.png"), optimize=True)
    img.resize((2048, 2048), Image.LANCZOS).save(os.path.join(MAP_DIR, "Hogwarts_TopDown_Map_2048.png"))
    print("done")

if __name__ == "__main__":
    main()
