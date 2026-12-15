"""Blender generator for the HD rock foundations (run inside Blender 5.x, see build()).

1. Cliff_HD2.fbx  - the castle and ledge cliffs: tall buttress columns, deep crevices, tilted beds with overhanging
   shelves, rubble at the foot. Follows the same plateau outline as the terrain, so the geography is unchanged.
2. Crag_HD.fbx    - free-standing crags (Crag_0..5) and boulders (Boulder_0..3) used to break the plateau edge, the
   tower footings and the shore line.
All displacement is numpy noise on dense grids; LOD1/2 are coarser samplings of the same surface, so they line up.
Blender X = Unity X, Y = Unity Z, Z = Unity Y.
"""
import json
import math
import os

import bpy
import numpy as np

PROJECT = os.environ.get("HOGWARTS_PROJECT", r"C:\Users\LONATH\Research_Project")
MODELS = os.path.join(PROJECT, "Assets", "Hogwarts", "Models")
SCENE = "HogwartsAssets"
CASTLE_Y, UV = 51.7, 8.0
L = json.load(open(os.path.join(PROJECT, "Assets", "Hogwarts", "Map", "HogwartsLayout.json"), encoding="utf-8"))
RES, SIZE, WATER = L["world"]["heightRes"], L["world"]["size"], L["world"]["waterLevel"]
H = np.fromfile(os.path.join(PROJECT, "Assets", "Hogwarts", "Terrain", "heights.bytes"), dtype="<f4").reshape(RES, RES)


def ground(x, z):
    fx, fz = (np.asarray(x) + SIZE / 2) / SIZE * (RES - 1), (np.asarray(z) + SIZE / 2) / SIZE * (RES - 1)
    i, j = np.clip(np.floor(fx).astype(int), 0, RES - 2), np.clip(np.floor(fz).astype(int), 0, RES - 2)
    u, v = fx - i, fz - j
    return H[j, i] * (1 - u) * (1 - v) + H[j, i + 1] * u * (1 - v) + H[j + 1, i] * (1 - u) * v + H[j + 1, i + 1] * u * v


# ------------------------------------------------------------------ noise
def _hash(i, j, k, seed):
    n = (i * 374761393 + j * 668265263 + k * 2147483647 + seed * 1274126177) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFFFF) / 0xFFFFFF


def noise(P, seed=0):
    I = np.floor(P).astype(np.int64)
    F = P - I
    F = F * F * F * (F * (F * 6 - 15) + 10)
    out = 0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                w = (F[..., 0] if a else 1 - F[..., 0]) * (F[..., 1] if b else 1 - F[..., 1]) * (F[..., 2] if c else 1 - F[..., 2])
                out = out + w * _hash(I[..., 0] + a, I[..., 1] + b, I[..., 2] + c, seed)
    return out * 2 - 1


def fbm(P, seed=0, octv=5, gain=0.5, ridged=False):
    s, a, t = 0, 1.0, 0
    for o in range(octv):
        q = noise(P * 2 ** o, seed + o * 7)
        s = s + a * (1 - 2 * np.abs(q) if ridged else q)
        t += a
        a *= gain
    return s / t


def worley(P, seed, slope=0.0):
    """F2 - F1 and a random value per cell; slope adds a random tilt per cell, which gives flat angular faces."""
    I = np.floor(P).astype(np.int64)
    f1, f2, cid = np.full(P.shape[:-1], 9.0), np.full(P.shape[:-1], 9.0), np.zeros(P.shape[:-1])
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            for c in (-1, 0, 1):
                C = I + (a, b, c)
                h = [_hash(C[..., 0], C[..., 1], C[..., 2], seed + q) for q in range(7 if slope else 4)]
                D = [P[..., q] - C[..., q] - h[q] for q in range(3)]
                d = np.sqrt(sum(x * x for x in D))
                v = h[3] + (slope * sum(x * (h[4 + q] - 0.5) for q, x in enumerate(D)) if slope else 0)
                m = d < f1
                f2 = np.where(m, f1, np.minimum(f2, d))
                cid = np.where(m, v, cid)
                f1 = np.where(m, d, f1)
    return f2 - f1, cid


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def bedding(P, period):
    """Stepped strata: each bed juts out by its own amount; the joint between beds is undercut."""
    y = P[..., 2] + P[..., 0] * 0.05 - P[..., 1] * 0.03 + fbm(P * (0.03, 0.03, 0.03), 11, 3) * 5
    b = y / period
    i = np.floor(b)
    f = b - i
    lat = np.stack([P[..., 0] * 0.09, P[..., 1] * 0.09, i * 3.7], -1)
    jut = noise(lat, 12) * 0.6 + _hash(i.astype(np.int64), 0 * i.astype(np.int64), 0 * i.astype(np.int64), 5) * 0.8 - 0.4
    under = np.exp(-(f / 0.10) ** 2) + np.exp(-((1 - f) / 0.06) ** 2)
    return jut * sstep(0, 0.16, f) - under * 0.55


