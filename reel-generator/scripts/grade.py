#!/usr/bin/env python3
"""Colour grades for photos. "dark" = the moody trend-reel look: low brightness, crushed blacks,
punchier contrast, slightly desaturated, a touch of teal in the shadows / warm in the highlights, vignette.

  grade.py in.jpg out.jpg [--look dark|dark_soft|none] [--strength 1.0]
In code: from grade import apply_grade; im = apply_grade(im, "dark")
"""
import argparse

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

LOOKS = {
    "dark": dict(brightness=0.58, contrast=1.18, saturation=0.78, black=18, vignette=0.55, split=0.06),
    "dark_soft": dict(brightness=0.72, contrast=1.1, saturation=0.85, black=10, vignette=0.4, split=0.04),
    "none": None,
}


def apply_grade(im, look="dark", strength=1.0):
    if isinstance(look, dict):
        p = dict(LOOKS["dark"], **look)
    else:
        p = LOOKS.get(look or "none")
    if not p:
        return im
    s = float(strength)
    im = im.convert("RGB")
    im = ImageEnhance.Contrast(im).enhance(1 + (p["contrast"] - 1) * s)
    im = ImageEnhance.Color(im).enhance(1 + (p["saturation"] - 1) * s)
    im = ImageEnhance.Brightness(im).enhance(1 + (p["brightness"] - 1) * s)
    blk = int(p["black"] * s)        # crush the blacks a little
    if blk:
        im = im.point(lambda v: max(0, int((v - blk) * 255 / (255 - blk))))
    sp = p["split"] * s              # teal shadows / warm highlights
    if sp:
        r, g, b = im.split()
        lum = im.convert("L")
        sh = lum.point(lambda v: int(255 * max(0, 1 - v / 128)))
        hi = lum.point(lambda v: int(255 * max(0, (v - 128) / 127)))
        r = Image.composite(r.point(lambda v: int(v * (1 - sp))), r, Image.eval(sh, lambda v: 255 - v).point(lambda v: 255 - v))
        b = Image.composite(b.point(lambda v: min(255, int(v * (1 + sp)))), b, sh)
        r = Image.composite(r.point(lambda v: min(255, int(v * (1 + sp * 0.7)))), r, hi)
        im = Image.merge("RGB", (r, g, b))
    vg = p["vignette"] * s
    if vg:
        w, h = im.size
        m = Image.new("L", (max(1, w // 8), max(1, h // 8)), 0)
        ImageDraw.Draw(m).ellipse([-m.width * 0.15, -m.height * 0.1, m.width * 1.15, m.height * 1.1], fill=255)
        m = m.filter(ImageFilter.GaussianBlur(max(m.width, m.height) * 0.18)).resize((w, h), Image.BICUBIC)
        m = m.point(lambda v: int(255 - (255 - v) * vg))
        im = Image.composite(im, Image.new("RGB", (w, h), (0, 0, 0)), m)
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--look", default="dark")
    ap.add_argument("--strength", type=float, default=1.0)
    a = ap.parse_args()
    from PIL import ImageOps
    apply_grade(ImageOps.exif_transpose(Image.open(a.src)), a.look, a.strength).save(a.out, quality=92)
    print(a.out)


if __name__ == "__main__":
    main()
