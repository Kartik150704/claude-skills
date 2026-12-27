#!/usr/bin/env python3
"""Render text cards and caption overlays as PNGs (Pillow).

Why Pillow: many ffmpeg builds (including Homebrew's) ship without drawtext/libass,
so all text is rasterised here and composited by ffmpeg as an image overlay.

CLI:
  make_card.py card    --text "STOP SCROLLING" --out card.png [--bg "#111111" | --bg "#ff0080,#7928ca"] [--fg "#ffffff"]
  make_card.py caption --text "she never came back" --out cap.png [--style outline|box] [--position bottom|center|top]
"""
import argparse
import os
import sys

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # pragma: no cover
    sys.exit("Pillow is required:  pip3 install --user pillow")

FONT_CANDIDATES = [
    "/System/Library/Fonts/Supplemental/Arial Black.ttf",
    "/System/Library/Fonts/Supplemental/Impact.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]

# Bold, high-contrast pairs that read instantly at 0.3 s on a phone.
PALETTE = [
    ("#0E0E0E", "#FFFFFF"),
    ("#FFD400", "#0E0E0E"),
    ("#FF2E63", "#FFFFFF"),
    ("#FFFFFF", "#0E0E0E"),
    ("#2D46FF", "#FFFFFF"),
    ("#00D18F", "#0E0E0E"),
]


def default_font():
    for p in FONT_CANDIDATES:
        if os.path.exists(p):
            return p
    return None


def load_font(path, size):
    path = path or default_font()
    if path:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def hex_rgb(h):
    h = h.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _wrap(draw, text, font, max_w):
    """Greedy word wrap; respects explicit newlines."""
    lines = []
    for para in text.split("\n"):
        words = para.split()
        if not words:
            lines.append("")
            continue
        cur = words[0]
        for w in words[1:]:
            trial = cur + " " + w
            if draw.textlength(trial, font=font) <= max_w:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
    return lines


def _fit(draw, text, font_path, max_w, max_h, start, minimum=28, spacing=1.15):
    size = start
    while size >= minimum:
        font = load_font(font_path, size)
        lines = _wrap(draw, text, font, max_w)
        line_h = int(size * spacing)
        widest = max((draw.textlength(l, font=font) for l in lines), default=0)
        if widest <= max_w and line_h * len(lines) <= max_h:
            return font, lines, line_h
        size -= 4
    font = load_font(font_path, minimum)
    return font, _wrap(draw, text, font, max_w), int(minimum * spacing)


def _background(size, bg):
    w, h = size
    if "," in bg:  # vertical gradient "top,bottom"
        a, b = (hex_rgb(c) for c in bg.split(",")[:2])
        img = Image.new("RGB", size)
        px = ImageDraw.Draw(img)
        for y in range(h):
            t = y / max(1, h - 1)
            px.line([(0, y), (w, y)], fill=tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)))
        return img
    return Image.new("RGB", size, hex_rgb(bg))


def make_text_card(text, out, size=(1080, 1920), bg="#0E0E0E", fg="#FFFFFF",
                   font=None, uppercase=True, subtext=None):
    """Full-frame card: big centred text. Used for text hook flashes and title cards."""
    w, h = size
    img = _background(size, bg)
    draw = ImageDraw.Draw(img)
    body = text.upper() if uppercase else text
    f, lines, lh = _fit(draw, body, font, int(w * 0.84), int(h * 0.5), start=int(w * 0.16))
    total = lh * len(lines)
    y = (h - total) // 2
    if subtext:
        y -= int(h * 0.03)
    for line in lines:
        lw = draw.textlength(line, font=f)
        draw.text(((w - lw) / 2, y), line, font=f, fill=hex_rgb(fg))
        y += lh
    if subtext:
        sf = load_font(font, int(w * 0.045))
        sw = draw.textlength(subtext, font=sf)
        draw.text(((w - sw) / 2, y + int(h * 0.02)), subtext, font=sf, fill=hex_rgb(fg))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    img.save(out)
    return out


def make_caption(text, out, size=(1080, 1920), style="outline", position="bottom",
                 font=None, fg="#FFFFFF", box="#FFFFFF", box_fg="#0E0E0E"):
    """Transparent full-frame PNG with a caption, Instagram-story style.

    style=outline : white text, thick black stroke (reads on any footage)
    style=box     : dark text on rounded white boxes per line (IG 'classic' sticker look)
    """
    w, h = size
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    f, lines, lh = _fit(draw, text, font, int(w * 0.82), int(h * 0.28), start=int(w * 0.085), minimum=36)
    total = lh * len(lines)
    anchor_y = {"top": 0.16, "center": 0.5, "bottom": 0.74}.get(position, 0.74)
    y = int(h * anchor_y - total / 2)
    stroke = max(4, f.size // 9)
    for line in lines:
        lw = draw.textlength(line, font=f)
        x = (w - lw) / 2
        if style == "box":
            pad_x, pad_y = int(f.size * 0.35), int(f.size * 0.12)
            draw.rounded_rectangle([x - pad_x, y - pad_y, x + lw + pad_x, y + lh - pad_y // 2],
                                   radius=int(f.size * 0.3), fill=hex_rgb(box) + (255,))
            draw.text((x, y), line, font=f, fill=hex_rgb(box_fg))
        else:
            draw.text((x, y), line, font=f, fill=hex_rgb(fg),
                      stroke_width=stroke, stroke_fill=(0, 0, 0))
        y += lh
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    img.save(out)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["card", "caption"])
    ap.add_argument("--text", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--size", default="1080x1920")
    ap.add_argument("--bg", default="#0E0E0E")
    ap.add_argument("--fg", default="#FFFFFF")
    ap.add_argument("--font")
    ap.add_argument("--style", default="outline", choices=["outline", "box"])
    ap.add_argument("--position", default="bottom", choices=["top", "center", "bottom"])
    a = ap.parse_args()
    size = tuple(int(v) for v in a.size.lower().split("x"))
    if a.kind == "card":
        make_text_card(a.text, a.out, size, a.bg, a.fg, a.font)
    else:
        make_caption(a.text, a.out, size, a.style, a.position, a.font)
    print(a.out)


if __name__ == "__main__":
    main()
