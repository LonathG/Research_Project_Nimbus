"""Bakes hemi-octahedral impostor atlases for the HD trees.
Run: blender -b --factory-startup -P HogwartsTools/blender_impostors.py [-- Tree_Pine ...]

Each tree's LOD0 is rendered (Cycles, orthographic, transparent film) from GRID x GRID directions covering the
upper hemisphere. GRID is odd so the middle frame looks exactly straight down; the atlas border is the horizon.
Every frame has the same centre and scale. Output, in Assets/Hogwarts/HD/Impostors:
  <tree>_Impostor_A.png  albedo (sRGB) + coverage     <tree>_Impostor_N.png  tree-space normal (Unity axes) + depth
  <tree>_Impostor.json   centre / half-size used by the Unity side
Mesh space: Unity (x, y, z) = Blender (x, z, y).
"""
import bpy, sys, os, json, struct, zlib, tempfile
import numpy as np
from mathutils import Vector, Matrix

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace("\\", "/")
OUT = ROOT + "/Assets/Hogwarts/HD/Impostors"
GRID, FRAME, ATLAS = 9, 224, 2048
MARGIN = 1.06
CUTOFF = 0.45
TEX = [ROOT + "/Assets/Hogwarts/HD/Textures/", ROOT + "/Assets/Hogwarts/Textures/"]
# same textures and tints as HogwartsBuilder.MakeModelTreePrefab
FOLIAGE = {"Tree_Pine": ("FoliageCardPine_A", (0.95, 1.0, 0.92)), "Tree_Fir": ("FoliageCardPine_A", (0.72, 0.80, 0.74)),
           "Tree_Oak": ("FoliageCardLeaf_A", (0.74, 0.80, 0.66)), "Tree_Bush": ("FoliageCardLeaf_A", (0.74, 0.80, 0.66))}

def tex(name):
    im = bpy.data.images.load(next(d + name + ".png" for d in TEX if os.path.exists(d + name + ".png")))
    im.alpha_mode = "CHANNEL_PACKED"   # bark keeps smoothness in alpha
    return im

def lin(c): return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def make_material(name, image, tint, cutout, mode):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear(); L = nt.links.new; N = nt.nodes.new
    t = N("ShaderNodeTexImage"); t.image = image
    em = N("ShaderNodeEmission"); out = N("ShaderNodeOutputMaterial")
    if mode == "albedo":
        mul = N("ShaderNodeVectorMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = [lin(c) for c in tint]
        L(t.outputs["Color"], mul.inputs[0]); L(mul.outputs[0], em.inputs["Color"])
    elif mode == "depth":                       # distance in front of the centre along the frame direction, 0..1 over the frame size
        g = N("ShaderNodeNewGeometry")
        sub = N("ShaderNodeVectorMath"); sub.operation = "SUBTRACT"; sub.name = "centre"
        dot = N("ShaderNodeVectorMath"); dot.operation = "DOT_PRODUCT"; dot.name = "dir"
        mad = N("ShaderNodeMath"); mad.operation = "MULTIPLY_ADD"; mad.name = "scale"; mad.inputs[2].default_value = 0.5
        L(g.outputs["Position"], sub.inputs[0]); L(sub.outputs[0], dot.inputs[0]); L(dot.outputs["Value"], mad.inputs[0]); L(mad.outputs[0], em.inputs["Color"])
    else:
        g = N("ShaderNodeNewGeometry")
        # URP Lit does not flip normals on back faces, Blender does: undo it
        s = N("ShaderNodeMath"); s.operation = "MULTIPLY_ADD"; s.inputs[1].default_value = -1.0; s.inputs[2].default_value = 0.5
        L(g.outputs["Backfacing"], s.inputs[0])                        # +0.5 front, -0.5 back
        sc = N("ShaderNodeVectorMath"); sc.operation = "SCALE"
        L(g.outputs["Normal"], sc.inputs[0]); L(s.outputs[0], sc.inputs["Scale"])
        add = N("ShaderNodeVectorMath"); add.operation = "ADD"; add.inputs[1].default_value = (0.5, 0.5, 0.5)
        L(sc.outputs[0], add.inputs[0])
        sep = N("ShaderNodeSeparateXYZ"); com = N("ShaderNodeCombineXYZ")
        L(add.outputs[0], sep.inputs[0]); L(sep.outputs[0], com.inputs[0]); L(sep.outputs[2], com.inputs[1]); L(sep.outputs[1], com.inputs[2])
        L(com.outputs[0], em.inputs["Color"])
    if cutout:
        gt = N("ShaderNodeMath"); gt.operation = "GREATER_THAN"; gt.inputs[1].default_value = CUTOFF
        L(t.outputs["Alpha"], gt.inputs[0])
        tr = N("ShaderNodeBsdfTransparent"); mix = N("ShaderNodeMixShader")
        L(gt.outputs[0], mix.inputs[0]); L(tr.outputs[0], mix.inputs[1]); L(em.outputs[0], mix.inputs[2]); L(mix.outputs[0], out.inputs[0])
    else:
        L(em.outputs[0], out.inputs[0])
    return m

def frame_dir(i, j):
    """Inverse of the shader's hemi-octahedral encode, in Unity axes."""
    ex, ey = 2 * i / (GRID - 1) - 1, 2 * j / (GRID - 1) - 1
    x, z = (ex + ey) / 2, (ex - ey) / 2
    return Vector((x, 1 - abs(x) - abs(z), z)).normalized()

def basis(d):
    r = d.cross(Vector((0, 1, 0)))
    r = r.normalized() if r.length > 1e-4 else Vector((-1, 0, 0))
    return r, r.cross(d)

def fill(rgb, a):
    """Pull-push: spreads covered colours into empty texels so filtering never picks up black."""
    lv = [(rgb * a[..., None], a)]
    while lv[-1][1].shape[0] > 7:
        c, w = lv[-1]; n = w.shape[0] // 2
        lv.append((c.reshape(n, 2, n, 2, 3).mean((1, 3)), w.reshape(n, 2, n, 2).mean((1, 3))))
    c, w = lv[-1]; tot = max(w.sum(), 1e-6)
    cur = np.where(w[..., None] > 1e-4, c / np.maximum(w[..., None], 1e-4), c.sum((0, 1)) / tot)
    for c, w in reversed(lv[:-1]):
        up = cur.repeat(2, 0).repeat(2, 1); k = np.clip(w * 4, 0, 1)[..., None]
        cur = c / np.maximum(w[..., None], 1e-4) * k + up * (1 - k)
    return cur

def write_png(path, img):
    h, w, ch = img.shape
    raw = np.concatenate([np.zeros((h, 1), np.uint8), img.reshape(h, w * ch)], 1).tobytes()
    def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6 if ch == 4 else 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))

