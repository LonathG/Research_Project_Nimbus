# Builds the Hogwarts dragon (a wyvern: wings are its front limbs) from scratch in the open Blender file.
# Modelled after the user's reference picture: heavy red body, tan belly plates, swept-back horns, spikes from
# neck to tail tip, thick hind legs, ragged leathery wings with finger bones and claws.
# Run inside Blender:  exec(open(r"<this file>").read())
# Makes the collection "Dragon" with Dragon_Rig (armature), Dragon_Body and Dragon_Wings (skinned meshes).
import bpy, bmesh, math, random
import numpy as np
from mathutils import Vector, Quaternion, Matrix
from mathutils.bvhtree import BVHTree

random.seed(3)
sc = bpy.context.scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
col = bpy.data.collections.get("Dragon") or bpy.data.collections.new("Dragon")
if col.name not in sc.collection.children: sc.collection.children.link(col)
for o in list(col.objects): bpy.data.objects.remove(o)
for m in list(bpy.data.meshes):
    if m.users == 0: bpy.data.meshes.remove(m)

# ------------------------------------------------------------------ skeleton for the skin modifier
# facing -Y, Z up, metres; about 25 m nose to tail, 26 m wingspan
P, R, E = {}, {}, []
WS = 1.4   # wing length factor: the wings reach out this much further from the shoulder (about 33 m span)
def wp(x, y, z, s):
    return Vector(((2.0 + (x - 2.0) * WS) * s, -3.0 + (y + 3.0) * WS, 3.0 + (z - 3.0) * WS * 0.8))
def p(n, co, r): P[n] = Vector(co); R[n] = r if isinstance(r, tuple) else (r, r)
def e(a, b): E.append((a, b))
def chain(names):
    for a, b in zip(names, names[1:]): e(a, b)
p('nose', (0, -11.0, 3.0), (0.2, 0.14)); p('snout', (0, -10.3, 3.08), (0.36, 0.28)); p('muzzle', (0, -9.5, 3.2), (0.5, 0.42))
p('skull', (0, -8.6, 3.42), (0.66, 0.62)); p('occiput', (0, -7.9, 3.45), (0.62, 0.62))
p('neck1', (0, -7.1, 3.1), (0.74, 0.78)); p('neck2', (0, -6.0, 2.5), (1.05, 1.1)); p('neck3', (0, -4.9, 1.9), (1.4, 1.45))
p('chest', (0, -3.4, 1.3), (2.05, 2.1)); p('ribs', (0, -1.6, 1.0), (2.15, 2.05)); p('belly', (0, 0.2, 0.9), (1.9, 1.8))
p('pelvis', (0, 1.9, 1.0), (1.6, 1.5))
chain(['nose', 'snout', 'muzzle', 'skull', 'occiput', 'neck1', 'neck2', 'neck3', 'chest', 'ribs', 'belly', 'pelvis'])
p('jaw0', (0, -8.3, 2.78), (0.5, 0.3)); p('jaw1', (0, -9.3, 2.58), (0.38, 0.22)); p('jaw2', (0, -10.3, 2.52), (0.24, 0.14)); p('jaw3', (0, -10.85, 2.56), (0.13, 0.08))
e('neck1', 'jaw0'); chain(['jaw0', 'jaw1', 'jaw2', 'jaw3'])
TAIL = [(0, 3.6, 1.0, 1.25), (0, 5.3, 0.95, 0.98), (0, 7.0, 0.95, 0.74), (0, 8.7, 1.0, 0.54), (0, 10.3, 1.12, 0.38),
        (0, 11.8, 1.32, 0.25), (0, 13.1, 1.62, 0.14), (0, 14.1, 1.95, 0.05)]
prev = 'pelvis'
for i, (x, y, z, r) in enumerate(TAIL):
    n = 'tail%d' % i; p(n, (x, y, z), r); e(prev, n); prev = n