def detail(P):
    """Fine fracture detail common to every rock (metres, outward)."""
    W = P + np.stack([fbm(P * 0.12, 21 + q, 4) for q in range(3)], -1) * 3.0
    e, c = worley(W * (0.13, 0.13, 0.085), 31, 2.2)                  # house-sized angular masses
    e1, c1 = worley(W * (0.34, 0.34, 0.20), 33, 1.8)                 # split into slabs
    e2, c2 = worley(W * (0.95, 0.95, 0.6), 37, 1.5)                  # chipped edges
    return ((c - 0.5) * 2.6 - (1 - sstep(0, 0.07, e)) * 0.9 + (c1 - 0.5) * 0.95 - (1 - sstep(0, 0.07, e1)) * 0.3 + (c2 - 0.5) * 0.22
            + fbm(P * 0.7, 41, 5, 0.6) * 0.25)


# ------------------------------------------------------------------ outlines
def chaikin(p, it):
    for _ in range(it):
        q = np.roll(p, -1, 0)
        p = np.stack([p * 0.75 + q * 0.25, p * 0.25 + q * 0.75], 1).reshape(-1, 2)
    return p


def runs(outline, top):
    """Dense samples of every outline stretch where the ground falls away: [(points, outward normals)]."""
    p = chaikin(np.array(outline, float), 3)
    q = np.roll(p, -1, 0)
    seg = np.linalg.norm(q - p, axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    n = int(s[-1] / 0.5)
    t = np.arange(n) * s[-1] / n
    cl = np.vstack([p, p[:1]])
    P = np.stack([np.interp(t, s, cl[:, k]) for k in (0, 1)], -1)
    T = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    N = np.stack([T[:, 1], -T[:, 0]], -1)
    if np.mean(np.sum(N * (P - P.mean(0)), 1)) < 0:
        N = -N
    k = np.ones(41) / 41                                            # smooth normals so columns never cross
    N = np.stack([np.convolve(np.concatenate([N[-20:, c], N[:, c], N[:20, c]]), k, "valid") for c in (0, 1)], -1)
    N /= np.linalg.norm(N, axis=1)[:, None]
    drop = top - np.minimum(ground(P[:, 0] + N[:, 0] * 10, P[:, 1] + N[:, 1] * 10), ground(P[:, 0] + N[:, 0] * 18, P[:, 1] + N[:, 1] * 18))
    good = drop > 3.0
    good = np.convolve(np.concatenate([good[-12:], good, good[:12]]).astype(float), np.ones(25), "valid") > 6     # bridge short gaps
    if good.all():
        return [(P, N, True)]
    start = int(np.argmin(good))
    idx = (np.arange(n) + start) % n
    out, cur = [], []
    for i in idx:
        if good[i]:
            cur.append(i)
        elif cur:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return [(P[c], N[c], False) for c in out if len(c) > 30]


def wall_reach(P, N):
    """How far the curtain wall stands outside the plateau edge at each column (the rock must carry it)."""
    W = []
    for c in L["castle"]:
        if c["type"] == "wall":
            q = np.array(c["points"], float)
            for a, b in zip(q[:-1], q[1:]):
                W.append(a + (b - a) * np.linspace(0, 1, 200)[:, None])
        elif c["type"] in ("rtower", "stower"):
            r = c.get("r", c.get("w", 0) / 2)
            t = np.linspace(0, 2 * np.pi, 24)
            W.append(np.stack([c["x"] + r * np.cos(t), c["z"] + r * np.sin(t)], -1))
    D = np.concatenate(W)[None] - P[:, None]
    al, lat = (D * N[:, None]).sum(-1), np.abs(D[..., 0] * N[:, None, 1] - D[..., 1] * N[:, None, 0])
    e = np.max(np.where((lat < 4) & (np.abs(al) < 22), al + 2.8, 0), 1)
    k = np.hanning(33)
    e = np.array([e[max(0, i - 10):i + 11].max() for i in range(len(e))])
    return np.convolve(np.pad(e, 16, mode="edge"), k / k.sum(), "valid")


def cliff_surface(P, N, s, S, top, ext):
    """Grid (columns x rows x 3). P, N per column; s = arc length; S = row parameter 0 (lip, inside the plateau) .. 1 (foot)."""
    g = np.min([ground(P[:, 0] + N[:, 0] * o, P[:, 1] + N[:, 1] * o) for o in (1, 4, 8, 12, 17)], 0)
    foot = np.where(g < WATER + 1, np.minimum(g, WATER - 5), g) - 4
    hgt = np.maximum(top - foot, 2.0)
    # first rows run back under the courtyard so the rock visibly carries the walls
    f = np.clip((S - 0.06) / 0.94, 0, 1)
    z = top + 0.15 - hgt[:, None] * f[None, :] ** 1.0
    big = np.minimum(hgt / 30.0, 1.0)[:, None]                       # relief scales with the height of the drop
    X = np.stack([np.broadcast_to(P[:, 0, None], z.shape), np.broadcast_to(P[:, 1, None], z.shape), z], -1).copy()
    col = np.stack([s * 0.045, s * 0 + 3.3, s * 0], -1)
    butt = sstep(-0.35, 0.5, fbm(col, 51, 4))[:, None]               # broad buttress columns
    lean = fbm(X * (0.035, 0.035, 0.05), 52, 4)
    crev = fbm(np.stack([s[:, None] * 0.11 + lean * 0.6, z * 0.012, z * 0], -1), 53, 3, 0.5, True)
    d = 1.0 + f[None, :] ** 2.4 * 6.5 * big
    d = d + butt * (2.5 + 6.5 * sstep(0.02, 0.3, f)[None, :]) * big
    d = d + lean * 2.6 * big * sstep(0.0, 0.2, f)[None, :]
    d = d - sstep(0.62, 0.95, crev) * 6.0 * big                      # deep vertical crevices
    d = d + np.exp(-((f - 0.13) / 0.07) ** 2)[None, :] * 1.6 * big * (0.4 + butt)      # overhanging brow under the walls
    calm = np.ones(len(P))                                           # gentler relief where the boathouse stair climbs the face
    for b in L["bridges"]:
        if b["type"] == "stairs":
            a0, a1 = np.array(b["from"][:2], float), np.array(b["to"][:2], float)
            ab = a1 - a0
            near = np.linalg.norm(P - (a0 + a1) / 2, axis=1) < 70
            t = ((P - a0) @ ab) / (ab @ ab)
            calm = np.where(near, 1 - 0.85 * sstep(-0.7, -0.1, t) * (1 - sstep(1.1, 1.7, t)), calm)
    d = np.maximum(d * calm[:, None], 0.35) + ext[:, None] * np.maximum(calm, 0.3)[:, None]
    Q = X + np.concatenate([N[:, None, :] * d[..., None], np.zeros(z.shape + (1,))], -1)
    d2 = bedding(Q, 5.5) * 1.3 + bedding(Q + 40, 1.9) * 0.3 + detail(Q)
    fade = sstep(0.0, 0.05, f)[None, :] * (0.35 + 0.65 * big) * (0.45 + 0.55 * calm[:, None])
    Q[..., :2] += N[:, None, :] * (d2 * fade)[..., None]
    Q[..., 2] += (fbm(Q * 0.35, 61, 3) * 0.7 + noise(Q * 0.12, 62) * 0.8) * fade * sstep(0.03, 0.15, f)[None, :]
    for b in L["bridges"]:                                           # keep the boathouse stair clear, with rock below it
        if b["type"] != "stairs" or calm.min() > 0.999:
            continue
        a0, a1 = np.array(b["from"], float), np.array(b["to"], float)
        ab = a1[:2] - a0[:2]
        no = np.array([ab[1], -ab[0]]) / np.linalg.norm(ab)
        no = no if no @ N.mean(0) > 0 else -no
        t = ((Q[..., :2] - a0[:2]) @ ab) / (ab @ ab)
        side = (Q[..., :2] - a0[:2]) @ no + b["width"] / 2 + 0.6
        w = sstep(-2.0, -0.6, Q[..., 2] - (a0[2] + (a1[2] - a0[2]) * np.clip(t, 0, 1))) * sstep(-0.3, -0.02, t) * (1 - sstep(1.02, 1.42, t + 0.06 * fbm(Q * 0.15, 71, 3)))
        w = w * (calm < 0.999)[:, None]
        rough = 0.4 * (1.5 - np.clip(d2, -2.2, 1.5))                          # re-cut face keeps the rock's relief (inwards only)
        Q[..., :2] -= no * ((np.maximum(side, 0) + rough * sstep(0, 1.5, side)) * w)[..., None]
    lip = S < 0.06
    back = (0.06 - S[lip]) / 0.06 * 7.0
    for r, b in zip(np.where(lip)[0], back):
        Q[:, r, :2] = P - N * b + N * (0.9 + ext[:, None] * (1 - b / 7.0))
        Q[:, r, 2] = top + 0.12 - 0.35 * (b / 7.0) + noise(np.stack([s * 0.3, s * 0 + b, s * 0], -1), 63) * 0.12 - 0.12
    return Q


def grid_mesh(Q):
    c, r = Q.shape[:2]
    i = np.arange(c * r).reshape(c, r)
    a, b, e, d = i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]
    return Q.reshape(-1, 3), np.stack([a, b, e, d], -1).reshape(-1, 4)


