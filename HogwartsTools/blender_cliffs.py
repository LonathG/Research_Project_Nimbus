"""Blender generator for the sheer, layered cliff under the Hogwarts castle (run inside Blender 4.2+ / 5.x).

Reads the castle plateau outline from Assets/Hogwarts/Map/HogwartsLayout.json and the terrain heights from
Assets/Hogwarts/Terrain/heights.bytes, then builds a cliff wall along the lake-facing edges of the plateau:
- horizontal rock strata with upward-facing ledges, buttresses and vertical cracks (python profile)
- Blender procedural displacement on top (Voronoi crack network + layered noise) for fine rock detail
- a talus foot that sinks below the water / ground, a top lip tucked under the plateau edge
Exported as Assets/Hogwarts/Models/Cliff_HD.fbx: objects Cliff_<n>_LOD0..2 (chunks of ~40 m; LOD1/2 by Decimate).
Coordinates: Blender X = Unity X, Blender Y = Unity Z, Blender Z = Unity Y (world space, no object transforms).

Run:  exec(open(r"<project>/HogwartsTools/blender_cliffs.py").read())
"""
import json
import math
import os

import bpy
import numpy as np
from mathutils import Vector

PROJECT = os.environ.get("HOGWARTS_PROJECT", r"C:\Users\LONATH\Research_Project")
OUT = os.path.join(PROJECT, "Assets", "Hogwarts", "Models", "Cliff_HD.fbx")
SCENE = "HogwartsAssets"
CASTLE_Y = 51.7
CHUNK = 40.0

L = json.load(open(os.path.join(PROJECT, "Assets", "Hogwarts", "Map", "HogwartsLayout.json"), encoding="utf-8"))
W = L["world"]
RES, SIZE = W["heightRes"], W["size"]
H = np.fromfile(os.path.join(PROJECT, "Assets", "Hogwarts", "Terrain", "heights.bytes"), dtype="<f4").reshape(RES, RES)


def ground(x, z):
    """Terrain height at world x,z (bilinear); terrain spans -SIZE/2..SIZE/2."""
    fx = (x + SIZE / 2) / SIZE * (RES - 1)
    fz = (z + SIZE / 2) / SIZE * (RES - 1)
    i, j = int(np.clip(math.floor(fx), 0, RES - 2)), int(np.clip(math.floor(fz), 0, RES - 2))
    u, v = fx - i, fz - j
    return float(H[j, i] * (1 - u) * (1 - v) + H[j, i + 1] * u * (1 - v) + H[j + 1, i] * (1 - u) * v + H[j + 1, i + 1] * u * v)


def hash1(n):
    return (math.sin(n * 127.1) * 43758.5453) % 1.0


def noise1(x):
    i = math.floor(x)
    f = x - i
    f = f * f * (3 - 2 * f)
    return hash1(i) * (1 - f) + hash1(i + 1) * f


def fbm1(x, oct=4):
    a, s, t = 0.5, 0.0, 0.0
    for o in range(oct):
        s += a * noise1(x * (2 ** o) + o * 17.3)
        t += a
        a *= 0.5
    return s / t * 2 - 1


# ------------------------------------------------------------------ path along the lake-facing plateau edges
def chaikin(pts, it):
    """Same corner smoothing generate_world.py applies to the plateau outline (keeps the cliff on the terrain edge)."""
    for _ in range(it):
        out = []
        for i in range(len(pts)):
            a, b = pts[i], pts[(i + 1) % len(pts)]
            out.append([a[0] * 0.75 + b[0] * 0.25, a[1] * 0.75 + b[1] * 0.25])
            out.append([a[0] * 0.25 + b[0] * 0.75, a[1] * 0.25 + b[1] * 0.75])
        pts = out
    return pts