for s, S in ((1, 'L'), (-1, 'R')):
    p('brow' + S, (0.42 * s, -8.75, 3.78), 0.2); e('skull', 'brow' + S)
    p('cheek' + S, (0.55 * s, -8.2, 3.05), 0.3); e('occiput', 'cheek' + S)
    # big shoulder muscles carry the wings
    p('shoulder' + S, (1.45 * s, -3.2, 2.6), (1.0, 1.0)); e('chest', 'shoulder' + S)
    p('wroot' + S, (2.0 * s, -3.0, 3.0), 0.66); e('shoulder' + S, 'wroot' + S)
    p('welbow' + S, wp(5.0, -2.2, 4.0, s), 0.5); e('wroot' + S, 'welbow' + S)
    p('wwrist' + S, wp(8.6, -3.4, 4.4, s), 0.34); e('welbow' + S, 'wwrist' + S)
    p('thumb' + S, wp(9.0, -4.3, 4.85, s), 0.16); e('wwrist' + S, 'thumb' + S)
    for k, tip in enumerate([(13.0, -1.4, 4.2), (12.4, 2.6, 3.4), (9.8, 5.0, 2.8), (6.6, 5.6, 2.3)]):
        tipv = wp(tip[0], tip[1], tip[2], s); w = P['wwrist' + S]
        mid = w.lerp(tipv, 0.45) + Vector((0, 0, 0.25))
        p('f%dm' % k + S, mid, 0.16 - 0.02 * k); e('wwrist' + S, 'f%dm' % k + S)
        p('f%dt' % k + S, tipv, 0.07); e('f%dm' % k + S, 'f%dt' % k + S)
    # heavy hind legs hanging down and back, as in flight
    p('hip' + S, (1.35 * s, 1.5, 0.5), (1.3, 1.35)); e('pelvis', 'hip' + S)
    p('knee' + S, (1.6 * s, 0.3, -0.8), 0.8); e('hip' + S, 'knee' + S)
    p('ankle' + S, (1.5 * s, 1.6, -1.8), 0.42); e('knee' + S, 'ankle' + S)
    p('foot' + S, (1.45 * s, 1.3, -2.65), 0.32); e('ankle' + S, 'foot' + S)
    p('toes' + S, (1.45 * s, 0.7, -3.05), 0.18); e('foot' + S, 'toes' + S)
names = list(P)
me = bpy.data.meshes.new("Dragon_Body")
me.from_pydata([P[n] for n in names], [(names.index(a), names.index(b)) for a, b in E], [])
body = bpy.data.objects.new("Dragon_Body", me); col.objects.link(body)
sk = body.modifiers.new("Skin", 'SKIN'); sk.branch_smoothing = 0.7; sk.use_smooth_shade = True
for i, n in enumerate(names): me.skin_vertices[0].data[i].radius = R[n]
me.skin_vertices[0].data[names.index('pelvis')].use_root = True
sub = body.modifiers.new("Subsurf", 'SUBSURF'); sub.levels = 2
bpy.context.view_layer.objects.active = body; body.select_set(True)
for m in list(body.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)

# ------------------------------------------------------------------ horns, teeth, claws, spikes
def cone(bm, base, tip, r, segs=8, bend=None, rings=6):
    axis = tip - base; L = axis.length; q = axis.normalized().to_track_quat('Z', 'Y')
    vr = []
    for i in range(rings):
        t = i / (rings - 1); c = base + axis * t
        if bend is not None: c = c + bend * math.sin(t * math.pi * 0.5) * L * 0.3
        rr = r * (1 - t) ** 1.15
        if i == rings - 1: vr.append([bm.verts.new(c)]); continue
        vr.append([bm.verts.new(c + q @ Vector((math.cos(a) * rr, math.sin(a) * rr, 0)))
                   for a in [2 * math.pi * k / segs for k in range(segs)]])
    for i in range(rings - 1):
        A, B = vr[i], vr[i + 1]
        for k in range(segs):
            if len(B) == 1: bm.faces.new((A[k], A[(k + 1) % segs], B[0]))
            else: bm.faces.new((A[k], A[(k + 1) % segs], B[(k + 1) % segs], B[k]))
    bm.faces.new(list(reversed(vr[0])))
