# Keys the Fly and Glide clips of the Hogwarts dragon (Dragon_Rig, made by Blender/build_dragon.py).
# Run inside Blender with the dragon built:  exec(open(r"<this file>").read())
# Fly: 1.6 s wing beat (power stroke, wings fold back at the elbow on the way up). Glide: 4 s soaring.
import bpy, math
from mathutils import Vector, Quaternion
sc = bpy.context.scene; sc.render.fps = 30
arm = bpy.data.objects["Dragon_Rig"]; pb = arm.pose.bones
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
def rot(name, axis, deg):
    m = arm.data.bones[name].matrix_local.to_3x3().inverted()
    return Quaternion((m @ Vector(axis)).normalized(), math.radians(deg))
def ident():
    for p in pb: p.rotation_mode = 'QUATERNION'; p.rotation_quaternion = (1, 0, 0, 0); p.location = (0, 0, 0)
def key(f):
    for p in pb:
        p.keyframe_insert("rotation_quaternion", frame=f); p.keyframe_insert("location", frame=f)
def ease(x): return 0.5 - 0.5 * math.cos(math.pi * x)

def fly_pose(u):
    D = 0.45   # downstroke share of the beat
    if u < D:
        k = u / D; A = 12 + 46 * math.cos(math.pi * k); fold = 0.0
        outer = -14 * math.sin(math.pi * k); spread = 1.0; sweep = 10 * (1 - 2 * k)
    else:
        k = (u - D) / (1 - D); A = 12 - 46 * math.cos(math.pi * k); fold = math.sin(math.pi * k)
        outer = 18 * math.sin(math.pi * k); spread = 1 - 0.6 * math.sin(math.pi * k); sweep = -10 + 20 * ease(k)
    lift = math.sin(2 * math.pi * (u - 0.12))
    return A, fold, outer, spread, sweep, lift

def apply_wings(A, fold, outer, spread, sweep):
    # L is the +X side. A positive A raises the wing; sweep > 0 swings it forward; fold bends the elbow back.
    for side, s in (("L", -1), ("R", 1)):
        b = -s
        pb["Shoulder." + side].rotation_quaternion = rot("Shoulder." + side, Y, 0.25 * A * s)
        pb["Wing1." + side].rotation_quaternion = rot("Wing1." + side, Y, 0.75 * A * s) @ rot("Wing1." + side, Z, -sweep * b)
        pb["Wing2." + side].rotation_quaternion = rot("Wing2." + side, Z, 40 * fold * b) @ rot("Wing2." + side, Y, -outer * s * 0.6)
        for i in range(4):
            f = "Finger%d" % (i + 1); back = (1 - spread) * (12 + 8 * i)
            pb[f + "A." + side].rotation_quaternion = rot(f + "A." + side, Z, back * b) @ rot(f + "A." + side, Y, -outer * s * 0.5)
            pb[f + "B." + side].rotation_quaternion = rot(f + "B." + side, Y, -outer * 0.5 * s)
        pb["Thumb." + side].rotation_quaternion = rot("Thumb." + side, Z, 20 * fold * b)

def apply_body(lift, pitch, ph, tail_amp, look=0.0, bob=0.5, jaw=4.0):
    pb["Root"].location = (0, bob * lift, 0)              # Root points up: its local Y is world up
    pb["Spine"].rotation_quaternion = rot("Spine", X, -0.4 * pitch)
    pb["Chest"].rotation_quaternion = rot("Chest", X, -0.6 * pitch)
    # the neck soaks up the heave so the head stays steady, like a bird's
    for i, n in enumerate(("Neck1", "Neck2", "Neck3")):
        pb[n].rotation_quaternion = rot(n, X, (0.5 * pitch + 3.5 * lift * bob / 0.5) * (0.55 - 0.12 * i)) @ rot(n, Z, look * 0.3)
    pb["Head"].rotation_quaternion = rot("Head", X, -2) @ rot("Head", Z, look * 0.3)
    pb["Jaw"].rotation_quaternion = rot("Jaw", X, jaw)
    for i in range(1, 9):
        p = ph - 0.55 * i
        pb["Tail%d" % i].rotation_quaternion = rot("Tail%d" % i, X, tail_amp * math.sin(p) * (0.45 + 0.1 * i)) @ \
                                               rot("Tail%d" % i, Z, tail_amp * 0.4 * math.sin(p * 0.5 + i))
    for side in ("L", "R"):   # hind legs trail back under the belly, swaying a little
        pb["Thigh." + side].rotation_quaternion = rot("Thigh." + side, X, 28 + 4 * math.sin(ph - 1.0))
        pb["Shin." + side].rotation_quaternion = rot("Shin." + side, X, -12 + 3 * math.sin(ph - 1.6))
        pb["Foot." + side].rotation_quaternion = rot("Foot." + side, X, 35 + 4 * math.sin(ph - 2.0))
        pb["Toes." + side].rotation_quaternion = rot("Toes." + side, X, 25)

arm.animation_data_create(); ad = arm.animation_data
for n in ("Fly", "Glide"):
    a = bpy.data.actions.get(n)
    if a: bpy.data.actions.remove(a)
for tr in list(ad.nla_tracks): ad.nla_tracks.remove(tr)
act = bpy.data.actions.new("Fly"); act.use_fake_user = True; ad.action = act
N = 48
for f in range(0, N + 1, 2):
    u = (f % N) / N
    ident(); A, fold, outer, spread, sweep, lift = fly_pose(u)
    apply_wings(A, fold, outer, spread, sweep)
    apply_body(lift, 3 * math.sin(2 * math.pi * (u - 0.05)), 2 * math.pi * u, 4.0)
    key(f)
act = bpy.data.actions.new("Glide"); act.use_fake_user = True; ad.action = act
N = 120
for f in range(0, N + 1, 4):
    u = (f % N) / N; w = 2 * math.pi * u
    ident()
    apply_wings(14 + 1.5 * math.sin(2 * w), 0.08, -4 - 2 * math.sin(2 * w + 0.6), 1.0, 2.0)   # wings held up in a V
    apply_body(0.25 * math.sin(w), 1.0 * math.sin(w), w, 2.5, look=6 * math.sin(w), bob=0.4, jaw=4 + 6 * max(0, math.sin(w)))
    key(f)
for n in ("Fly", "Glide"):
    tr = ad.nla_tracks.new(); tr.name = n; tr.strips.new(n, 0, bpy.data.actions[n]); tr.mute = True
ad.action = bpy.data.actions["Fly"]
sc.frame_start, sc.frame_end = 0, 47
print("animated:", [a.name for a in bpy.data.actions])