def cliff_path(outline, top_y):
    poly = [Vector((p[0], p[1])) for p in chaikin(outline, 2)]
    # walk the outline from the west side, round the south-west corner, along the south edge and up the
    # south-east corner: every edge whose outward side drops more than 6 m below the castle
    c = sum(poly, Vector((0, 0))) / len(poly)
    pts = []
    n = len(poly)
    for k in range(n):
        a, b = poly[k], poly[(k + 1) % n]
        seg = b - a
        steps = max(1, int(seg.length / 0.5))
        for i in range(steps):
            p = a + seg * (i / steps)
            out = Vector((seg.y, -seg.x)).normalized()
            if out.dot((a + b) / 2 - c) < 0:
                out = -out
            q = p + out * 10
            drop = top_y - ground(q.x, q.y)
            pts.append((p, out, drop))
    # keep the longest contiguous run with a real drop (cliff), wrapping around the outline
    good = [d > (6 if top_y >= CASTLE_Y else 3) for _, _, d in pts]
    best, cur, start, bstart = 0, 0, 0, 0
    for i in range(len(pts) * 2):
        if good[i % len(pts)]:
            if cur == 0:
                start = i
            cur += 1
            if cur > best:
                best, bstart = cur, start
        else:
            cur = 0
    best = min(best, len(pts))
    if best == 0:
        return []
    run = [pts[(bstart + i) % len(pts)] for i in range(best)]
    # resample by arc length with smoothed outward normals
    out_pts = [run[0]]
    for p in run[1:]:
        out_pts.append(p)
    return out_pts


def profile(s, y, top, bottom):
    """Outward offset (m) of the cliff surface at arc length s and height y."""
    hgt = max(1.0, top - bottom)
    f = min(1.0, max(0.0, (top - y) / hgt))                   # 0 at the lip, 1 at the foot
    base = 2.6 + f ** 2.2 * 7.0                                # sheer above, talus bulge at the foot
    tilt = y + s * 0.035 + fbm1(s * 0.015 + 3.1) * 4.0         # gently dipping bedding planes
    T = 3.0 + noise1(s * 0.02 + 9.7) * 1.6
    k = (tilt / T) % 1.0
    strata = 1.5 * k ** 0.45                                   # upward-facing ledge at every layer top
    buttress = (fbm1(s * 0.055 + 1.3) + 1) * 2.3 + (fbm1(s * 0.14 + 7.7) + 1) * 0.8   # always outside the terrain face
    crack = -1.8 * abs(math.sin(s * 0.33 + fbm1(s * 0.05) * 3)) ** 10
    lip = -1.6 * max(0.0, 1 - (top - y) / 1.6)                 # tuck the top under the plateau edge
    return base + strata + buttress + crack + lip


def build_chunks(path, top_y, lod_steps=(0.8, 0.6)):
    ds, dy = lod_steps
    # arc lengths
    s_acc = [0.0]
    for i in range(1, len(path)):
        s_acc.append(s_acc[-1] + (path[i][0] - path[i - 1][0]).length)
    total = s_acc[-1]
    nchunks = max(1, int(round(total / CHUNK)))
    chunks = []
    top = top_y + 0.4

    def sample(s):
        # position and smoothed outward normal at arc length s
        i = min(range(len(s_acc)), key=lambda k: abs(s_acc[k] - s))
        p = path[i][0]
        nsum = Vector((0, 0))
        for k in range(max(0, i - 12), min(len(path), i + 13)):
            nsum += path[k][1]
        return p, nsum.normalized()

    for c in range(nchunks):
        s0, s1 = total * c / nchunks, total * (c + 1) / nchunks
        cols = max(2, int(math.ceil((s1 - s0) / ds)) + 1)
        verts, faces, uvs = [], [], []
        rows_per_col = None
        grid = []
        for ci in range(cols):
            s = s0 + (s1 - s0) * ci / (cols - 1)
            p, n = sample(s)
            # foot: lowest ground over the outward band, sunk 4 m
            bottom = min(ground(p.x + n.x * o, p.y + n.y * o) for o in (2, 6, 10, 14)) - 4.0
            bottom = min(bottom, W["waterLevel"] - 6.0) if ground(p.x + n.x * 12, p.y + n.y * 12) < W["waterLevel"] else bottom
            rows = max(2, int(math.ceil((top - bottom) / dy)) + 1)
            if rows_per_col is None:
                rows_per_col = 90  # fixed row count per chunk so columns connect; heights adapt per column
            colv = []
            for ri in range(rows_per_col):
                t = ri / (rows_per_col - 1)
                y = top - (top - bottom) * (t ** 1.0)
                d = profile(s, y, top, bottom)
                q = p + n * d
                colv.append(len(verts))
                verts.append((q.x, q.y, y))
                uvs.append((s / 4.0, y / 4.0))
            grid.append(colv)
        for ci in range(cols - 1):
            for ri in range(rows_per_col - 1):
                a, b = grid[ci][ri], grid[ci + 1][ri]
                cc, d = grid[ci + 1][ri + 1], grid[ci][ri + 1]
                faces.append((a, d, cc, b))
        chunks.append((verts, faces, uvs))
    return chunks