dg = bpy.context.evaluated_depsgraph_get()
tree = BVHTree.FromObject(body, dg)
def surface(origin, direction):
    hit = tree.ray_cast(Vector(origin), Vector(direction).normalized())
    return hit[0]
horn = bmesh.new(); teeth = bmesh.new()
for s in (1, -1):
    cone(horn, Vector((0.38 * s, -8.0, 3.7)), Vector((1.05 * s, -5.7, 4.75)), 0.26, bend=Vector((0.1 * s, 0.2, -1.0)))
    cone(horn, Vector((0.55 * s, -7.9, 3.35)), Vector((1.45 * s, -6.5, 3.45)), 0.15, bend=Vector((0, 0, -1)))
    for k in range(4):   # cheek and jaw frills
        cone(horn, Vector((0.62 * s, -8.3 + 0.28 * k, 2.95 - 0.06 * k)), Vector((1.15 * s, -7.6 + 0.32 * k, 2.75 - 0.1 * k)), 0.07)
    cone(horn, Vector((0.12 * s, -10.6, 3.2)), Vector((0.16 * s, -10.35, 3.5)), 0.06)   # nose horns
    # teeth: upper row pointing down, lower row up
    for k in range(9):
        y = -10.8 + 0.32 * k
        top = surface((0.0, y, 5), (0, 0, -1));
        x = (0.18 + 0.03 * k) * s
        cone(teeth, Vector((x, y, 2.86 - 0.02 * k)), Vector((x, y - 0.05, 2.58 - 0.02 * k)), 0.05 + 0.004 * k, segs=5, rings=3)
        cone(teeth, Vector((x * 0.95, y + 0.1, 2.6 + 0.0 * k)), Vector((x * 0.95, y + 0.05, 2.84)), 0.04 + 0.003 * k, segs=5, rings=3)
    # claws: wing thumb and finger tips, three toes per foot
    cone(horn, wp(9.0, -4.3, 4.85, s), wp(9.0, -4.3, 4.85, s) + Vector((0.35 * s, -0.8, 0.3)), 0.13, bend=Vector((0, -0.3, -1)))
    for tip in [(13.0, -1.4, 4.2), (12.4, 2.6, 3.4), (9.8, 5.0, 2.8), (6.6, 5.6, 2.3)]:
        t = wp(tip[0], tip[1], tip[2], s); d = (t - wp(8.6, -3.4, 4.4, s)).normalized()
        cone(horn, t - d * 0.1, t + d * 0.55, 0.07, bend=Vector((0, 0, -1)))
    for k in (-1, 0, 1):
        b = Vector((1.45 * s + 0.18 * k, 0.55, -3.05)); cone(horn, b, b + Vector((0.08 * k, -0.45, -0.25)), 0.09, bend=Vector((0, 0, -1)))
# dorsal spikes from the back of the head to the tail tip
for y in np.arange(-7.6, 13.9, 0.62):
    top = surface((0, float(y), 12), (0, 0, -1))
    if top is None: continue
    t = (y + 7.6) / 21.5
    h = 0.75 * math.sin(math.pi * min(1, t * 1.6 + 0.15)) ** 0.7 * (1 - 0.55 * t) + 0.12
    if y > 9: h *= 1.15   # the tail keeps proud spikes, as in the picture
    base = top - Vector((0, 0, 0.12))
    cone(horn, base, base + Vector((0, h * 0.75, h * 1.15)), h * 0.42, segs=6, bend=Vector((0, 1, 0)))
    if -4.5 < y < 3.5:   # a second, smaller row either side of the back
        for s in (1, -1):
            side = surface((0.75 * s, float(y), 12), (0, 0, -1))
            if side is not None:
                b2 = side - Vector((0, 0, 0.08)); cone(horn, b2, b2 + Vector((0.25 * s, h * 0.4, h * 0.5)), h * 0.2, segs=5)
