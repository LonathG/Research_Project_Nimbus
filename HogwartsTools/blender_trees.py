"""Blender tree generator for the Hogwarts grounds (run inside Blender 4.2+ / 5.x).

Builds alpha-card trees with three LODs each and exports one FBX per species into Assets/Hogwarts/Models:
  Tree_Pine_HD.fbx, Tree_Fir_HD.fbx, Tree_Oak_HD.fbx, Tree_Bush_HD.fbx
Objects are named <Name>_LOD0..2. Material slot 0 = "Bark", slot 1 = "Foliage" (the bush has foliage only).
Foliage normals are bent outward from the crown so the cards shade like one soft volume.
Everything is built in its own scene ("HogwartsAssets") so the user's open scene is left alone.

Run from Blender's Python console or via the MCP bridge:
    exec(open(r"<project>/HogwartsTools/blender_trees.py").read())
"""
import math
import os
import random

import bpy
from mathutils import Vector

PROJECT = os.environ.get("HOGWARTS_PROJECT", r"C:\Users\LONATH\Research_Project")
OUT = os.path.join(PROJECT, "Assets", "Hogwarts", "Models")
SCENE = "HogwartsAssets"
SUFFIX = globals().get("TREE_SUFFIX", "_HD")   # set TREE_SUFFIX = "_HD2" before exec for the fuller trees of the HD scene
FULL = SUFFIX == "_HD2"


class Geo:
    def __init__(self):
        self.v, self.n, self.f, self.uv, self.mat = [], [], [], [], []

    def add(self, verts, norms, faces, uvs, mat):
        o = len(self.v)
        self.v += verts
        self.n += norms
        for face, fuv in zip(faces, uvs):
            self.f.append([i + o for i in face])
            self.uv.append(fuv)
            self.mat.append(mat)

    def tris(self):
        return sum(len(f) - 2 for f in self.f)


# ------------------------------------------------------------------ parts
def tube(g, pts, radii, sides, uv_scale=(2.0, 0.5)):
    """Tapered tube through pts (list of Vector) with given radii; bark material."""
    rings = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        a = Vector((1, 0, 0)) if abs(d.x) < 0.9 else Vector((0, 1, 0))
        u = d.cross(a).normalized()
        w = d.cross(u).normalized()
        ring = []
        for s in range(sides + 1):
            t = s / sides * 2 * math.pi
            nrm = u * math.cos(t) + w * math.sin(t)
            ring.append((p + nrm * radii[i], nrm))
        rings.append(ring)
    verts, norms, faces, uvs = [], [], [], []
    length = 0.0
    vcoord = [0.0]
    for i in range(1, len(pts)):
        length += (pts[i] - pts[i - 1]).length
        vcoord.append(length)
    for i, ring in enumerate(rings):
        for s, (p, nrm) in enumerate(ring):
            verts.append(p)
            norms.append(nrm)
    stride = sides + 1
    for i in range(len(rings) - 1):
        for s in range(sides):
            a, b = i * stride + s, i * stride + s + 1
            c, d = (i + 1) * stride + s + 1, (i + 1) * stride + s
            faces.append([a, b, c, d])
            uvs.append([(s / sides * uv_scale[0], vcoord[i] * uv_scale[1]), ((s + 1) / sides * uv_scale[0], vcoord[i] * uv_scale[1]),
                        ((s + 1) / sides * uv_scale[0], vcoord[i + 1] * uv_scale[1]), (s / sides * uv_scale[0], vcoord[i + 1] * uv_scale[1])])
    g.add(verts, norms, faces, uvs, 0)


def branch_card(g, root, azim, pitch, length, width, droop, segs, fold, crown_axis_z, bend=0.6, roll=0.0):
    """Conifer spray card: U along the branch (0 at trunk), V across. Slight V-fold; drooping tip."""
    d = Vector((math.cos(azim) * math.cos(pitch), math.sin(azim) * math.cos(pitch), math.sin(pitch)))
    side = Vector((-math.sin(azim), math.cos(azim), 0))
    up = d.cross(side).normalized()
    if up.z < 0:
        up = -up
    # roll the card about its own axis so sprays face many directions (no edge-on cards from any view)
    side, up = side * math.cos(roll) + up * math.sin(roll), up * math.cos(roll) - side * math.sin(roll)
    verts, norms, faces, uvs = [], [], [], []
    for i in range(segs + 1):
        s = i / segs
        c = root + d * length * s + Vector((0, 0, -droop * s * s))
        hw = width * 0.5 * (0.35 + 0.65 * min(1, s * 2.5))  # narrow at the trunk
        for j, k in enumerate((-1, 0, 1)):
            p = c + side * k * hw + up * (abs(k) * hw * fold)
            radial = Vector((p.x, p.y, 0))
            radial = radial.normalized() if radial.length > 1e-4 else d
            n = (radial * bend + Vector((0, 0, 1)) * (1 - bend) + Vector((0, 0, (p.z - crown_axis_z) * 0.04))).normalized()
            verts.append(p)
            norms.append(n)
            uvs.append((s * 0.92 + 0.02, 0.5 + k * 0.5))
    fs, fu = [], []
    for i in range(segs):
        for j in range(2):
            a, b = i * 3 + j, i * 3 + j + 1
            c, e = (i + 1) * 3 + j + 1, (i + 1) * 3 + j
            fs.append([a, b, c, e])
            fu.append([uvs[a], uvs[b], uvs[c], uvs[e]])
    g.add(verts, norms, fs, fu, 1)