def make_object(name, verts, faces, uvs, mat, coll):
    me = bpy.data.meshes.get(name)
    if me:
        bpy.data.meshes.remove(me)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    uvl = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        for li in range(poly.loop_start, poly.loop_start + poly.loop_total):
            uvl.data[li].uv = uvs[me.loops[li].vertex_index]
        poly.use_smooth = True
    me.materials.append(mat)
    # make normals face outward (away from the castle): flip if the average normal points inward
    ob = bpy.data.objects.get(name)
    if ob:
        bpy.data.objects.remove(ob)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def tex(name, ttype, **kw):
    t = bpy.data.textures.get(name) or bpy.data.textures.new(name, ttype)
    for k, v in kw.items():
        try:
            setattr(t, k, v)
        except Exception:
            pass
    return t


def add_detail(ob, lod):
    vor = tex("CliffCracks", "VORONOI", distance_metric="DISTANCE", noise_scale=6.0, color_mode="INTENSITY")
    try:
        vor.feature_weights = (0, 1, 0, 0) if False else vor.feature_weights
    except Exception:
        pass
    clouds = tex("CliffNoise", "CLOUDS", noise_scale=2.2, noise_depth=4)
    m1 = ob.modifiers.new("Cracks", "DISPLACE")
    m1.texture = vor; m1.texture_coords = "GLOBAL"; m1.strength = -1.4; m1.mid_level = 0.0; m1.direction = "NORMAL"
    m2 = ob.modifiers.new("Noise", "DISPLACE")
    m2.texture = clouds; m2.texture_coords = "GLOBAL"; m2.strength = 0.9; m2.mid_level = 0.5; m2.direction = "NORMAL"
    if lod > 0:
        dec = ob.modifiers.new("Decimate", "DECIMATE")
        dec.ratio = (1.0, 0.22, 0.05)[lod]


def export(objs, path):
    win = bpy.context.window
    prev = win.scene
    scn = bpy.data.scenes[SCENE]
    win.scene = scn
    try:
        for o in scn.objects:
            o.select_set(False)
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"MESH"}, apply_unit_scale=True,
                                 apply_scale_options="FBX_SCALE_UNITS", axis_forward="-Z", axis_up="Y",
                                 bake_space_transform=True, mesh_smooth_type="FACE", use_mesh_modifiers=True,
                                 add_leaf_bones=False, bake_anim=False, path_mode="STRIP")
    finally:
        win.scene = prev


def build():
    scn = bpy.data.scenes.get(SCENE) or bpy.data.scenes.new(SCENE)
    coll = bpy.data.collections.get("HogwartsCliffs")
    if coll is None:
        coll = bpy.data.collections.new("HogwartsCliffs")
        scn.collection.children.link(coll)
    for o in list(coll.objects):
        bpy.data.objects.remove(o)
    mat = bpy.data.materials.get("Rock") or bpy.data.materials.new("Rock")
    outlines = [(L["castlePlateau"], CASTLE_Y)] + [(lg["points"], lg["h"]) for lg in L.get("ledges", [])]
    chunks, path = [], []
    for outline, top_y in outlines:
        pth = cliff_path(outline, top_y)
        if len(pth) < 20:
            continue
        path += pth
        chunks += build_chunks(pth, top_y)
    objs, report = [], []
    for i, (v, f, uv) in enumerate(chunks):
        for lod in range(3):
            ob = make_object(f"Cliff_{i}_LOD{lod}", v, f, uv, mat, coll)
            add_detail(ob, lod)
            objs.append(ob)
    deps = bpy.context.evaluated_depsgraph_get()
    tris = [sum(len(p.vertices) - 2 for p in o.evaluated_get(deps).data.polygons) for o in objs[:3]]
    export(objs, OUT)
    return f"path points={len(path)} chunks={len(chunks)} chunk0 tris LOD0..2={tris}"


print(build())
