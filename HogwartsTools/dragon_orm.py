"""Splits the Fire Dragon's glTF ORM maps (R occlusion, G roughness, B metal) into what URP Lit reads:
   *_ms.png  (R metal, A smoothness) and *_occ.png (occlusion in every channel).
Usage: python dragon_orm.py Assets/Hogwarts/Models/Creatures/Textures   (needs numpy and Pillow)"""
import sys, glob, os, numpy as np
from PIL import Image
for p in glob.glob(os.path.join(sys.argv[1], "*_orm.png")):
    a = np.asarray(Image.open(p).convert("RGB")).astype(np.uint8)
    ms = np.zeros(a.shape[:2] + (4,), np.uint8); ms[..., 0] = a[..., 2]; ms[..., 3] = 255 - a[..., 1]
    Image.fromarray(ms, "RGBA").save(p.replace("_orm.png", "_ms.png"))
    Image.fromarray(np.repeat(a[..., :1], 3, 2), "RGB").save(p.replace("_orm.png", "_occ.png"))
    print(os.path.basename(p), "rough mean %.2f metal mean %.2f" % (a[..., 1].mean() / 255, a[..., 2].mean() / 255))
