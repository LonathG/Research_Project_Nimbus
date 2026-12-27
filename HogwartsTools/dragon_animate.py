# Keys the Fly and Glide clips of the Hogwarts dragon (Dragon_Rig, made by Blender/build_dragon.py).
# Run inside Blender with the dragon built:  exec(open(r"<this file>").read())
# Fly: 2.2 s wing beat; the stroke travels out along the wing as a wave and the wing folds on the way up. Glide: 6 s soaring.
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

TOP, BOTTOM, DOWN = 40.0, -28.0, 0.56     # wing angle at the top and bottom of the beat; share of the beat spent pushing down
def stroke(u):
    """Wing angle over one beat: a long, smooth power stroke down, a quicker recovery up. Slope is zero at both turns."""
    u %= 1.0
    if u < DOWN: k = u / DOWN; return BOTTOM + (TOP - BOTTOM) * (0.5 + 0.5 * math.cos(math.pi * k))
    k = (u - DOWN) / (1 - DOWN); return BOTTOM + (TOP - BOTTOM) * (0.5 - 0.5 * math.cos(math.pi * k))
def upstroke(u):
    """0 on the power stroke, rising to 1 at the middle of the recovery: how folded the wing is."""
    u %= 1.0
    if u < DOWN: return 0.0
    return math.sin(math.pi * (u - DOWN) / (1 - DOWN)) ** 1.5

def apply_wings_beat(u):
    # the beat runs out along the wing like a wave: the forearm trails the arm and the fingers trail the forearm,
    # so the wing bends and whips instead of swinging like a flat board
    a0 = stroke(u); a1 = stroke(u - 0.07); a2 = stroke(u - 0.14)
    fold = upstroke(u - 0.03)
    load = math.sin(math.pi * min(1.0, (u % 1.0) / DOWN)) if (u % 1.0) < DOWN else 0.0   # air pushing the tips up on the way down
    for side, s in (("L", -1), ("R", 1)):
        b = -s
        sweep = 6 * math.cos(2 * math.pi * (u - 0.1))           # forward at the top, back at the bottom
        pb["Shoulder." + side].rotation_quaternion = rot("Shoulder." + side, Y, 0.2 * a0 * s)
        pb["Wing1." + side].rotation_quaternion = rot("Wing1." + side, Y, 0.8 * a0 * s) @ rot("Wing1." + side, Z, (-sweep + 8 * fold) * -b)
        pb["Wing2." + side].rotation_quaternion = rot("Wing2." + side, Y, 0.7 * (a1 - a0) * s) @ rot("Wing2." + side, Z, 34 * fold * b)
        for i in range(4):
            f = "Finger%d" % (i + 1)
            close = fold * (10 + 7 * i)                         # fingers close like a fan on the way up
            bend = 0.6 * (a2 - a1) + 7 * load                   # tips trail and flex up under load
            pb[f + "A." + side].rotation_quaternion = rot(f + "A." + side, Z, close * b) @ rot(f + "A." + side, Y, bend * s * 0.6)
            pb[f + "B." + side].rotation_quaternion = rot(f + "B." + side, Y, bend * s * 0.5)
        pb["Thumb." + side].rotation_quaternion = rot("Thumb." + side, Z, 18 * fold * b)

def apply_wings_hold(dihedral, flex, sweep):
    for side, s in (("L", -1), ("R", 1)):
        b = -s
        pb["Shoulder." + side].rotation_quaternion = rot("Shoulder." + side, Y, 0.2 * dihedral * s)
        pb["Wing1." + side].rotation_quaternion = rot("Wing1." + side, Y, 0.8 * dihedral * s) @ rot("Wing1." + side, Z, -sweep * -b)
        pb["Wing2." + side].rotation_quaternion = rot("Wing2." + side, Y, -0.3 * dihedral * s) @ rot("Wing2." + side, Z, 6 * b)
        for i in range(4):
            f = "Finger%d" % (i + 1)
            pb[f + "A." + side].rotation_quaternion = rot(f + "A." + side, Y, flex * s * 0.6)
            pb[f + "B." + side].rotation_quaternion = rot(f + "B." + side, Y, flex * s * 0.6)
        pb["Thumb." + side].rotation_quaternion = rot("Thumb." + side, Z, 4 * b)