def bake(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=f"{ROOT}/Assets/Hogwarts/Models/{name}_HD2.fbx")
    tree = next(o for o in bpy.data.objects if o.name == name + "_LOD0")
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o is not tree: bpy.data.objects.remove(o)
    pts = np.array([tree.matrix_world @ v.co for v in tree.data.vertices])
    centre = (pts.min(0) + pts.max(0)) / 2
    half = float(np.linalg.norm(pts - centre, axis=1).max()) * MARGIN

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.samples = 64; sc.cycles.use_denoising = False; sc.cycles.use_adaptive_sampling = False
    sc.cycles.pixel_filter_type = "BOX"; sc.cycles.transparent_max_bounces = 64; sc.cycles.max_bounces = 0
    sc.render.film_transparent = True; sc.render.use_persistent_data = True
    sc.render.resolution_x = sc.render.resolution_y = FRAME; sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "Raw"
    sc.render.image_settings.file_format = "OPEN_EXR"; sc.render.image_settings.color_mode = "RGBA"; sc.render.image_settings.color_depth = "32"
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.type = "ORTHO"; cam.data.ortho_scale = 2 * half; cam.data.clip_end = 8 * half
    swap = lambda v: Vector((v.x, v.z, v.y))

    ftex, tint = FOLIAGE[name]; fimg, bimg = tex(ftex), tex("Bark_A")
    tmp = os.path.join(tempfile.gettempdir(), "impostor_frame.exr").replace("\\", "/")
    sc.render.filepath = tmp
    albedo = np.zeros((ATLAS, ATLAS, 4), np.float32); normal = np.full((ATLAS, ATLAS, 4), 0.5, np.float32)
    for mode in ("albedo", "normal", "depth"):
        for s in tree.material_slots:
            bark = s.material.name.startswith("Bark") if s.material else False
            s.material = (make_material("Bark_" + mode, bimg, (1, 1, 1), False, mode) if bark
                          else make_material("Foliage_" + mode, fimg, tint, True, mode))
        for j in range(GRID):
            for i in range(GRID):
                d = frame_dir(i, j); r, u = basis(d)
                m = Matrix((swap(r), swap(u), swap(d))).transposed().to_4x4()
                assert m.to_3x3().determinant() > 0.99
                m.translation = Vector(centre) + swap(d) * 3 * half
                cam.matrix_world = m
                if mode == "depth":
                    for s in tree.material_slots:
                        n = s.material.node_tree.nodes
                        n["centre"].inputs[1].default_value = centre; n["dir"].inputs[1].default_value = swap(d); n["scale"].inputs[1].default_value = 0.5 / half
                bpy.ops.render.render(write_still=True)
                im = bpy.data.images.load(tmp, check_existing=False); im.colorspace_settings.name = "Non-Color"
                px = np.empty(FRAME * FRAME * 4, np.float32); im.pixels.foreach_get(px); bpy.data.images.remove(im)
                px = px.reshape(FRAME, FRAME, 4); a = np.clip(px[..., 3], 0, 1)
                rgb = fill(px[..., :3] / np.maximum(a[..., None], 1e-4), a)
                ys, xs = slice(j * FRAME, (j + 1) * FRAME), slice(i * FRAME, (i + 1) * FRAME)
                if mode == "albedo": albedo[ys, xs, :3] = rgb; albedo[ys, xs, 3] = a
                elif mode == "normal": normal[ys, xs, :3] = rgb
                else: normal[ys, xs, 3] = rgb[..., 0]
        print("BAKED", name, mode, flush=True)
    c = np.clip(albedo[..., :3], 0, 1)
    albedo[..., :3] = np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
    to8 = lambda x: (np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8)[::-1]
    write_png(f"{OUT}/{name}_Impostor_A.png", to8(albedo)); write_png(f"{OUT}/{name}_Impostor_N.png", to8(normal))
    json.dump({"centerX": float(centre[0]), "centerY": float(centre[2]), "centerZ": float(centre[1]), "halfSize": half,
               "grid": GRID, "frame": FRAME, "atlas": ATLAS}, open(f"{OUT}/{name}_Impostor.json", "w"), indent=1)
    print("DONE", name, "half", half, flush=True)

os.makedirs(OUT, exist_ok=True)
for n in (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(FOLIAGE)): bake(n)
