# Rigs and animates the "Red Dragon" model for the dragon flyover in the Hogwarts HD scene.
# Model: "Red Dragon" by Tomek Zamojski, poly.pizza/m/5SgYrV6nhws, Creative Commons Attribution (credit required).
# Run: blender -b --factory-startup -P HogwartsTools/blender_dragon.py -- <path to dragon.glb>
# Output: Assets/Hogwarts/Models/Creatures/Dragon_Red.fbx with the clips "Fly" (flapping) and "Glide".
import bpy, math, os, sys
import numpy as np
from mathutils import Vector, Quaternion

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else r"C:/Users/LONATH/Research_Project_Backups/downloads/red-dragon/dragon.glb"
OUT = os.path.join(ROOT, "Assets/Hogwarts/Models/Creatures/Dragon_Red.fbx")
PREVIEW = os.environ.get("DRAGON_PREVIEW")  # folder for a flap preview strip, optional

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
mesh = next(o for o in bpy.data.objects if o.type == 'MESH')
for o in list(bpy.data.objects):
    if o is not mesh and o.type != 'MESH': bpy.data.objects.remove(o)
bpy.context.view_layer.objects.active = mesh
mesh.select_set(True)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
mesh.name = "Dragon_Mesh"
# the model faces -Y, +Z up, +X is the dragon's left wing

# ------------------------------------------------------------------ skeleton
arm_data = bpy.data.armatures.new("Dragon_Armature")
arm = bpy.data.objects.new("Dragon_Rig", arm_data)
bpy.context.scene.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
eb = arm_data.edit_bones
def bone(name, head, tail, parent=None, deform=True):
    b = eb.new(name); b.head = Vector(head); b.tail = Vector(tail); b.use_deform = deform
    if parent: b.parent = eb[parent]; b.use_connect = (Vector(head) - eb[parent].tail).length < 1e-4
    return b
bone("Root", (0, 0.5, 0), (0, 0.5, 1.0), deform=False)           # points up: local Y = world Z, used for the body bob
bone("Spine", (0, 1.8, 1.7), (0, -0.6, 2.7), "Root")
bone("Neck1", (0, -0.6, 2.7), (0, -2.6, 3.2), "Spine")
bone("Neck2", (0, -2.6, 3.2), (0, -4.6, 3.3), "Neck1")
bone("Head", (0, -4.6, 3.3), (0, -6.1, 3.1), "Neck2")
bone("Tail1", (0, 1.8, 1.7), (0, 3.8, 0.9), "Spine")
bone("Tail2", (0, 3.8, 0.9), (0, 5.8, 1.45), "Tail1")
bone("Tail3", (0, 5.8, 1.45), (0, 7.6, 1.4), "Tail2")
bone("Tail4", (0, 7.6, 1.4), (0, 9.46, 0.76), "Tail3")
for s, side in ((1, "L"), (-1, "R")):
    bone("Wing1." + side, (1.1 * s, -0.6, 3.8), (4.0 * s, 0.0, 4.9), "Spine")
    bone("Wing2." + side, (4.0 * s, 0.0, 4.9), (8.5 * s, 0.8, 5.6), "Wing1." + side)
bpy.ops.object.mode_set(mode='OBJECT')

# ------------------------------------------------------------------ skin weights (geometric, robust on this low-poly mesh)
V = np.array([v.co[:] for v in mesh.data.vertices])
body = ["Spine", "Neck1", "Neck2", "Head", "Tail1", "Tail2", "Tail3", "Tail4"]
segs = {n: (np.array(arm_data.bones[n].head_local), np.array(arm_data.bones[n].tail_local)) for n in body}
def seg_dist(p, a, b):
    ab = b - a; t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1)
    return np.linalg.norm(p - (a + t[:, None] * ab), axis=1)
D = np.stack([seg_dist(V, *segs[n]) for n in body], 1)
Wb = 1.0 / np.maximum(D, 0.05) ** 6
Wb /= Wb.sum(1, keepdims=True)
def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)
ax = np.abs(V[:, 0])
wing = smooth(1.0, 2.0, ax) * (V[:, 2] > 3.3)        # legs and belly stay on the body
outer = smooth(3.4, 4.8, ax)
groups = {n: mesh.vertex_groups.new(name=n) for n in body + ["Wing1.L", "Wing2.L", "Wing1.R", "Wing2.R"]}
for i in range(len(V)):
    wb = 1 - wing[i]
    for j, n in enumerate(body):
        w = Wb[i, j] * wb
        if w > 0.002: groups[n].add([i], float(w), 'REPLACE')
    if wing[i] > 0:
        side = "L" if V[i, 0] > 0 else "R"
        if wing[i] * (1 - outer[i]) > 0.002: groups["Wing1." + side].add([i], float(wing[i] * (1 - outer[i])), 'REPLACE')
        if wing[i] * outer[i] > 0.002: groups["Wing2." + side].add([i], float(wing[i] * outer[i]), 'REPLACE')