def apply_body(heave, pitch, ph, tail_amp, tail_lag=0.6, look=0.0, jaw=3.0):
    pb["Root"].location = (0, heave, 0)                  # Root points up: its local Y is world up
    pb["Spine"].rotation_quaternion = rot("Spine", X, -0.4 * pitch)
    pb["Chest"].rotation_quaternion = rot("Chest", X, -0.6 * pitch)
    # the neck takes out the heave and pitch so the head glides along level, like a hawk's
    for i, n in enumerate(("Neck1", "Neck2", "Neck3")):
        pb[n].rotation_quaternion = rot(n, X, (pitch + 4.0 * heave) * (0.45 - 0.1 * i)) @ rot(n, Z, look * 0.3)
    pb["Head"].rotation_quaternion = rot("Head", X, -2 + 0.25 * pitch) @ rot("Head", Z, look * 0.35)
    pb["Jaw"].rotation_quaternion = rot("Jaw", X, jaw)
    for i in range(1, 9):   # a slow wave runs down the tail, bigger towards the tip; it steadies the body
        p = ph - tail_lag * i
        pb["Tail%d" % i].rotation_quaternion = rot("Tail%d" % i, X, tail_amp * math.sin(p) * (0.3 + 0.1 * i)) @ \
                                               rot("Tail%d" % i, Z, tail_amp * 0.35 * math.sin(0.5 * p + 0.4 * i))
    for side in ("L", "R"):   # hind legs tucked back under the belly, swinging only a little
        pb["Thigh." + side].rotation_quaternion = rot("Thigh." + side, X, 30 + 2 * math.sin(ph - 1.2))
        pb["Shin." + side].rotation_quaternion = rot("Shin." + side, X, -14 + 2 * math.sin(ph - 1.8))
        pb["Foot." + side].rotation_quaternion = rot("Foot." + side, X, 38 + 3 * math.sin(ph - 2.4))
        pb["Toes." + side].rotation_quaternion = rot("Toes." + side, X, 28)

arm.animation_data_create(); ad = arm.animation_data
for n in ("Fly", "Glide"):
    a = bpy.data.actions.get(n)
    if a: bpy.data.actions.remove(a)
for tr in list(ad.nla_tracks): ad.nla_tracks.remove(tr)
act = bpy.data.actions.new("Fly"); act.use_fake_user = True; ad.action = act
N = 66   # 2.2 s: a 26 m animal beats its wings slowly
for f in range(0, N + 1, 2):
    u = f / N
    ident(); apply_wings_beat(u)
    # the body is pushed up by the power stroke and sinks during the recovery, a little behind the wings
    w = 2 * math.pi * (u - 0.3)
    apply_body(0.32 * math.sin(w), 1.8 * math.sin(w - 0.6), 2 * math.pi * u, 2.6)
    key(f)
act = bpy.data.actions.new("Glide"); act.use_fake_user = True; ad.action = act
N = 180  # 6 s of soaring: small corrections only
for f in range(0, N + 1, 6):
    u = f / N; w = 2 * math.pi * u
    ident()
    apply_wings_hold(8 + 2 * math.sin(w), 4 + 2 * math.sin(2 * w + 0.5), 2 + 2 * math.sin(w + 1.0))
    apply_body(0.12 * math.sin(w), 0.8 * math.sin(w + 0.4), w, 1.8, tail_lag=0.45, look=8 * math.sin(w), jaw=3 + 2 * math.sin(2 * w))
    key(f)
for n in ("Fly", "Glide"):
    tr = ad.nla_tracks.new(); tr.name = n; tr.strips.new(n, 0, bpy.data.actions[n]); tr.mute = True
ad.action = bpy.data.actions["Fly"]
sc.frame_start, sc.frame_end = 0, 65
print("animated:", [a.name for a in bpy.data.actions])
