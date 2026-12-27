# Keys the Fly and Glide clips of the Hogwarts dragon (Dragon_Rig). Run inside Blender with the dragon file open.

import bpy, math
from mathutils import Vector, Quaternion
sc = bpy.context.scene; sc.render.fps = 30
arm = bpy.data.objects["Dragon_Rig"]; pb = arm.pose.bones
X, Y, Z = (1,0,0), (0,1,0), (0,0,1)
def rot(name, axis, deg):
    m = arm.data.bones[name].matrix_local.to_3x3().inverted()
    return Quaternion((m @ Vector(axis)).normalized(), math.radians(deg))
def ident():
    for p in pb: p.rotation_mode = 'QUATERNION'; p.rotation_quaternion = (1,0,0,0); p.location = (0,0,0)
def key(f):
    for p in pb:
        p.keyframe_insert("rotation_quaternion", frame=f); p.keyframe_insert("location", frame=f)
def ease(x): return 0.5 - 0.5 * math.cos(math.pi * x)
def fly_pose(u):
    D = 0.45
    if u < D:
        k = u / D; A = 8 + 42 * math.cos(math.pi * k); fold = 0.0
        outer = -14 * math.sin(math.pi * k); spread = 1.0; sweep = 10 * (1 - 2 * k)
    else:
        k = (u - D) / (1 - D); A = 8 - 42 * math.cos(math.pi * k); fold = math.sin(math.pi * k)
        outer = 18 * math.sin(math.pi * k); spread = 1 - 0.6 * math.sin(math.pi * k); sweep = -10 + 20 * ease(k)
    lift = math.sin(2 * math.pi * (u - 0.12))
    return A, fold, outer, spread, sweep, lift
def apply_wings(A, fold, outer, spread, sweep, finger_curl=0.0):
    for side, s in (("L", -1), ("R", 1)):
        b = -s   # +1 on the left: a positive angle about world Z sweeps the left wing back
        pb["Wing1."+side].rotation_quaternion = rot("Wing1."+side, Y, A * s) @ rot("Wing1."+side, Z, -sweep * b)
        pb["Wing2."+side].rotation_quaternion = rot("Wing2."+side, Z, 38 * fold * b) @ rot("Wing2."+side, Y, -outer * s * 0.6)
        for i, f in enumerate(("Finger1","Finger2","Finger3","Finger4")):
            back = (1 - spread) * (12 + 8 * i)
            pb[f+"A."+side].rotation_quaternion = rot(f+"A."+side, Z, back * b) @ rot(f+"A."+side, Y, -outer * s * 0.5)
            pb[f+"B."+side].rotation_quaternion = rot(f+"B."+side, Y, (-outer * 0.5 + finger_curl) * s)
        pb["Thumb."+side].rotation_quaternion = rot("Thumb."+side, Z, 20 * fold * b)
def apply_body(lift, pitch, t_phase, tail_amp, look=0.0, bob=0.45):
    pb["Root"].location = (0, bob * lift, 0)
    pb["Chest"].rotation_quaternion = rot("Chest", X, -pitch)
    for i, n in enumerate(("Neck1","Neck2","Neck3","Neck4")):
        pb[n].rotation_quaternion = rot(n, X, (pitch * 0.5 + 3.0 * lift * bob / 0.45) * (0.6 - 0.1 * i)) @ rot(n, Z, look * 0.25)
    pb["Head"].rotation_quaternion = rot("Head", X, -2) @ rot("Head", Z, look * 0.3)
    for i in range(1, 8):
        ph = t_phase - 0.55 * i
        pb["Tail%d" % i].rotation_quaternion = rot("Tail%d" % i, X, tail_amp * math.sin(ph) * (0.5 + 0.12 * i)) @ rot("Tail%d" % i, Z, tail_amp * 0.4 * math.sin(ph * 0.5 + i))
    for side in ("L", "R"):
        pb["Thigh."+side].rotation_quaternion = rot("Thigh."+side, X, 4 * math.sin(t_phase - 1.0))
        pb["Shin."+side].rotation_quaternion = rot("Shin."+side, X, 3 * math.sin(t_phase - 1.6))
        pb["Arm."+side].rotation_quaternion = rot("Arm."+side, X, 3 * math.sin(t_phase - 0.8))
for n in ("Fly", "Glide"):
    a = bpy.data.actions.get(n)
    if a: bpy.data.actions.remove(a)
act = bpy.data.actions.new("Fly"); act.use_fake_user = True; arm.animation_data.action = act
N = 48
for f in range(0, N + 1, 2):
    u = (f % N) / N
    ident(); A, fold, outer, spread, sweep, lift = fly_pose(u)
    apply_wings(A, fold, outer, spread, sweep)
    apply_body(lift, 3 * math.sin(2 * math.pi * (u - 0.05)), 2 * math.pi * u, 4.0)
    key(f)
act = bpy.data.actions.new("Glide"); act.use_fake_user = True; arm.animation_data.action = act
N = 120
for f in range(0, N + 1, 4):
    u = (f % N) / N; w = 2 * math.pi * u
    ident()
    apply_wings(-8 + 1.5 * math.sin(2 * w), 0.08, -4 - 2 * math.sin(2 * w + 0.6), 1.0, 2.0)
    apply_body(0.25 * math.sin(w), 1.0 * math.sin(w), w, 2.5, look=6 * math.sin(w), bob=0.4)
    key(f)
arm.animation_data.action = bpy.data.actions["Fly"]