def box_uv(V, F, ):
    """Dominant-axis projection per face, in metres / UV (keeps the rock grain unstretched on steep faces)."""
    q = V[F]
    n = np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 1] if F.shape[1] == 4 else q[:, 1] - q[:, 0])
    ax = np.abs(n) * (1.0, 1.0, 1.2)
    k = np.argmax(ax, 1)
    uv = np.empty(q.shape[:2] + (2,))
    for a, (u, v) in enumerate(((1, 2), (0, 2), (0, 1))):
        m = k == a
        uv[m, :, 0], uv[m, :, 1] = q[m][:, :, u], q[m][:, :, v]
    return uv / UV


def add(name, V, F, coll, flip=None):
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    if flip is not None and np.sum(n * flip) < 0:
        F = F[:, ::-1]
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(V))
    me.vertices.foreach_set("co", V.astype(np.float32).ravel())
    k = F.shape[1]
    me.loops.add(F.size)
    me.loops.foreach_set("vertex_index", F.astype(np.int32).ravel())
    me.polygons.add(len(F))
    me.polygons.foreach_set("loop_start", np.arange(0, F.size, k, dtype=np.int32))
    me.materials.append(bpy.data.materials.get("Rock") or bpy.data.materials.new("Rock"))
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", box_uv(V, F).astype(np.float32).ravel())
    me.update(calc_edges=True)
    me.polygons.foreach_set("use_smooth", np.ones(len(F), dtype=bool))
    me.set_sharp_from_angle(angle=math.radians(52))
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def crag(seed, lod, kind):
    """Closed rock: an icosphere pushed out by beds, fractures and a few shear planes. kind: crag (tall, 1 m tall unit x 10) or boulder."""
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=(6, 4, 3)[lod] if kind == "crag" else (5, 3, 2)[lod], radius=1.0)
    V = np.array([v.co[:] for v in bm.verts])
    F = np.array([[v.index for v in f.verts] for f in bm.faces])
    bm.free()
    r = np.random.default_rng(seed)
    U = V.copy()
    R = 6.0 if kind == "crag" else 3.0
    scale = np.array([r.uniform(0.75, 1.1), r.uniform(0.6, 0.95), r.uniform(1.1, 1.7) if kind == "crag" else r.uniform(0.55, 0.8)])
    rad = np.ones(len(V)) * 1.1
    for _ in range(14 if kind == "crag" else 10):                     # shear planes -> angular facets
        n = r.normal(size=3)
        n[2] *= 0.5
        n /= np.linalg.norm(n)
        c = U @ n
        lim = r.uniform(0.62, 0.95)
        rad = np.where(c > 1e-3, np.minimum(rad, lim / np.maximum(c, 1e-3)), rad)
    P = U * rad[:, None] * scale * R
    off = P + seed * 37.0
    d = bedding(off, 2.1 if kind == "crag" else 1.2) * (0.9 if kind == "crag" else 0.35) + detail(off * (1 if kind == "crag" else 1.8)) * (0.8 if kind == "crag" else 0.4)
    P += U * d[:, None]
    return P, F, U