def leaf_cluster(g, base, up, size, quads, rot, crown_center, mat=1):
    """Broadleaf cluster: crossed quads, twig base at the bottom centre, leaning along `up`."""
    up = up.normalized()
    a = Vector((1, 0, 0)) if abs(up.x) < 0.9 else Vector((0, 1, 0))
    s0 = up.cross(a).normalized()
    for q in range(quads):
        ang = rot + q * math.pi / quads
        side = (s0 * math.cos(ang) + up.cross(s0) * math.sin(ang)).normalized()
        corners = [base - side * size * 0.5, base + side * size * 0.5,
                   base + side * size * 0.5 + up * size, base - side * size * 0.5 + up * size]
        norms = []
        for p in corners:
            n = (p - crown_center)
            n = n.normalized() if n.length > 1e-4 else up
            norms.append((n * 0.85 + Vector((0, 0, 0.35))).normalized())
        g.add(corners, norms, [[0, 1, 2, 3]], [[(0, 0), (1, 0), (1, 1), (0, 1)]], mat)


# ------------------------------------------------------------------ species
def conifer(lod, seed, height, crown_base, max_len, top_len, trunk_r, narrow):
    rnd = random.Random(seed)
    g = Geo()
    sides = (8, 6, 4)[lod]
    tube(g, [Vector((0, 0, -0.5)), Vector((0, 0, height * 0.45)), Vector((0, 0, height))],
         [trunk_r, trunk_r * 0.55, 0.04], sides)
    spacing = ((0.75, 1.25, 2.1) if FULL else (0.42, 0.8, 1.5))[lod]
    per = (6, 5, 4)[lod]
    segs = (3, 2, 1)[lod]
    widen = (1.0, 1.2, 1.4)[lod]
    z = crown_base
    k = 0
    golden = math.pi * (3 - math.sqrt(5))
    while z < height - 0.4:
        t = (z - crown_base) / (height - crown_base)
        L = (max_len * (1 - t) ** narrow + top_len * t) * (0.85 + rnd.random() * 0.3)
        for b in range(per):
            az = k * golden + b * 2 * math.pi / per + rnd.random() * 0.3
            pitch = math.radians(-22 + 38 * t + rnd.uniform(-6, 6))
            root = Vector((0, 0, z + rnd.uniform(-0.12, 0.12)))
            roll = rnd.uniform(-1.1, 1.1)
            branch_card(g, root, az, pitch, L * widen, L * 1.05 * widen, L * 0.22 * (1 - t), segs, 0.55, height * 0.5, roll=roll)
        z += spacing * (0.85 + rnd.random() * 0.3)
        k += 1
    # leader tuft
    for b in range(3):
        branch_card(g, Vector((0, 0, height - 0.9)), b * 2.1, math.radians(62), 1.3, 1.0, 0, 1, 0.2, height * 0.5)
    return g


def broadleaf(lod, seed):
    rnd = random.Random(seed)
    g = Geo()
    center = Vector((0, 0, 8.2))
    rad = Vector((4.6, 4.6, 3.7))
    sides = (8, 6, 4)[lod]
    tube(g, [Vector((0, 0, -0.6)), Vector((0, 0, 2.5)), Vector((0, 0, 5.2))], [0.62, 0.5, 0.4], sides)
    limbs = []
    nl = 5
    for i in range(nl):
        az = i * 2 * math.pi / nl + rnd.uniform(-0.3, 0.3)
        start = Vector((0, 0, 4.4 + rnd.uniform(0, 1.0)))
        end = center + Vector((math.cos(az) * rad.x * 0.62, math.sin(az) * rad.y * 0.62, rnd.uniform(-0.6, 1.4)))
        mid = start.lerp(end, 0.5) + Vector((0, 0, 0.6))
        if lod < 2:
            tube(g, [start, mid, end], [0.3, 0.2, 0.08], (6, 4, 3)[lod])
        limbs.append((start, end, az))
    count = (70, 28, 12)[lod]
    quads = (3, 2, 2)[lod]
    size = ((3.2, 4.2, 5.6) if FULL else (2.7, 3.6, 4.8))[lod]
    for i in range(count):
        # points on an ellipsoid shell, biased to the outside and upper half
        while True:
            v = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.75, 1)))
            if 0.35 < v.length <= 1:
                break
        r = 0.55 + 0.45 * rnd.random() ** 0.5
        p = center + Vector((v.x * rad.x, v.y * rad.y, v.z * rad.z)) * r
        out = (p - center).normalized()
        upv = (out * 0.7 + Vector((0, 0, 0.6))).normalized()
        base = p - upv * size * 0.45
        leaf_cluster(g, base, upv, size * (0.85 + rnd.random() * 0.3), quads, rnd.random() * math.pi, center)
        if lod == 0 and i % 3 == 0:
            # twig from the nearest limb end to the cluster
            s, e, _ = min(limbs, key=lambda l: (l[1] - p).length)
            tube(g, [e, e.lerp(base, 0.5), base], [0.07, 0.05, 0.025], 3)
    return g