hm = bpy.data.meshes.new("Dragon_Horns"); horn.to_mesh(hm); horn.free()
tm = bpy.data.meshes.new("Dragon_Teeth"); teeth.to_mesh(tm); teeth.free()
ho = bpy.data.objects.new("Dragon_Horns", hm); col.objects.link(ho)
to = bpy.data.objects.new("Dragon_Teeth", tm); col.objects.link(to)
for m_ in (hm, tm):
    for f in m_.polygons: f.use_smooth = True

# ------------------------------------------------------------------ wing membranes (ragged trailing edge)
def edge_curve(a, b, toward, sag, n, rag):
    mid = (a + b) / 2; ctrl = mid.lerp(toward, sag * 2); out = []
    for i in range(1, n):
        t = i / n; q = (1 - t) ** 2 * a + 2 * (1 - t) * t * ctrl + t * t * b
        q = q + (toward - q).normalized() * rag * random.uniform(0, 1) * math.sin(math.pi * t)
        out.append(q)
    return out
wbm = bmesh.new()
for s, S in ((1, 'L'), (-1, 'R')):
    root, elbow, wrist = P['wroot' + S], P['welbow' + S], P['wwrist' + S]
    tips = [P['f%dt' % k + S] for k in range(4)]
    attach = Vector((1.35 * s, 1.9, 1.55)); flank = Vector((1.6 * s, -1.0, 2.05))
    ring = [root + Vector((0, 0, 0.15)), root.lerp(elbow, 0.5) + Vector((0, -0.25, 0.1)), elbow + Vector((0, -0.25, 0)),
            elbow.lerp(wrist, 0.5) + Vector((0, -0.25, 0)), wrist, wrist.lerp(tips[0], 0.5) + Vector((0, -0.08, 0.2)), tips[0]]
    for a, b in zip(tips, tips[1:]):
        ring += edge_curve(a, b, wrist, 0.28, 9, 0.12) + [b]
    ring += edge_curve(tips[3], attach, elbow.lerp(root, 0.5), 0.2, 12, 0.12) + [attach, flank]
    vs = [wbm.verts.new(q) for q in ring]
    es = [wbm.edges.new((vs[i], vs[(i + 1) % len(vs)])) for i in range(len(vs))]
    bmesh.ops.triangle_fill(wbm, use_beauty=True, use_dissolve=False, edges=es)