mod = mesh.modifiers.new("Armature", 'ARMATURE'); mod.object = arm
mesh.parent = arm

# ------------------------------------------------------------------ animation
FPS = 30
bpy.context.scene.render.fps = FPS
pb = arm.pose.bones
for p in pb: p.rotation_mode = 'QUATERNION'
def rot(name, axis_world, deg):
    m = arm_data.bones[name].matrix_local.to_3x3().inverted()
    return Quaternion((m @ Vector(axis_world)).normalized(), math.radians(deg))
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)

def key_pose(f, wing1, wing2, bob, pitch, tail_phase, tail_amp, neck):
    for side, s in (("L", -1), ("R", 1)):       # rotation about +Y lowers the +X wing: up = -angle on the left
        pb["Wing1." + side].rotation_quaternion = rot("Wing1." + side, Y, s * wing1)
        pb["Wing2." + side].rotation_quaternion = rot("Wing2." + side, Y, s * wing2)
    pb["Root"].location = (0, bob, 0)
    pb["Spine"].rotation_quaternion = rot("Spine", X, pitch)
    pb["Neck1"].rotation_quaternion = rot("Neck1", X, -pitch * 1.2 + neck)
    for k in range(1, 5):
        ph = tail_phase - k * 0.7
        pb["Tail%d" % k].rotation_quaternion = rot("Tail%d" % k, Z, tail_amp * math.sin(ph)) @ rot("Tail%d" % k, X, tail_amp * 0.6 * math.cos(ph))
    for p in pb:
        p.keyframe_insert("rotation_quaternion", frame=f)
        p.keyframe_insert("location", frame=f)

def make_action(name, frames, pose_at):
    arm.animation_data_create()
    act = bpy.data.actions.new(name); act.use_fake_user = True
    arm.animation_data.action = act
    for f in range(frames + 1):
        key_pose(f, *pose_at(2 * math.pi * f / frames))
    return act

# Fly: 1.2 s wing beat, outer wing lags the inner one, body rises on the downstroke
fly = make_action("Fly", 36, lambda ph: (
    6 + 38 * math.sin(ph),            # inner wing: up 44 deg, down 32 deg
    10 * math.sin(ph - 0.8) + 4,      # outer wing follows late
    -0.35 * math.sin(ph),             # body bob (m)
    2.5 * math.cos(ph),               # torso pitch
    ph, 4.0, 0))
# Glide: 2 s, wings held in a shallow V with a small tremble, slow tail sway
glide = make_action("Glide", 60, lambda ph: (
    8 + 1.5 * math.sin(2 * ph),
    2 + 1.0 * math.sin(2 * ph - 0.5),
    0.08 * math.sin(ph),
    0.8 * math.sin(ph),
    ph, 3.0, 0))
for act in (fly, glide):
    tr = arm.animation_data.nla_tracks.new(); tr.name = act.name
    tr.strips.new(act.name, 0, act)
arm.animation_data.action = None

# ------------------------------------------------------------------ preview strip (checks the weights deform sensibly)
if PREVIEW:
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_WORKBENCH'; sc.display.shading.color_type = 'MATERIAL'
    sc.render.resolution_x, sc.render.resolution_y = 480, 360
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    arm.animation_data.action = fly
    for f, (pos, tgt) in enumerate([((0, -30, 12), (0, 0, 3))] * 4 + [((24, -18, 10), (0, 0, 3))] * 4):
        cam.location = pos; cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
        sc.frame_set([0, 9, 18, 27][f % 4])
        sc.render.filepath = os.path.join(PREVIEW, "flap_%d.png" % f)
        bpy.ops.render.render(write_still=True)
    arm.animation_data.action = None

# ------------------------------------------------------------------ export
os.makedirs(os.path.dirname(OUT), exist_ok=True)
bpy.ops.object.select_all(action='DESELECT')
arm.select_set(True); mesh.select_set(True)
bpy.ops.export_scene.fbx(filepath=OUT, use_selection=True, object_types={'ARMATURE', 'MESH'},
                         apply_scale_options='FBX_SCALE_UNITS', bake_space_transform=False,
                         axis_forward='-Z', axis_up='Y', add_leaf_bones=False,
                         bake_anim=True, bake_anim_use_all_actions=True, bake_anim_use_nla_strips=False,
                         bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.0,
                         mesh_smooth_type='FACE', path_mode='COPY', embed_textures=False)
print("EXPORTED", OUT, "verts", len(V), "tris", sum(len(p.vertices) - 2 for p in mesh.data.polygons))
