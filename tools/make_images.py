#!/usr/bin/env python3
"""Make the images in docs/images/ from the finished projects (read-only): every render of every landmark,
the collage at the top of the README, the "from data to bricks" strip, a page of a building guide, and the
CAD build station. Needs Pillow and pdftoppm."""
import json
import os
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "images")
HOME = os.path.expanduser("~")
SRC = {
    "Burg_Altena": "Documents/Me/Burg_Altena",
    "Wiesenkirche_Soest": "Documents/Me/Wiesenkirche_Soest",
    "Burg_Schnellenberg_Attendorn": "Documents/Ing.B.NjH/Projekte/Acquise/Burg_Schnellenberg_Attendorn",
    "Sparrenburg_Bielefeld": "Documents/Ing.B.NjH/Projekte/Acquise/Sparrenburg_Bielefeld",
    "Schloss_Burg_Solingen": "Documents/Ing.B.NjH/Projekte/Acquise/Schloss_Burg_Solingen",
    "ENC_Uni_Siegen": "Documents/Me/Uni_Siegen/ENC_Uni_Siegen",
    "Unteres_Schloss_Siegen": "Documents/Me/Uni_Siegen/Unteres_Schloss_Siegen",
}
STATION = os.path.join(HOME, "Documents/Ing.B.NjH/Projekte/Acquise/Baustation")
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
BG = (246, 245, 242)
INK = (34, 34, 34)
INK2 = (110, 110, 110)


def save(im, path, w=None, q=84):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im = im.convert("RGB")
    if w and im.width > w:
        im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    im.save(path, quality=q, optimize=True, progressive=True)


def cover(im, w, h):
    """Scale and centre-crop to exactly w x h."""
    s = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def renders():
    for slug, rel in SRC.items():
        d = os.path.join(HOME, rel, "output", "renders")
        for f in sorted(os.listdir(d)):
            if f.startswith("render_") and f.endswith(".png"):
                save(Image.open(os.path.join(d, f)), os.path.join(OUT, slug, f[7:-4] + ".jpg"), w=1600)


def collage():
    """Seven hero renders: one wide on top, then two rows of three."""
    order = ["Unteres_Schloss_Siegen", "Sparrenburg_Bielefeld", "Schloss_Burg_Solingen", "Wiesenkirche_Soest",
             "Burg_Altena", "Burg_Schnellenberg_Attendorn", "ENC_Uni_Siegen"]
    W, gap = 1800, 8
    top_h = 760
    cw = (W - 2 * gap) // 3
    ch = round(cw * 9 / 16)
    H = top_h + 2 * (ch + gap)
    c = Image.new("RGB", (W, H), (255, 255, 255))
    hero = lambda s: Image.open(os.path.join(HOME, SRC[s], "output", "renders", "render_hero.png"))
    c.paste(cover(hero(order[0]), W, top_h), (0, 0))
    for i, s in enumerate(order[1:]):
        r, k = divmod(i, 3)
        c.paste(cover(hero(s), cw, ch), (k * (cw + gap), top_h + gap + r * (ch + gap)))
    save(c, os.path.join(OUT, "collage.jpg"), q=82)


def labelled_strip(panels, path, w=360, h=270, title_size=19, cap_size=14):
    """Panels side by side with a number, a title and a caption under each."""
    gap, pad = 14, 18
    W = len(panels) * w + (len(panels) - 1) * gap + 2 * pad
    H = h + 96 + 2 * pad
    c = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(c)
    ft, fc = ImageFont.truetype(FONT_B, title_size), ImageFont.truetype(FONT, cap_size)
    for i, (img, title, cap) in enumerate(panels):
        x = pad + i * (w + gap)
        im = Image.open(img).convert("RGB")
        c.paste(cover(im, w, h), (x, pad))
        d.text((x, pad + h + 12), f"{i + 1}  {title}", font=ft, fill=INK)
        y = pad + h + 40
        for line in cap.split("\n"):
            d.text((x, y), line, font=fc, fill=INK2)
            y += cap_size + 5
    save(c, path, q=86)


def pipeline_strip():
    u = os.path.join(HOME, SRC["Unteres_Schloss_Siegen"])
    labelled_strip([
        (os.path.join(u, "work/osm_overview.png"), "Outline", "OpenStreetMap: the palace,\nthe square, the streets"),
        (os.path.join(u, "work/dsm_rot.png"), "Laser heights", "3D-Messdaten LiDAR on the\nrotated stud grid"),
        (os.path.join(u, "work/top_color.png"), "Colours", "3D-Mesh NRW photo texture\nseen from above"),
        (os.path.join(u, "work/prev/p2_ne.png"), "Bricks", "the stylised voxel model,\nquick preview"),
        (os.path.join(u, "output/renders/render_hero.png"), "Render", "104,493 parts in Blender,\nCycles path tracing"),
    ], os.path.join(OUT, "pipeline_strip.jpg"))


def guide_page():
    u = os.path.join(HOME, SRC["Unteres_Schloss_Siegen"], "output", "layer_guide.pdf")
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(["pdftoppm", "-f", "62", "-l", "62", "-r", "110", "-png", u, os.path.join(t, "p")], check=True)
        f = [x for x in os.listdir(t) if x.endswith(".png")][0]
        save(Image.open(os.path.join(t, f)), os.path.join(OUT, "guide_page.jpg"), w=1400, q=88)


def station():
    r = os.path.join(STATION, "render")
    for f in ("station_gesamt", "sektion_explosion", "beamer_kegel", "transportkiste", "druckteile",
              "station_draufsicht"):
        p = os.path.join(r, f + ".png")
        if os.path.exists(p):
            save(Image.open(p), os.path.join(OUT, "station", f + ".jpg"), w=1400)
    p = os.path.join(STATION, "Wiesenkirche_Soest", "projektion", "slices_1920x1200", "P_151.png")
    if os.path.exists(p):
        save(Image.open(p), os.path.join(OUT, "station", "projector_layer_151.jpg"), w=1400, q=88)


if __name__ == "__main__":
    renders()
    collage()
    pipeline_strip()
    guide_page()
    station()
    total = sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(OUT) for f in fs)
    print(f"docs/images: {sum(len(fs) for _, _, fs in os.walk(OUT))} files, {total / 1e6:.1f} MB")
