"""Before/after contact sheets from HogwartsTools/Screens/before/*.png and HogwartsTools/Screens/*.png.
Writes HogwartsTools/Screens/compare/<name>.jpg (side by side) and compare/_overview.jpg (four key views)."""
import os
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
SCR = os.path.join(HERE, "Screens")
OUT = os.path.join(SCR, "compare")
os.makedirs(OUT, exist_ok=True)


def label(im, text):
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 150, 34], fill=(0, 0, 0))
    d.text((10, 9), text, fill=(255, 255, 255))
    return im


def pair(name, w=960):
    a = Image.open(os.path.join(SCR, "before", name)).convert("RGB")
    b = Image.open(os.path.join(SCR, name)).convert("RGB")
    h = int(a.height * w / a.width)
    a, b = label(a.resize((w, h)), "BEFORE"), label(b.resize((w, h)), "AFTER")
    im = Image.new("RGB", (w * 2 + 8, h), (20, 20, 20))
    im.paste(a, (0, 0))
    im.paste(b, (w + 8, 0))
    return im


names = sorted(f for f in os.listdir(os.path.join(SCR, "before")) if f.endswith(".png") and "Ortho" not in f)
for n in names:
    pair(n).save(os.path.join(OUT, n.replace(".png", ".jpg")), quality=88)
key = ["01_VR_Start_View.png", "02_Castle_Hero.png", "09_Boathouse_Lake.png", "07_Hagrids_Hut_Forest.png"]
rows = [pair(k, 800) for k in key if k in names]
sheet = Image.new("RGB", (rows[0].width, sum(r.height + 8 for r in rows)), (20, 20, 20))
y = 0
for r in rows:
    sheet.paste(r, (0, y))
    y += r.height + 8
sheet.save(os.path.join(OUT, "_overview.jpg"), quality=85)
print("wrote", len(names), "pairs + overview to", OUT)