bmesh.ops.subdivide_edges(wbm, edges=wbm.edges[:], cuts=3, use_grid_fill=True)
bmesh.ops.triangulate(wbm, faces=wbm.faces[:])
bmesh.ops.beautify_fill(wbm, faces=wbm.faces[:], edges=wbm.edges[:])
inner = [v for v in wbm.verts if not v.is_boundary]
for _ in range(6): bmesh.ops.smooth_vert(wbm, verts=inner, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
# a slight billow between the fingers, so the membrane looks like stretched skin, not a flat plate
for v in inner:
    v.co.z -= 0.18 * math.sin(min(1.0, abs(v.co.x) / 12.0) * math.pi)
wm = bpy.data.meshes.new("Dragon_Wings"); wbm.to_mesh(wm); wbm.free()
wings = bpy.data.objects.new("Dragon_Wings", wm); col.objects.link(wings)
for f in wm.polygons: f.use_smooth = True

# ------------------------------------------------------------------ materials (procedural; baked to textures for Unity)
def fresh(name):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type not in ('BSDF_PRINCIPLED', 'OUTPUT_MATERIAL'): nt.nodes.remove(n)
    return m, nt, next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
def mixc(nt, fac, a, b):
    m = nt.nodes.new('ShaderNodeMix'); m.data_type = 'RGBA'
    nt.links.new(fac, m.inputs['Factor'])
    if isinstance(a, tuple): m.inputs[6].default_value = a
    else: nt.links.new(a, m.inputs[6])
    if isinstance(b, tuple): m.inputs[7].default_value = b
    else: nt.links.new(b, m.inputs[7])
    return m.outputs[2]
def maprange(nt, val, a, b, smooth=True):
    m = nt.nodes.new('ShaderNodeMapRange'); m.inputs['From Min'].default_value = a; m.inputs['From Max'].default_value = b
    if smooth: m.interpolation_type = 'SMOOTHSTEP'
    nt.links.new(val, m.inputs['Value']); return m.outputs['Result']
# body: deep red scales, darker on top, tan banded belly plates underneath
bm_, nt, bsdf = fresh("M_Dragon_Body"); L = nt.links
tc = nt.nodes.new('ShaderNodeTexCoord')
sep = nt.nodes.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Normal'], sep.inputs[0])
sepo = nt.nodes.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Object'], sepo.inputs[0])
belly = maprange(nt, sep.outputs['Z'], -0.25, -0.6)                     # faces pointing down
band = nt.nodes.new('ShaderNodeMath'); band.operation = 'SINE'
mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = 9.0
L.new(sepo.outputs['Y'], mul.inputs[0]); L.new(mul.outputs[0], band.inputs[0])
plate_line = maprange(nt, band.outputs[0], 0.75, 0.98)
vor = nt.nodes.new('ShaderNodeTexVoronoi'); vor.feature = 'DISTANCE_TO_EDGE'; vor.inputs['Scale'].default_value = 9.0
L.new(tc.outputs['Object'], vor.inputs['Vector'])
scale_edge = maprange(nt, vor.outputs['Distance'], 0.0, 0.1)            # 0 in the grooves, 1 on the scale
noise = nt.nodes.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 0.6
L.new(tc.outputs['Object'], noise.inputs['Vector'])
red = mixc(nt, noise.outputs['Fac'], (0.2, 0.035, 0.022, 1), (0.36, 0.07, 0.035, 1))
top_dark = maprange(nt, sep.outputs['Z'], 0.3, 0.9)
red = mixc(nt, top_dark, red, (0.16, 0.025, 0.02, 1))
tan = mixc(nt, plate_line, (0.36, 0.27, 0.13, 1), (0.16, 0.1, 0.05, 1))
col_ = mixc(nt, belly, red, tan)
groove = mixc(nt, scale_edge, (0.06, 0.01, 0.01, 1), col_)
groove_b = mixc(nt, belly, groove, col_)       # belly plates have no small scales, only their bands
L.new(groove_b, bsdf.inputs['Base Color'])
h = nt.nodes.new('ShaderNodeMath'); h.operation = 'MAXIMUM'
L.new(scale_edge, h.inputs[0]); L.new(belly, h.inputs[1])
h2 = nt.nodes.new('ShaderNodeMath'); h2.operation = 'SUBTRACT'
L.new(h.outputs[0], h2.inputs[0]); L.new(plate_line, h2.inputs[1])
bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.7; bump.inputs['Distance'].default_value = 0.06
L.new(h2.outputs[0], bump.inputs['Height']); L.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
bsdf.inputs['Roughness'].default_value = 0.42
# horns, spikes, claws: old ivory darkening to the tips
hm_, nt, hb = fresh("M_Dragon_Horn"); hb.inputs['Base Color'].default_value = (0.3, 0.25, 0.17, 1); hb.inputs['Roughness'].default_value = 0.5
tm_, nt, tb = fresh("M_Dragon_Teeth"); tb.inputs['Base Color'].default_value = (0.8, 0.74, 0.6, 1); tb.inputs['Roughness'].default_value = 0.35
# membrane: orange-red leather with darker veins
mm_, nt, mb = fresh("M_Dragon_Membrane"); L = nt.links
tc = nt.nodes.new('ShaderNodeTexCoord')
v1 = nt.nodes.new('ShaderNodeTexVoronoi'); v1.feature = 'DISTANCE_TO_EDGE'; v1.inputs['Scale'].default_value = 0.35
L.new(tc.outputs['Object'], v1.inputs['Vector'])
v2 = nt.nodes.new('ShaderNodeTexVoronoi'); v2.feature = 'DISTANCE_TO_EDGE'; v2.inputs['Scale'].default_value = 1.2
L.new(tc.outputs['Object'], v2.inputs['Vector'])
vein1 = maprange(nt, v1.outputs['Distance'], 0.0, 0.03); vein2 = maprange(nt, v2.outputs['Distance'], 0.0, 0.025)
nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.8; L.new(tc.outputs['Object'], nz.inputs['Vector'])
skin = mixc(nt, nz.outputs['Fac'], (0.25, 0.05, 0.025, 1), (0.4, 0.1, 0.045, 1))
c1 = mixc(nt, vein1, (0.12, 0.02, 0.012, 1), skin)
c2 = mixc(nt, vein2, (0.2, 0.04, 0.02, 1), c1)
L.new(c2, mb.inputs['Base Color']); mb.inputs['Roughness'].default_value = 0.6
mm_.use_backface_culling = False
for o, m in ((body, bm_), (ho, hm_), (to, tm_), (wings, mm_)):
    o.data.materials.clear(); o.data.materials.append(m)
bpy.ops.object.select_all(action='DESELECT')
for o in (ho, to, body): o.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.object.join()

# ------------------------------------------------------------------ armature
ad = bpy.data.armatures.new("Dragon_Rig"); arm = bpy.data.objects.new("Dragon_Rig", ad); col.objects.link(arm)
ad.display_type = 'OCTAHEDRAL'; arm.show_in_front = True
bpy.ops.object.select_all(action='DESELECT'); arm.select_set(True); bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT'); eb = ad.edit_bones
def B(name, h, t, parent=None, deform=True, connect=False):
    b = eb.new(name); b.head = Vector(h); b.tail = Vector(t); b.use_deform = deform
    if parent: b.parent = eb[parent]; b.use_connect = connect
    return b
B("Root", (0, 0, -3.2), (0, 0, -1.7), deform=False)
B("Hips", P['pelvis'], P['belly'], "Root")
B("Spine", P['belly'], P['ribs'], "Hips", connect=True)
B("Chest", P['ribs'], P['chest'], "Spine", connect=True)
B("Neck1", P['chest'], P['neck3'], "Chest", connect=True)
B("Neck2", P['neck3'], P['neck2'], "Neck1", connect=True)
B("Neck3", P['neck2'], P['neck1'], "Neck2", connect=True)
B("Head", P['neck1'], P['nose'], "Neck3", connect=True)
B("Jaw", P['jaw0'], P['jaw3'], "Head")
prev, prevp = "Hips", P['pelvis']
for i, (x, y, z, r) in enumerate(TAIL):
    n = "Tail%d" % (i + 1); B(n, prevp, (x, y, z), prev, connect=i > 0); prev, prevp = n, Vector((x, y, z))
for s, S in ((1, 'L'), (-1, 'R')):
    B("Thigh." + S, P['hip' + S], P['knee' + S], "Hips")
    B("Shin." + S, P['knee' + S], P['ankle' + S], "Thigh." + S, connect=True)
    B("Foot." + S, P['ankle' + S], P['foot' + S], "Shin." + S, connect=True)
    B("Toes." + S, P['foot' + S], P['toes' + S] + Vector((0, -0.4, -0.15)), "Foot." + S, connect=True)
    B("Shoulder." + S, P['shoulder' + S] - Vector((0.8 * s, 0, 0)), P['wroot' + S], "Chest")
    B("Wing1." + S, P['wroot' + S], P['welbow' + S], "Shoulder." + S, connect=True)
    B("Wing2." + S, P['welbow' + S], P['wwrist' + S], "Wing1." + S, connect=True)
    B("Thumb." + S, P['wwrist' + S], P['thumb' + S] + (P['thumb' + S] - P['wwrist' + S]) * 0.5, "Wing2." + S)
    for k in range(4):
        B("Finger%dA." % (k + 1) + S, P['wwrist' + S], P['f%dm' % k + S], "Wing2." + S)
        B("Finger%dB." % (k + 1) + S, P['f%dm' % k + S], P['f%dt' % k + S], "Finger%dA." % (k + 1) + S, connect=True)
bpy.ops.armature.select_all(action='SELECT'); bpy.ops.armature.calculate_roll(type='GLOBAL_POS_Z')
bpy.ops.object.mode_set(mode='OBJECT')
# bone collections, so the rig is easy to animate by part
for cname, test in (("Body", lambda n: not any(k in n for k in ("Wing", "Finger", "Thumb", "Shoulder", "Thigh", "Shin", "Foot", "Toes"))),
                    ("Wings", lambda n: any(k in n for k in ("Wing", "Finger", "Thumb", "Shoulder"))),
                    ("Legs", lambda n: any(k in n for k in ("Thigh", "Shin", "Foot", "Toes")))):
    bc = ad.collections.new(cname)
    for b in ad.bones:
        if test(b.name): bc.assign(b)

# ------------------------------------------------------------------ skin weights (distance to bone segments, smoothed)
bones = [b for b in ad.bones if b.use_deform]
H = np.array([b.head_local[:] for b in bones]); T = np.array([b.tail_local[:] for b in bones])
def weigh(obj, allowed, power, keep):
    V = np.array([v.co[:] for v in obj.data.vertices])
    idx = [i for i, b in enumerate(bones) if allowed(b.name)]
    h, t = H[idx], T[idx]; ab = t - h; L2 = (ab * ab).sum(1)
    W = np.zeros((len(V), len(idx)))
    for c0 in range(0, len(V), 4000):
        ap = V[c0:c0 + 4000, None, :] - h[None]
        u = np.clip((ap * ab[None]).sum(2) / L2[None], 0, 1)
        D = np.linalg.norm(ap - u[..., None] * ab[None], axis=2)
        W[c0:c0 + 4000] = 1.0 / np.maximum(D, 0.03) ** power
    cut = np.sort(W, 1)[:, -keep][:, None]; W[W < cut] = 0; W /= W.sum(1, keepdims=True)
    for g in list(obj.vertex_groups): obj.vertex_groups.remove(g)
    for j, i in enumerate(idx):
        g = obj.vertex_groups.new(name=bones[i].name)
        for vi in np.nonzero(W[:, j] > 0.003)[0]: g.add([int(vi)], float(W[vi, j]), 'REPLACE')
weigh(body, lambda n: True, 5, 3)
weigh(wings, lambda n: any(k in n for k in ("Wing", "Finger", "Thumb", "Shoulder")) or n in ("Chest", "Spine", "Hips", "Thigh.L", "Thigh.R"), 3, 4)
for o in (body, wings):
    o.parent = arm; o.matrix_parent_inverse.identity()
    md = o.modifiers.new("Armature", 'ARMATURE'); md.object = arm
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode='WEIGHT_PAINT')
    bpy.ops.object.vertex_group_smooth(group_select_mode='ALL', factor=0.5, repeat=2)
    bpy.ops.object.vertex_group_normalize_all(lock_active=False)
    bpy.ops.object.mode_set(mode='OBJECT')
print("DRAGON BUILT: body %d tris, wings %d tris, %d bones" % (
    sum(len(f.vertices) - 2 for f in body.data.polygons), sum(len(f.vertices) - 2 for f in wings.data.polygons), len(ad.bones)))
