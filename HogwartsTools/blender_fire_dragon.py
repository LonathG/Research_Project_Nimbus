# Turns the "Fire Dragon" glTF into the FBX the Hogwarts dragon flyover uses.
# Model: "Fire Dragon" by vinish.dev (https://vinish.dev/free-3d-models/), CC BY 4.0. Changed: converted to FBX and
# trimmed to its flying clips. The credit must appear in the exhibit's credits.
# Download: https://vinish-characters.pages.dev/premium-dragons/fire-dragon.glb
# Run: blender -b --factory-startup -P HogwartsTools/blender_fire_dragon.py -- <path to fire-dragon.glb>
# Output: Assets/Hogwarts/Models/Creatures/Dragon_Fire.fbx with the clips Fly, Glide, Hover, Fire From the Air.
import bpy, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = sys.argv[sys.argv.index("--") + 1]
OUT = os.path.join(ROOT, "Assets/Hogwarts/Models/Creatures/Dragon_Fire.fbx")
KEEP = ["Fly", "Glide", "Hover", "Fire From the Air"]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
for o in list(bpy.data.objects):                       # a stray sphere that is not part of the dragon
    if o.type == 'MESH' and o.parent is None: bpy.data.objects.remove(o)
for a in list(bpy.data.actions):
    if a.name not in KEEP: bpy.data.actions.remove(a)
arm.name = "Dragon_Rig"

# wingspan and length in the flying pose, to size it in Unity
bpy.context.scene.render.fps = 24
arm.animation_data_create()
arm.animation_data.action = bpy.data.actions["Fly"]
span = 0.0
for f in range(0, 28, 3):
    bpy.context.scene.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    xs = []
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.name.startswith("Wing"):
            e = o.evaluated_get(dg)
            xs += [(o.matrix_world @ v.co).x for v in e.data.vertices]
    span = max(span, max(xs) - min(xs))
print("FLY_WINGSPAN %.2f" % span)

# every kept clip goes in as an NLA strip so the FBX holds one take per clip
for a in bpy.data.actions:
    tr = arm.animation_data.nla_tracks.new(); tr.name = a.name
    tr.strips.new(a.name, 0, a)
arm.animation_data.action = None

os.makedirs(os.path.dirname(OUT), exist_ok=True)
# textures go next to the model as PNG; HogwartsDragon builds URP materials from them (FBX embedding does not survive into Unity)
TEX = os.path.join(os.path.dirname(OUT), "Textures")
os.makedirs(TEX, exist_ok=True)
for img in bpy.data.images:
    if img.size[0] == 0: continue
    img.filepath_raw = os.path.join(TEX, "Dragon_" + img.name + ".png")
    img.file_format = 'PNG'
    img.save()
    print("TEXTURE", img.name, img.size[:])
bpy.ops.object.select_all(action='DESELECT')
for o in bpy.data.objects:
    if o.type in ('ARMATURE', 'MESH'): o.select_set(True)
bpy.ops.export_scene.fbx(filepath=OUT, use_selection=True, object_types={'ARMATURE', 'MESH'},
                         apply_scale_options='FBX_SCALE_UNITS', axis_forward='-Z', axis_up='Y', add_leaf_bones=False,
                         bake_anim=True, bake_anim_use_all_actions=True, bake_anim_use_nla_strips=False,
                         bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.5,
                         mesh_smooth_type='FACE', path_mode='STRIP', embed_textures=False)
print("EXPORTED", OUT)