def bush(lod, seed):
    rnd = random.Random(seed)
    g = Geo()
    center = Vector((0, 0, 0.75))
    count = (22, 9)[min(lod, 1)]
    size = (1.25, 1.8)[min(lod, 1)]
    for i in range(count):
        az = rnd.random() * 2 * math.pi
        out = Vector((math.cos(az), math.sin(az), rnd.uniform(0.1, 0.9))).normalized()
        base = center + Vector((out.x * 0.6, out.y * 0.6, 0)) - Vector((0, 0, 0.75))
        leaf_cluster(g, base, (out * 0.6 + Vector((0, 0, 0.8))).normalized(), size * (0.8 + rnd.random() * 0.4), 2, rnd.random() * 3, center, mat=0)
    return g


# ------------------------------------------------------------------ Blender plumbing
def material(name, color):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
    return m


def to_object(name, g, mats, coll):
    me = bpy.data.meshes.get(name)
    if me:
        bpy.data.meshes.remove(me)
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in g.v], [], g.f)
    me.update()
    uvl = me.uv_layers.new(name="UVMap")
    li = 0
    for poly, fuv in zip(me.polygons, g.uv):
        for k in range(poly.loop_total):
            uvl.data[poly.loop_start + k].uv = fuv[k]
    used = sorted(set(g.mat))
    for m in mats:
        me.materials.append(m)
    for poly, mi in zip(me.polygons, g.mat):
        poly.material_index = mi
        poly.use_smooth = True
    me.normals_split_custom_set_from_vertices([tuple(n) for n in g.n])
    ob = bpy.data.objects.get(name)
    if ob:
        bpy.data.objects.remove(ob)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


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
                                 bake_space_transform=True, mesh_smooth_type="OFF", use_mesh_modifiers=True,
                                 add_leaf_bones=False, bake_anim=False, path_mode="STRIP")
    finally:
        win.scene = prev


def build_all():
    os.makedirs(OUT, exist_ok=True)
    scn = bpy.data.scenes.get(SCENE) or bpy.data.scenes.new(SCENE)
    coll = bpy.data.collections.get("HogwartsTrees")
    if coll is None:
        coll = bpy.data.collections.new("HogwartsTrees")
        scn.collection.children.link(coll)
    bark = material("Bark", (0.25, 0.19, 0.14, 1))
    needles = material("Foliage", (0.12, 0.22, 0.10, 1))
    report = []
    species = {
        "Tree_Pine": (lambda l: conifer(l, 11, 14.5, 2.4, 3.5, 0.5, 0.3, 1.0), [bark, needles], 3),
        "Tree_Fir": (lambda l: conifer(l, 23, 22.5, 2.8, 3.1, 0.35, 0.42, 1.15), [bark, needles], 3),
        "Tree_Oak": (lambda l: broadleaf(l, 5), [bark, needles], 3),
        "Tree_Bush": (lambda l: bush(l, 9), [needles], 2),
    }
    if FULL:                                               # wider skirts and heavier lower boughs, made for the dense HD needle card
        species["Tree_Pine"] = (lambda l: conifer(l, 11, 17.0, 1.6, 4.3, 0.6, 0.32, 0.85), [bark, needles], 3)
        species["Tree_Fir"] = (lambda l: conifer(l, 23, 25.0, 1.8, 4.6, 0.5, 0.45, 0.95), [bark, needles], 3)
    for idx, (name, (fn, mats, nlod)) in enumerate(species.items()):
        objs = []
        for l in range(nlod):
            g = fn(l)
            ob = to_object(f"{name}_LOD{l}", g, mats, coll)
            ob.location = (idx * 14.0, l * 14.0, 0)  # laid out side by side for viewing; export uses local space
            objs.append(ob)
            report.append(f"{name}_LOD{l}: {g.tris()} tris")
        for o in objs:
            o["export_loc"] = tuple(o.location)
            o.location = (0, 0, 0)
        export(objs, os.path.join(OUT, f"{name}{SUFFIX}.fbx"))
        for o in objs:
            o.location = o["export_loc"]
    return report


if __name__ == "__main__" or True:
    print("\n".join(build_all()))