def export(objs, path):
    scn = bpy.data.scenes[SCENE]
    for o in scn.objects:
        o.select_set(False)
    for o in objs:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"MESH"}, apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS",
                             axis_forward="-Z", axis_up="Y", bake_space_transform=True, mesh_smooth_type="OFF", use_triangles=True, use_mesh_modifiers=False,
                             add_leaf_bones=False, bake_anim=False, path_mode="STRIP")


def build(do_export=True):
    scn = bpy.data.scenes.get(SCENE) or bpy.data.scenes.new(SCENE)
    coll = bpy.data.collections.get("HogwartsRocks")
    if coll is None:
        coll = bpy.data.collections.new("HogwartsRocks")
        scn.collection.children.link(coll)
    for o in list(coll.objects):
        me = o.data
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(me)
    old = bpy.data.collections.get("HogwartsCliffs")
    if old:
        for o in old.objects:
            o.hide_viewport = True
    prev = bpy.context.window.scene
    bpy.context.window.scene = scn
    rep = dict(tris=[0, 0, 0], chunks=0)
    cl, cr = [], []
    try:
        for outline, top in [(L["castlePlateau"], CASTLE_Y)] + [(g["points"], g["h"]) for g in L.get("ledges", [])]:
            for P, N, closed in runs(outline, top):
                if closed:
                    P, N = np.vstack([P, P[:1]]), np.vstack([N, N[:1]])
                n = len(P)
                s = np.arange(n) * 0.5
                ext = wall_reach(P, N) if top == CASTLE_Y else np.zeros(n)
                nc = max(1, round(n * 0.5 / 45))
                for c in range(nc):
                    a, b = (n - 1) * c // nc, (n - 1) * (c + 1) // nc
                    for lod, (sc, rows) in enumerate(((1, 110), (4, 36), (12, 14))):
                        ci = np.unique(np.append(np.arange(a, b, sc), b))
                        S = np.concatenate([[0, 0.02, 0.04], np.linspace(0.06, 1, rows)])
                        V, F = grid_mesh(cliff_surface(P[ci], N[ci], s[ci], S, top, ext[ci]))
                        out = np.repeat(np.append(N[(a + b) // 2], 0)[None], len(F), 0)
                        cl.append(add(f"Cliff_{rep['chunks']}_LOD{lod}", V, F, coll, out))
                        rep["tris"][lod] += len(F) * 2
                    rep["chunks"] += 1
        for kind, cnt in (("crag", 6), ("boulder", 4)):
            for i in range(cnt):
                for lod in range(3):
                    V, F, U = crag(100 + i if kind == "crag" else 200 + i, lod, kind)
                    ob = add(f"{kind.capitalize()}_{i}_LOD{lod}", V, F, coll, U[F[:, 0]])
                    cr.append(ob)
        if do_export:
            export(cl, os.path.join(MODELS, "Cliff_HD2.fbx"))
            export(cr, os.path.join(MODELS, "Crag_HD.fbx"))
        for o in coll.objects:
            o.hide_set(not o.name.endswith("_LOD0"))
        for i, o in enumerate(cr):
            o.location = (-150 + (i // 3) * 22, -330, 30)
    finally:
        bpy.context.window.scene = prev
    rep["crag tris"] = [len(o.data.polygons) for o in cr[:3]]
    return rep
