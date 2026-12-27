#!/usr/bin/env python3
"""Sentence-level kinetic typography for reels.

A whole sentence is "written" on screen word by word (or letter by letter) with a style:

  quick_words  MAIN 1: fast word-by-word writing over a photo (pair with the scene "mask" so the photo
               dims + blurs behind the text)
  image_text   MAIN 2: big letters cut out of the photo (the photo shows through the words), optional
               zoom-through "reveal" into the full photo

  build        words write in one by one and the line re-centres smoothly as it grows
  punch        one word (or a chunk of words) at a time, huge, each replacing the last
  captions     3-word pages with a highlight box sliding to the active word (Submagic / Hormozi look)
  stack        each word (short words merged) on its own line, sized to the same width; the camera
               pulls back as the stack grows
  camera_type  typed letter by letter at a big size while the camera follows the cursor, then
               pulls back to reveal the full sentence
  cinematic    letters resolve out of a blur with wide tracking that tightens (trailer title look)
  assemble     letters fly in from random places, spinning, and lock into the sentence

Markup inside `text`
  *word* or *several words*   emphasis: accent colour (+ emph_style: color | box | underline, emph_font)
  **word**                    big emphasis (x emph_big, default 1.5) + camera kick on arrival
  ~word~                      gets struck through after it appears (pair it with the replacement word)
  /                           line break (as its own token)
  |                           page break for punch / captions

Usage inside a reel scene:
  "texts": [{"sentence": "build", "text": "I was *this close* to ~quitting~ **winning**",
             "word_in": "rise", "on_beats": true, "sfx": {"file": "audio/tick.mp3", "on": "words"}}]

Preview:
  kinetic.py preview --style build --text "I was *this close* to quitting" --out /tmp/k.mp4 [--sfx tick.mp3]
"""
import argparse
import functools
import json
import math
import os
import random
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
if __name__ == "__main__":  # so ad_fx's `import kinetic` registers into this module
    sys.modules.setdefault("kinetic", sys.modules[__name__])
from PIL import Image, ImageChops, ImageDraw, ImageFilter  # noqa: E402

import make_card  # noqa: E402

FONTS = {
    "impact": "/System/Library/Fonts/Supplemental/Impact.ttf",
    "black": "/System/Library/Fonts/Supplemental/Arial Black.ttf",
    "bold": "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "rounded": "/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf",
    "condensed": "/System/Library/Fonts/Supplemental/Arial Narrow Bold.ttf",
    "typewriter": "/System/Library/Fonts/Supplemental/Courier New Bold.ttf",
    "american_typewriter": "/System/Library/Fonts/Supplemental/AmericanTypewriter.ttc",
    "serif": "/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
    "serif_italic": "/System/Library/Fonts/Supplemental/Georgia Bold Italic.ttf",
    "italic": "/System/Library/Fonts/Supplemental/Georgia Italic.ttf",
    "didot": "/System/Library/Fonts/Supplemental/Didot.ttc",
    "futura": "/System/Library/Fonts/Supplemental/Futura.ttc",
    "times_italic": "/System/Library/Fonts/Supplemental/Times New Roman Bold Italic.ttf",
    "hand": "/System/Library/Fonts/Supplemental/Bradley Hand Bold.ttf",
    "marker": "/System/Library/Fonts/Supplemental/Chalkduster.ttf",
    "mono": "/System/Library/Fonts/Menlo.ttc",
    "helvetica": "/System/Library/Fonts/HelveticaNeue.ttc",
    "sf": "/System/Library/Fonts/SFNS.ttf",
    "sf_semibold": "/System/Library/Fonts/SFNS.ttf#Semibold",
    "sf_bold": "/System/Library/Fonts/SFNS.ttf#Bold",
    "din": "/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf",
}
DEFAULT_FONT = FONTS["black"]
PUNCT_PAUSE = ".,!?;:…—"


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def lerp(a, b, t):
    return a + (b - a) * t


def e_out(t):
    return 1 - (1 - t) ** 3


def e_in(t):
    return t ** 3


def e_inout(t):
    return t * t * (3 - 2 * t)


def e_back(t, s=1.8):
    t -= 1
    return 1 + (s + 1) * t ** 3 + s * t ** 2


def e_bounce(t):
    n, d = 7.5625, 2.75
    if t < 1 / d:
        return n * t * t
    if t < 2 / d:
        t -= 1.5 / d
        return n * t * t + 0.75
    if t < 2.5 / d:
        t -= 2.25 / d
        return n * t * t + 0.9375
    t -= 2.625 / d
    return n * t * t + 0.984375


def rgb(c):
    return tuple(c[:3]) if isinstance(c, (tuple, list)) else make_card.hex_rgb(c)


@functools.lru_cache(maxsize=512)
def font_at(path, size):
    """Load a font; "path#Variation" selects a variable-font instance, e.g. SFNS.ttf#Semibold."""
    if path and "#" in str(path):
        p, var = str(path).split("#", 1)
        f = make_card.load_font(p, max(6, int(size)))
        try:
            names = f.get_variation_names()
            want = var.encode() if names and isinstance(names[0], bytes) else var
            f.set_variation_by_name(want)
        except Exception:
            pass
        return f
    return make_card.load_font(path, max(6, int(size)))


def resolve_font(f):
    if not f:
        return DEFAULT_FONT
    return FONTS.get(str(f).lower(), f)


@functools.lru_cache(maxsize=1024)
def _cap_h(path, size):
    f = font_at(path, size)
    b = f.getbbox("H", anchor="ls")
    return -b[1]


# ------------------------------------------------------------------ tokens
class Word:
    def __init__(self, text, idx):
        self.text, self.i = text, idx
        self.emph = 0
        self.strike = False
        self.nl = False      # line break before this word
        self.page = False    # page break before this word
        self.font = DEFAULT_FONT
        self.size = 100.0
        self.color = (255, 255, 255)

    def adv(self, size=None):
        return font_at(self.font, size or self.size).getlength(self.text)

    def metrics(self, size=None):
        return font_at(self.font, size or self.size).getmetrics()


def parse(text):
    words, emph, strike, nl, page = [], 0, False, False, False
    for raw in text.replace("\n", " / ").split():
        if raw == "/":
            nl = True
            continue
        if raw == "|":
            page = True
            continue
        tok = raw
        start_e = 2 if tok.startswith("**") else 1 if tok.startswith("*") else 0
        if start_e:
            emph = start_e
            tok = tok[start_e:]
        if tok.startswith("~"):
            strike = True
            tok = tok[1:]
        end_e = 0
        m = re.search(r"(\*{1,2})([^\w]*)$", tok)
        if m and emph:
            end_e = 1
            tok = tok[:m.start()] + m.group(2)
        end_s = False
        m = re.search(r"~([^\w]*)$", tok)
        if m and strike:
            end_s = True
            tok = tok[:m.start()] + m.group(1)
        if not tok:
            continue
        w = Word(tok, len(words))
        w.emph, w.strike, w.nl, w.page = emph, strike, nl, page
        nl = page = False
        words.append(w)
        if end_e:
            emph = 0
        if end_s:
            strike = False
    return words


# ------------------------------------------------------------------ element
class KEl:
    """A kinetic sentence. Same interface as text_fx.El for the renderer: render(t), sfx_events()."""

    def __init__(self, spec, W, H, fps, scene_dur, beats=(), period=None, font=None, idx=0):
        self.spec, self.W, self.H, self.fps = spec, W, H, fps
        self.start = float(spec.get("start", 0))
        self.end = float(spec.get("end", scene_dur))
        self.dur = max(0.1, self.end - self.start)
        self.seed = int(spec.get("seed", 77 + idx * 31))
        self.beats = [b - self.start for b in beats if b >= self.start - 1e-3]
        self.period = period
        style = spec.get("sentence") or spec.get("effect") or "build"
        if style not in STYLES:
            raise ValueError(f"unknown sentence style / effect '{style}'. Options: {', '.join(sorted(STYLES))}")
        self.words = parse(str(spec.get("text", "")))
        if not self.words:
            if getattr(STYLES[style], "allow_empty", False):
                self.words = [Word("·", 0)]
            else:
                raise ValueError("sentence text is empty")
        self.color = rgb(spec.get("color", "#FFFFFF"))
        self.accent = rgb(spec.get("accent", "#FFD400"))
        self.S = STYLES[style](self)
        self.style_t = spec.get("style", self.S.default_style)
        self.stroke_color = rgb(spec.get("stroke_color", "#000000"))
        base_font = resolve_font(spec.get("font") or self.S.default_font or font)
        emph_font = resolve_font(spec.get("emph_font")) if spec.get("emph_font") else base_font
        self.emph_style = spec.get("emph_style", "color")
        if spec.get("uppercase", self.S.default_upper):
            for w in self.words:
                w.text = w.text.upper()
        size = float(spec.get("size", self.S.default_size))
        for w in self.words:
            w.font = emph_font if w.emph else base_font
            w.size = size * (float(spec.get("emph_big", 1.5)) if w.emph == 2 else
                             float(spec.get("emph_scale", 1.0)) if w.emph else 1.0)
            w.color = self.accent if (w.emph and self.emph_style in ("color", "underline")) else self.color
        self.size = size
        self.max_w = W * float(spec.get("max_width", 0.84))
        cy = spec.get("position", self.S.default_position)
        self.cy = H * (cy if isinstance(cy, (int, float)) else
                       {"top": 0.22, "upper": 0.36, "center": 0.5, "lower": 0.66, "bottom": 0.76}.get(cy, 0.5))
        self.push = float(spec.get("push", self.S.default_push))
        self.out = spec.get("out", self.S.default_out)
        self.out_dur = 0.0 if self.out in (None, "none") else float(spec.get("out_dur", 0.45))
        self.out_start = self.dur - self.out_dur
        self.S.setup()
        self.S.fit_time()
        self.tiles = {}
        self.fill = None
        fimg = spec.get("fill_image") or (spec.get("_scene_image") if self.S.fills_image else None)
        if fimg:
            self._init_fill(fimg)

    def opt(self, k, d=None):
        return self.spec.get(k, d)

    # ---------------- timing helpers
    def unit_times(self, units, char_level=False):
        """Reveal time of each unit (word / line / char). Honors word_times, on_beats, wps / cps + pauses."""
        n = len(units)
        lead = float(self.opt("lead", 0.0))
        if self.opt("word_times") and not char_level:
            wt = [float(x) for x in self.opt("word_times")]
            return [wt[k] if k < len(wt) else wt[-1] + (k - len(wt) + 1) * 0.3 for k in range(n)]
        if self.opt("on_beats") and self.beats and not char_level:
            bpu = float(self.opt("beats_per_word", 1))
            per = self.period or 0.5
            first = next((b for b in self.beats if b >= lead - 1e-3), self.beats[0])
            return [first + k * bpu * per for k in range(n)]
        out, t = [], lead
        if char_level:
            gap = 1.0 / float(self.opt("cps", 15))
        else:
            gap = 1.0 / float(self.opt("wps", self.S.default_wps))
        pause = float(self.opt("pause", 0.22))
        for u in units:
            out.append(t)
            txt = u if isinstance(u, str) else u.text
            t += gap
            if txt and txt[-1] in PUNCT_PAUSE:
                t += pause if not char_level else pause * 0.8
            if char_level and txt == " ":
                t += gap * 0.3
        return out

    # ---------------- layout
    def layout(self, words, max_w=None, cy=None, scale=1.0):
        """Wrap + centre words. Returns {word.i: (x, y_top, size)} plus block bbox."""
        max_w = max_w or self.max_w
        cy = self.cy if cy is None else cy
        lines, cur, cur_w = [], [], 0.0
        for w in words:
            s = w.size * scale
            ww = w.adv(s)
            sp = font_at(w.font, s).getlength(" ") * float(self.opt("word_gap", getattr(self.S, "default_gap", 1.0)))
            if cur and (w.nl or cur_w + sp + ww > max_w):
                lines.append((cur, cur_w))
                cur, cur_w = [], 0.0
            cur_w += (sp if cur else 0) + ww
            cur.append((w, s, ww, sp))
        if cur:
            lines.append((cur, cur_w))
        spacing = float(self.opt("line_spacing", 1.12))
        align = self.opt("align", getattr(self.S, "default_align", "center"))
        tight = bool(self.opt("tight", getattr(self.S, "default_tight", False)))
        metrics = []
        for ln, lw in lines:
            asc = max(w.metrics(s)[0] for w, s, _, _ in ln)
            desc = max(w.metrics(s)[1] for w, s, _, _ in ln)
            cap = max(_cap_h(w.font, s) for w, s, _, _ in ln)
            metrics.append((asc, desc, max(s for _, s, _, _ in ln), cap))
        if tight:   # caps-only stacking (poster / lockup): line = cap height + a small gap
            gapk = float(self.opt("line_gap", 0.22))
            heights = [cap + (gapk * min(cap, metrics[k + 1][3]) if k + 1 < len(metrics) else 0)
                       for k, (_, _, _, cap) in enumerate(metrics)]
        else:
            heights = [(a + d) if k == len(lines) - 1 else max(a + d, sz * spacing)
                       for k, (a, d, sz, _) in enumerate(metrics)]
        total = sum(heights)
        y = cy - total / 2
        pos = {}
        x_min = y_min = 1e9
        x_max = y_max = -1e9
        # horizontal placement per line
        xa = float(self.opt("x", 0.08))
        main = max(range(len(lines)), key=lambda k: metrics[k][2]) if lines else 0
        lx = []
        for k, (ln, lw) in enumerate(lines):
            if align == "left":
                lx.append(self.W * xa)
            elif align == "right":
                lx.append(self.W * (1 - xa) - lw)
            else:
                lx.append((self.W - lw) / 2)
        if align == "lockup" and lines:   # small lines hug the big word: before = left edge, after = right edge
            mx0 = (self.W - lines[main][1]) / 2
            mx1 = mx0 + lines[main][1]
            inset = metrics[main][3] * 0.04
            for k, (ln, lw) in enumerate(lines):
                if k < main:
                    lx[k] = mx0 + inset
                elif k > main:
                    lx[k] = mx1 - lw - inset
                else:
                    lx[k] = mx0
        for k, ((ln, lw), (asc, desc, _, cap), h) in enumerate(zip(lines, metrics, heights)):
            x = lx[k]
            base = y + (cap if tight else asc)
            for w, s, ww, sp in ln:
                a = w.metrics(s)[0]
                pos[w.i] = (x, base - a, s)
                x_min, x_max = min(x_min, x), max(x_max, x + ww)
                x += ww + sp
            y_min, y_max = min(y_min, y), max(y_max, y + (cap if tight else asc + desc))
            y += h
        return pos, (x_min, y_min, x_max, y_max)

    # ---------------- events / sfx
    def sfx_events(self):
        spec = self.spec.get("sfx")
        if not spec:
            return []
        items = spec if isinstance(spec, list) else [spec]
        out = []
        for it in items:
            if isinstance(it, str):
                it = {"file": it}
            on = it.get("on", "words")
            times = [float(x) for x in on] if isinstance(on, list) else self.S.events(on)
            off = float(it.get("offset", 0))
            for t in times:
                if 0 <= t <= self.dur:
                    out.append((self.start + t + off, it["file"], float(it.get("volume", 0.8)),
                                float(it.get("jitter", 0.2))))
        return out

    # ---------------- drawing
    def tile(self, text, fpath, size, color, plain=False):
        size = max(6, int(round(size)))
        key = (text, fpath, size, color, plain)
        t = self.tiles.get(key)
        if t is not None:
            return t
        f = font_at(fpath, size)
        stroke = max(2, size // 11) if self.style_t == "outline" else 0
        if self.style_t == "outline" and self.opt("stroke") is not None:
            stroke = int(round(float(self.opt("stroke")) * size / max(1.0, self.size)))
        sh = max(2, size // 16) if self.style_t == "shadow" else 0
        if plain:
            stroke = sh = 0
        pad = stroke + sh * 2 + 4
        asc, desc = f.getmetrics()
        w = int(f.getlength(text)) + 2 * pad + 2
        h = asc + desc + 2 * pad
        im = Image.new("RGBA", (max(1, w), max(1, h)), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        if sh:
            d.text((pad + sh, pad + sh), text, font=f, fill=(0, 0, 0, 160), anchor="la")
            im = im.filter(ImageFilter.GaussianBlur(sh * 0.7))
            d = ImageDraw.Draw(im)
        d.text((pad, pad), text, font=f, fill=color, anchor="la", stroke_width=stroke, stroke_fill=self.stroke_color)
        t = (im, pad)
        if len(self.tiles) > 3000:
            self.tiles.clear()
        self.tiles[key] = t
        return t

    def render(self, t):
        if t < 0 or t > self.dur:
            return None
        if hasattr(self.S, "render_full"):
            return self.S.render_full(t)
        ops, cam = self.S.frame(t)
        if not ops:
            return None
        if self.out_dur and t > self.out_start:
            apply_out(self, ops, clamp((t - self.out_start) / self.out_dur))
        fx, fy, zoom = cam if cam else (self.W / 2, self.cy, 1.0)
        life = t / self.dur
        zoom *= 1 + self.push * life
        pu = float(self.opt("unit_punch", 0))
        if pu and getattr(self.S, "T", None):
            past = [x for x in self.S.T if x <= t]
            if past:
                zoom *= 1 + pu * math.exp(-(t - past[-1]) * 9)
        kick = self.S.kick(t)
        if kick:
            r = random.Random(self.seed + int(t * self.fps))
            fx += r.uniform(-1, 1) * kick * 18 / zoom
            fy += r.uniform(-1, 1) * kick * 18 / zoom
            zoom *= 1 + 0.04 * kick
        layer = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        cx0, cy0 = self.W / 2, self.H / 2 if cam else self.cy

        def sx(x):
            return (x - fx) * zoom + cx0

        def sy(y):
            return (y - fy) * zoom + cy0

        for op in ops:
            k = op.get("kind", "text")
            a = clamp(op.get("alpha", 1.0))
            if a <= 0.01:
                continue
            if k == "rect":
                x0, y0, x1, y1 = op["box"]
                col = rgb(op["color"]) + (int(255 * a),)
                d.rounded_rectangle([sx(x0), sy(y0), sx(x1), sy(y1)], radius=max(0, int(op.get("radius", 0) * zoom)),
                                    fill=col)
                continue
            if k == "line":
                x0, y0, x1, y1 = op["pts"]
                d.line([sx(x0), sy(y0), sx(x1), sy(y1)], fill=rgb(op["color"]) + (int(255 * a),),
                       width=max(2, int(op.get("width", 8) * zoom)))
                continue
            im, pad = self.tile(op["text"], op["font"], op["size"] * zoom, op["color"], op.get("plain", False))
            sc = op.get("scale", 1.0)
            tw, th = im.size
            cx = sx(op["x"]) - pad + tw / 2 + op.get("dx", 0) * zoom
            cy = sy(op["y"]) - pad + th / 2 + op.get("dy", 0) * zoom
            if op.get("pivot"):
                px, py = sx(op["pivot"][0]), sy(op["pivot"][1])
                cx, cy = px + (cx - px) * sc, py + (cy - py) * sc
            if abs(sc - 1) > 1e-3:
                nw, nh = max(1, int(tw * sc)), max(1, int(th * sc))
                if nw > 4 * self.W or nh > 4 * self.H:
                    continue
                im = im.resize((nw, nh), Image.BICUBIC)
            if op.get("rot"):
                im = im.rotate(-op["rot"], resample=Image.BICUBIC, expand=True)
            b = op.get("blur", 0)
            if b > 0.4:
                pb = int(b * 2.5)
                big = Image.new("RGBA", (im.size[0] + 2 * pb, im.size[1] + 2 * pb), (0, 0, 0, 0))
                big.paste(im, (pb, pb))
                im = big.filter(ImageFilter.GaussianBlur(b * zoom))
            for gdx, gdy, ga in op.get("ghosts", ()):
                self._paste(layer, im, cx + gdx * zoom, cy + gdy * zoom, a * ga)
            self._paste(layer, im, cx, cy, a)
        if self.opt("glow"):
            layer = glow(layer, float(self.opt("glow")), rgb(self.opt("glow_color", self.spec.get("accent", "#FFFFFF"))))
        if self.fill is not None:
            layer = self._apply_fill(layer, t)
        return layer

    # ---------------- photo inside the letters
    def _init_fill(self, path):
        from PIL import ImageOps
        im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
        W, H = self.W, self.H
        sc = max(W / im.width, H / im.height)
        im = im.resize((max(W, int(im.width * sc + 0.5)), max(H, int(im.height * sc + 0.5))), Image.LANCZOS)
        l, tp = (im.width - W) // 2, (im.height - H) // 2
        self.fill = im.crop((l, tp, l + W, tp + H))
        if self.opt("fill_grade"):
            from grade import apply_grade
            self.fill = apply_grade(self.fill, self.opt("fill_grade"), float(self.opt("fill_grade_strength", 1.0)))
        m = self.spec.get("_scene_motion") or ["none", 0.1, self.dur]
        self.fill_motion = (m[0], float(m[1]), max(0.1, float(m[2])))
        self.style_t = "plain"
        self.reveal = self.opt("reveal", False)
        self.reveal_at = None
        self._reveal_mask = None

    def _fill_frame(self, t):
        motion, a, sd = self.fill_motion
        p = clamp((self.start + t) / sd)
        z = 1 + a * p if motion == "zoom_in" else 1 + a * (1 - p) if motion == "zoom_out" else 1.0
        if z == 1.0:
            return self.fill
        W, H = self.W, self.H
        cw, ch = W / z, H / z
        return self.fill.resize((W, H), Image.BICUBIC, box=((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))

    def _apply_fill(self, layer, t):
        W, H = self.W, self.H
        mask = layer.getchannel("A")
        if self.reveal:
            r0 = self.S.reveal_end() + float(self.opt("reveal_hold", 0.5))
            rd = float(self.opt("reveal_dur", 0.8))
            if t >= r0:
                if self._reveal_mask is None:
                    base = self.render_ops_only(r0)
                    self._reveal_mask = base.getchannel("A") if base else mask
                p = clamp((t - r0) / rd)
                z = math.exp(math.log(float(self.opt("reveal_zoom", 30))) * e_in(p))
                bb = self._reveal_mask.getbbox() or (0, 0, W, H)
                fx, fy = self.opt("reveal_focus", None) or ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)
                cw, ch = W / z, H / z
                fx, fy = clamp(fx, cw / 2, W - cw / 2), clamp(fy, ch / 2, H - ch / 2)
                mz = self._reveal_mask.resize((W, H), Image.BILINEAR,
                                              box=(fx - cw / 2, fy - ch / 2, fx + cw / 2, fy + ch / 2))
                ramp = int(255 * clamp((p - 0.55) / 0.45))
                mask = mz.point(lambda v, r=ramp: max(v, r))
        img = self._fill_frame(t)
        out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        if self.opt("fill_shadow", True) and mask.getbbox():
            sh = mask.filter(ImageFilter.GaussianBlur(max(4, self.size * 0.06))).point(lambda v: int(v * 0.75))
            shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            shadow.putalpha(sh)
            out.alpha_composite(shadow, (0, int(self.size * 0.03)))
        if self.opt("fill_edge"):
            edge = mask.filter(ImageFilter.MaxFilter(5))
            e = Image.new("RGBA", (W, H), rgb(self.opt("fill_edge")) + (0,))
            e.putalpha(edge)
            out.alpha_composite(e)
        im = img.convert("RGBA")
        im.putalpha(mask)
        out.alpha_composite(im)
        return out

    def render_ops_only(self, t):
        f, self.fill = self.fill, None
        try:
            return self.render(min(t, self.dur))
        finally:
            self.fill = f

    def _paste(self, layer, im, cx, cy, a):
        if a < 0.999:
            im = im.copy()
            im.putalpha(im.getchannel("A").point(lambda v, a=a: int(v * a)))
        x, y = int(round(cx - im.size[0] / 2)), int(round(cy - im.size[1] / 2))
        sx_, sy_ = max(0, -x), max(0, -y)
        if sx_ >= im.size[0] or sy_ >= im.size[1] or x >= self.W or y >= self.H:
            return
        if x + im.size[0] > self.W or y + im.size[1] > self.H:
            im = im.crop((0, 0, min(im.size[0], self.W - x), min(im.size[1], self.H - y)))
        layer.alpha_composite(im, (max(0, x), max(0, y)), (sx_, sy_))


def glow(layer, radius, color):
    bbox = layer.getbbox()
    if not bbox:
        return layer
    m = int(radius * 3)
    W, H = layer.size
    box = (max(0, bbox[0] - m), max(0, bbox[1] - m), min(W, bbox[2] + m), min(H, bbox[3] + m))
    im = layer.crop(box)
    a = im.getchannel("A").filter(ImageFilter.GaussianBlur(radius)).point(lambda v: min(255, int(v * 1.7)))
    g = Image.new("RGBA", im.size, color + (0,))
    g.putalpha(a)
    g.alpha_composite(im)
    out = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    out.paste(g, box[:2])
    return out


def apply_out(el, ops, p):
    mode = el.out
    r = random.Random(el.seed + 5)
    n = max(1, len(ops))
    for i, op in enumerate(ops):
        if mode == "fade":
            op["alpha"] = op.get("alpha", 1) * (1 - p)
        elif mode == "blur":
            op["blur"] = op.get("blur", 0) + e_in(p) * 18
            op["alpha"] = op.get("alpha", 1) * (1 - p)
        elif mode == "up":
            q = clamp(p * 1.6 - 0.6 * i / n)
            op["dy"] = op.get("dy", 0) - e_in(q) * el.size * 1.2
            op["alpha"] = op.get("alpha", 1) * (1 - q)
        elif mode == "drop":
            q = clamp(p * 1.6 - 0.6 * i / n)
            op["dy"] = op.get("dy", 0) + e_in(q) * el.H * 0.6
            op["rot"] = op.get("rot", 0) + q * r.uniform(-40, 40)
        elif mode == "scatter":
            ang = r.uniform(0, 2 * math.pi)
            op["dx"] = op.get("dx", 0) + math.cos(ang) * e_in(p) * el.W * 0.8
            op["dy"] = op.get("dy", 0) + math.sin(ang) * e_in(p) * el.H * 0.5
            op["rot"] = op.get("rot", 0) + p * r.uniform(-200, 200)
            op["alpha"] = op.get("alpha", 1) * (1 - p * p)
        elif mode == "zoom":
            op["scale"] = op.get("scale", 1) * (1 + e_in(p) * 1.5)
            op["alpha"] = op.get("alpha", 1) * (1 - p)
        elif mode == "cut":
            op["alpha"] = 0 if p > 0 else op.get("alpha", 1)


# ------------------------------------------------------------------ word entrances (shared)
WORD_IN = ("snap", "rise", "pop", "punch", "blur", "whip", "whip_alt", "drop", "zoom", "type", "fade", "slide_up")


def word_in(el, mode, op, u, k, size):
    """Modify a word op for its entrance at progress u (0..1). k = word index."""
    if mode == "snap":       # appears instantly with a tiny settle: fast, clean, readable
        op["scale"] = op.get("scale", 1) * (1 + 0.1 * (1 - e_out(u)))
        op["alpha"] = op.get("alpha", 1) * (1 if u > 0 else 0)
        return op
    if mode == "rise":
        e = e_out(u)
        op["dy"] = op.get("dy", 0) + (1 - e) * size * 0.55
        op["alpha"] = op.get("alpha", 1) * e
    elif mode == "slide_up":   # rises from behind the line (masked look without a mask)
        e = e_out(u)
        op["dy"] = op.get("dy", 0) + (1 - e) * size * 0.9
        op["alpha"] = op.get("alpha", 1) * clamp(u * 2.5)
        op["scale"] = op.get("scale", 1) * (0.9 + 0.1 * e)
    elif mode == "pop":
        op["scale"] = op.get("scale", 1) * (0.35 + 0.65 * e_back(u))
        op["alpha"] = op.get("alpha", 1) * clamp(u * 3)
    elif mode == "punch":
        op["scale"] = op.get("scale", 1) * (1 + 0.35 * (1 - e_out(clamp(u * 1.6))))
        op["alpha"] = op.get("alpha", 1) * (1 if u > 0 else 0)
    elif mode == "blur":
        op["blur"] = op.get("blur", 0) + (1 - e_out(u)) * size * 0.14
        op["alpha"] = op.get("alpha", 1) * e_out(u)
        op["scale"] = op.get("scale", 1) * (1.12 - 0.12 * e_out(u))
    elif mode in ("whip", "whip_alt"):
        side = -1 if (mode == "whip_alt" and k % 2 == 0) else 1
        e = e_out(u)
        off = (1 - e) * el.W * 0.6 * side
        op["dx"] = op.get("dx", 0) + off
        v = (1 - u) ** 2 * 70 * side          # trail length follows velocity
        op["ghosts"] = [(v * i, 0, 0.32 / i) for i in (1, 2, 3)] if u < 0.85 else []
        op["alpha"] = op.get("alpha", 1) * clamp(u * 4)
    elif mode == "drop":
        op["dy"] = op.get("dy", 0) - (1 - e_bounce(u)) * size * 1.6
        op["alpha"] = op.get("alpha", 1) * clamp(u * 5)
    elif mode == "zoom":
        op["scale"] = op.get("scale", 1) * (1 + 2.2 * (1 - e_out(u)))
        op["alpha"] = op.get("alpha", 1) * clamp(u * 2.5)
    elif mode == "type":
        n = len(op["text"])
        m = int(math.ceil(u * n)) if u > 0 else 0
        op["text"] = op["text"][:m] or " "
        if m == 0:
            op["alpha"] = 0
    elif mode == "fade":
        op["alpha"] = op.get("alpha", 1) * u
    return op


# ------------------------------------------------------------------ styles
class Style:
    default_style = "outline"
    default_font = None
    default_upper = False
    default_wps = 3.0
    default_out = "fade"
    fills_image = False
    default_size = 110
    default_position = "center"
    default_push = 0.04
    anim = 0.3
    word_mode = "rise"

    def __init__(self, el):
        self.el = el

    def setup(self):
        el = self.el
        self.T = el.unit_times(el.words)
        self.anim = float(el.opt("word_dur", self.anim))
        self.mode = el.opt("word_in", self.word_mode)
        if self.mode not in WORD_IN:
            raise ValueError(f"unknown word_in '{self.mode}'. Options: {', '.join(WORD_IN)}")

    tail = 0.5   # seconds the finished sentence should stay readable before the exit

    def fit_time(self):
        """Compress rate-based timing so the whole reveal (plus `tail`) fits before the exit starts."""
        el = self.el
        if el.opt("word_times") or el.opt("on_beats") or el.opt("no_fit"):
            return
        limit = el.dur - el.out_dur - self.tail
        end = self.reveal_end()
        lists = [n for n in ("T", "CT", "page_T") if getattr(self, n, None)]
        t0 = min(getattr(self, n)[0] for n in lists)
        if end <= limit or end - t0 <= 0:
            return
        f = max(0.25, (limit - t0 - (end - max(getattr(self, n)[-1] for n in lists))) /
                max(1e-3, max(getattr(self, n)[-1] for n in lists) - t0))
        for n in lists:
            setattr(self, n, [t0 + (x - t0) * f for x in getattr(self, n)])
        if hasattr(self, "span"):
            self.span *= f

    def latest(self, t, T=None):
        T = T or self.T
        k = -1
        for i, x in enumerate(T):
            if x <= t:
                k = i
            else:
                break
        return k

    def reveal_end(self):
        return self.T[-1] + self.anim

    def events(self, on):
        el = self.el
        if on in ("words", "units", "in"):
            return list(self.T)
        if on == "chars":
            return self.char_times() if hasattr(self, "char_times") else list(self.T)
        if on == "emph":
            return [self.T[w.i] for w in el.words if w.emph]
        if on == "strike":
            return [self.T[w.i] + self.anim + 0.15 for w in el.words if w.strike]
        if on == "pages":
            return [self.T[p[0].i] for p in getattr(self, "pages", [el.words])]
        if on == "start":
            return [self.T[0]]
        if on == "in_end":
            return [self.reveal_end()]
        if on == "out_start":
            return [el.out_start] if el.out_dur else []
        if on == "end":
            return [el.dur]
        raise ValueError(f"unknown sfx 'on' value for a sentence: {on}")

    def kick(self, t):
        """Camera kick strength 0..1 (big-emphasis words land with a jolt)."""
        if not self.el.opt("impact", True):
            return 0
        best = 0
        for w in self.el.words:
            if w.emph == 2:
                dt = t - self.T[w.i]
                if 0 <= dt < 0.25:
                    best = max(best, 1 - dt / 0.25)
        return best

    def word_op(self, w, x, y, size, u, extra=None):
        el = self.el
        color = w.color
        ops = []
        if w.emph and el.emph_style == "box":
            color = rgb(el.opt("box_text_color", "#111111"))
        op = {"text": w.text, "font": w.font, "size": size, "color": color, "x": x, "y": y,
              "pivot": None}
        word_in(el, self.mode, op, u, w.i, size)
        if extra:
            op.update(extra)
        asc, desc = w.metrics(size)
        ww = w.adv(size)
        if w.emph and el.emph_style == "box":
            op["plain"] = True
            p = font_at(w.font, size).getlength(" ") * 0.55
            sc = op.get("scale", 1.0)
            cx, cy = x + ww / 2 + op.get("dx", 0), y + (asc + desc * 0.5) / 2 + op.get("dy", 0)
            hw, hh = (ww / 2 + p) * sc, ((asc + desc * 0.5) / 2 + size * 0.08) * sc
            ops.append({"kind": "rect", "box": (cx - hw, cy - hh, cx + hw, cy + hh),
                        "color": el.accent, "radius": size * 0.16, "alpha": op.get("alpha", 1)})
        if op.get("pivot") is None:
            op["pivot"] = (x + ww / 2, y + asc * 0.55)
        ops.append(op)
        if w.emph and el.emph_style == "underline":
            v = clamp((u - 0.4) / 0.6)
            if v > 0:
                yy = y + asc + desc * 0.35
                ops.append({"kind": "line", "pts": (x, yy, x + ww * e_out(v), yy), "color": el.accent,
                            "width": max(4, size * 0.07), "alpha": op.get("alpha", 1)})
        return ops

    def strike_op(self, w, x, y, size, t):
        v = clamp((t - (self.T[w.i] + self.anim + 0.15)) / 0.25)
        if v <= 0:
            return []
        asc, _ = w.metrics(size)
        ww = w.adv(size)
        yy = y + asc * 0.58
        return [{"kind": "line", "pts": (x - size * 0.06, yy, x - size * 0.06 + (ww + size * 0.12) * e_out(v), yy),
                 "color": rgb(self.el.opt("strike_color", "#FF3B3B")), "width": max(5, size * 0.09)}]


class Build(Style):
    """Words write in one by one; with reflow the sentence re-centres as it grows."""
    default_size = 124
    word_mode = "rise"

    def setup(self):
        super().setup()
        el = self.el
        self.reflow = bool(el.opt("reflow", True))
        self.shift = float(el.opt("shift_dur", 0.28))
        self.full, _ = el.layout(el.words)
        self.L = {}

    def prefix(self, k):
        if k not in self.L:
            self.L[k], _ = self.el.layout(self.el.words[:k + 1])
        return self.L[k]

    def frame(self, t):
        el = self.el
        k = self.latest(t)
        if k < 0:
            return [], None
        if self.reflow:
            cur = self.prefix(k)
            prev = self.prefix(k - 1) if k > 0 else cur
            e = e_inout(clamp((t - self.T[k]) / self.shift))
        ops = []
        for j in range(k + 1):
            w = el.words[j]
            if self.reflow:
                x1, y1, s1 = cur[j]
                if j in prev:
                    x0, y0, s0 = prev[j]
                elif k > 0 and abs(cur[k - 1][1] - y1) < 1 and (k - 1) in prev:
                    # the new word rides along with the line it joins, so it never overlaps its neighbour
                    px, py, _ = prev[k - 1]
                    x0, y0, s0 = x1 + (px - cur[k - 1][0]), y1 + (py - cur[k - 1][1]), s1
                else:
                    x0, y0, s0 = cur[j]
                x, y, s = lerp(x0, x1, e), lerp(y0, y1, e), lerp(s0, s1, e)
            else:
                x, y, s = self.full[j]
            u = clamp((t - self.T[j]) / self.anim)
            ops += self.word_op(w, x, y, s, u)
            if w.strike:
                ops += self.strike_op(w, x, y, s, t)
        return ops, None


class QuickWords(Build):
    """Fast word-by-word writing on a photo: words snap in, the line re-centres, soft shadow for legibility."""
    default_style = "shadow"
    default_wps = 5.5
    default_size = 96
    word_mode = "snap"
    anim = 0.1

    def setup(self):
        super().setup()
        self.shift = float(self.el.opt("shift_dur", 0.14))


class ImageText(QuickWords):
    """The photo shows through big letters that write in word by word; optional zoom-through reveal."""
    default_style = "plain"
    default_font = "/System/Library/Fonts/Supplemental/Impact.ttf"
    default_upper = True
    default_size = 260
    default_wps = 4.0
    default_push = 0.03
    fills_image = True

    def setup(self):
        self.el.spec.setdefault("line_spacing", 0.98)
        super().setup()

    @property
    def tail(self):
        el = self.el
        if el.opt("reveal"):
            return float(el.opt("reveal_hold", 0.5)) + float(el.opt("reveal_dur", 0.8)) + 0.3
        return 0.6

    @property
    def default_out(self):
        return "none" if self.el.opt("reveal") else "fade"

    def events(self, on):
        if on == "reveal":
            return [self.reveal_end() + float(self.el.opt("reveal_hold", 0.5))]
        return Style.events(self, on)


class Punch(Style):
    """One word (or `chunk` words) at a time, big and centred, each replacing the last."""
    default_chunk = 1
    default_size = 190
    default_push = 0.0
    word_mode = "punch"
    anim = 0.18

    def setup(self):
        super().setup()
        el = self.el
        chunk = int(el.opt("chunk", self.default_chunk))
        self.pages, cur = [], []
        for w in el.words:
            if cur and (w.page or len(cur) >= chunk or (cur[-1].text[-1:] in ".!?" and chunk > 1)):
                self.pages.append(cur)
                cur = []
            cur.append(w)
        if cur:
            self.pages.append(cur)
        self.layouts = []
        for pg in self.pages:   # fit each page to the width
            sc = 1.0
            while True:
                pos, bb = el.layout(pg, max_w=el.max_w * 1.5, scale=sc)
                if bb[2] - bb[0] <= el.max_w or sc < 0.3:
                    break
                sc *= 0.92
            if len(pg) > 1:
                pos, bb = el.layout(pg, scale=sc)
            self.layouts.append(pos)
        self.page_T = [self.T[pg[0].i] for pg in self.pages]

    def frame(self, t):
        p = self.latest(t, self.page_T)
        if p < 0:
            return [], None
        pg, pos = self.pages[p], self.layouts[p]
        ops = []
        for w in pg:
            if self.T[w.i] > t:
                continue
            x, y, s = pos[w.i]
            u = clamp((t - self.T[w.i]) / self.anim)
            rot = 0.0
            if w.emph and self.el.opt("tilt", True):
                rot = (-4 if w.i % 2 else 4) * (1 - 0.6 * e_out(u))
            ops += self.word_op(w, x, y, s, u, {"rot": rot} if rot else None)
            if w.strike:
                ops += self.strike_op(w, x, y, s, t)
        return ops, None

    def kick(self, t):
        k = super().kick(t)
        if not self.el.opt("impact", True):
            return k
        for w in self.el.words:
            if w.emph:
                dt = t - self.T[w.i]
                if 0 <= dt < 0.2:
                    k = max(k, 0.6 * (1 - dt / 0.2))
        return k


class Captions(Punch):
    """Pages of a few words; a highlight box slides to the word being said."""
    default_chunk = 3
    default_size = 86
    default_position = "lower"
    default_push = 0.0
    word_mode = "pop"
    anim = 0.16

    def kick(self, t):
        return 0

    def frame(self, t):
        el = self.el
        p = self.latest(t, self.page_T)
        if p < 0:
            return [], None
        pg, pos = self.pages[p], self.layouts[p]
        t0 = self.page_T[p]
        upage = clamp((t - t0) / self.anim)
        act = max(w.i for w in pg if self.T[w.i] <= t)
        box_ops, ops = [], []
        mode = el.opt("active_style", "box")
        hc = rgb(el.opt("active_color", el.spec.get("accent", "#FFD400")))

        def rect(i):
            x, y, s = pos[i]
            w = el.words[i]
            asc, desc = w.metrics(s)
            pd = s * 0.16
            return (x - pd, y - pd * 0.35, x + w.adv(s) + pd, y + asc + desc * 0.55 + pd * 0.35)

        if mode == "box":
            prev = act - 1 if act - 1 >= pg[0].i else act
            e = e_out(clamp((t - self.T[act]) / 0.12))
            r0, r1 = rect(prev), rect(act)
            box = tuple(lerp(a, b, e) for a, b in zip(r0, r1))
            sc = 0.6 + 0.4 * e_back(upage)
            cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
            box = (cx + (box[0] - cx) * sc, cy + (box[1] - cy) * sc, cx + (box[2] - cx) * sc, cy + (box[3] - cy) * sc)
            box_ops.append({"kind": "rect", "box": box, "color": hc, "radius": pos[act][2] * 0.2})
        for w in pg:
            x, y, s = pos[w.i]
            active = w.i == act
            col = (rgb(el.opt("box_text_color", "#111111")) if mode == "box" else hc) if active else w.color
            op = {"text": w.text, "font": w.font, "size": s, "color": col, "x": x, "y": y,
                  "scale": (1.0 + 0.08 * (1 - e_out(clamp((t - self.T[w.i]) / 0.15)))) if active else 1.0,
                  "plain": active and mode == "box"}
            asc, _ = w.metrics(s)
            op["pivot"] = (x + w.adv(s) / 2, y + asc * 0.55)
            word_in(el, self.mode, op, upage, w.i, s)
            if el.opt("reveal", "page") == "word" and self.T[w.i] > t:
                op["alpha"] = 0
            ops.append(op)
        return box_ops + ops, None


class Stack(Style):
    """Each line holds one word (short words merged), all lines sized to the same width; camera pulls back."""
    default_size = 150
    default_push = 0.0
    word_mode = "whip_alt"
    anim = 0.32

    def setup(self):
        el = self.el
        merge = int(el.opt("merge_short", 3))
        groups, cur = [], []
        for w in el.words:
            cur.append(w)
            if len(w.text.strip(".,!?")) <= merge and w is not el.words[-1] and not w.emph:
                continue
            groups.append(cur)
            cur = []
        if cur:
            groups.append(cur)
        self.groups = groups
        target = el.W * float(el.opt("stack_width", 0.8))
        lo, hi = el.W * 0.06, el.W * float(el.opt("max_size", 0.32))
        self.units = []
        for g in groups:
            txt = " ".join(w.text for w in g)
            emph = max(w.emph for w in g)
            fpath = g[-1].font if emph else g[0].font
            base = 100
            adv = font_at(fpath, base).getlength(txt)
            s = clamp(base * target / max(1, adv), lo, hi)
            col = el.accent if emph else el.color
            self.units.append({"text": txt, "font": fpath, "size": s, "color": col, "emph": emph, "first": g[0].i})
        Style.setup(self)
        self.T = [el.unit_times(el.words)[u["first"]] for u in self.units] if not el.opt("on_beats") else \
            el.unit_times(self.units)
        gap = float(el.opt("stack_gap", 0.06))
        y, self.Y = 0.0, []
        for u in self.units:
            f = font_at(u["font"], u["size"])
            asc, desc = f.getmetrics()
            u["h"] = asc + desc * 0.35
            u["w"] = f.getlength(u["text"])
            self.Y.append(y)
            y += u["h"] + u["size"] * gap
        self.fill = float(el.opt("fill", 0.72))

    def cam_for(self, k):
        top = self.Y[0]
        bot = self.Y[k] + self.units[k]["h"]
        h = bot - top
        zoom = min(1.0, self.el.H * self.fill / max(1, h))
        return (self.el.W / 2, (top + bot) / 2, zoom)

    def events(self, on):
        if on == "emph":
            return [self.T[i] for i, u in enumerate(self.units) if u["emph"]]
        return Style.events(self, on)

    def kick(self, t):
        if not self.el.opt("impact", True):
            return 0
        best = 0
        for i, u in enumerate(self.units):
            if u["emph"]:
                dt = t - self.T[i]
                if 0 <= dt < 0.22:
                    best = max(best, 1 - dt / 0.22)
        return best

    def frame(self, t):
        el = self.el
        k = self.latest(t)
        if k < 0:
            return [], None
        c1 = self.cam_for(k)
        c0 = self.cam_for(k - 1) if k > 0 else c1
        e = e_inout(clamp((t - self.T[k]) / 0.45))
        cam = tuple(lerp(a, b, e) for a, b in zip(c0, c1))
        ops = []
        for i in range(k + 1):
            u = self.units[i]
            x = (el.W - u["w"]) / 2
            op = {"text": u["text"], "font": u["font"], "size": u["size"], "color": u["color"], "x": x, "y": self.Y[i],
                  "pivot": (el.W / 2, self.Y[i] + u["h"] / 2)}
            mode = "zoom" if (u["emph"] and el.opt("emph_slam", True)) else self.mode
            word_in(el, mode, op, clamp((t - self.T[i]) / self.anim), i, u["size"])
            ops.append(op)
        return ops, cam

    def reveal_end(self):
        return self.T[-1] + self.anim


class CameraType(Style):
    """Typed letter by letter, big, with the camera following the cursor; pulls back at the end."""
    default_size = 150
    default_push = 0.0

    def setup(self):
        el = self.el
        self.T = None
        self.world_w = el.W * float(el.opt("world_width", 1.7))
        self.pos, self.bb = el.layout(el.words, max_w=self.world_w)
        chars = []
        for w in el.words:
            for ci in range(len(w.text)):
                chars.append((w, ci, w.text[ci]))
            chars.append((w, len(w.text), " "))
        self.chars = chars
        self.CT = el.unit_times([c[2] for c in chars], char_level=True)
        self.T = [self.CT[next(i for i, c in enumerate(chars) if c[0] is w)] for w in el.words]
        self.anim = 0.0
        self.mode = "fade"
        self.zoom_in = float(el.opt("zoom", 1.0))
        bw, bh = self.bb[2] - self.bb[0], self.bb[3] - self.bb[1]
        self.fit = min(el.W * 0.86 / max(1, bw), el.H * 0.6 / max(1, bh), 1.6)
        self.hold = float(el.opt("hold", 0.3))
        self.pull = float(el.opt("pull_dur", 0.8))
        self.tail = self.hold + self.pull + 0.6

    def char_times(self):
        return [t for t, c in zip(self.CT, self.chars) if c[2] != " "]

    def reveal_end(self):
        return self.CT[-1]

    def cursor_at(self, t):
        n = self.latest(t, self.CT)
        if n < 0:
            w = self.el.words[0]
            x, y, s = self.pos[w.i]
            return x, y + w.metrics(s)[0] * 0.5, s
        w, ci, _ = self.chars[n]
        x, y, s = self.pos[w.i]
        f = font_at(w.font, s)
        return x + f.getlength(w.text[:ci + 1]), y + w.metrics(s)[0] * 0.5, s

    def frame(self, t):
        el = self.el
        ops = []
        n = self.latest(t, self.CT)
        visible = {}
        for i in range(n + 1):
            w, ci, _ = self.chars[i]
            visible[w.i] = ci + 1
        for w in el.words:
            m = min(visible.get(w.i, 0), len(w.text))
            if m <= 0:
                continue
            x, y, s = self.pos[w.i]
            ops.append({"text": w.text[:m], "font": w.font, "size": s, "color": w.color, "x": x, "y": y})
            if w.strike and m == len(w.text):
                ops += self.strike_op(w, x, y, s, t)
        # cursor
        cx, cy, s = self.cursor_at(t)
        done = t > self.reveal_end()
        if not done or int(t * 2.4) % 2 == 0:
            asc = s * 0.75
            ops.append({"kind": "rect", "box": (cx + s * 0.05, cy - asc * 0.62, cx + s * 0.12, cy + asc * 0.5),
                        "color": el.accent if el.opt("cursor_accent", True) else el.color})
        # camera: follow the cursor (smoothed), then pull back to show everything
        samples = [self.cursor_at(max(0, t - i * 0.04)) for i in range(8)]
        fx = sum(sp[0] for sp in samples) / len(samples)
        fy = sum(sp[1] for sp in samples) / len(samples)
        z = self.zoom_in
        half = el.W / 2 / z
        fx = clamp(fx, self.bb[0] + half * 0.7, max(self.bb[0] + half * 0.7, self.bb[2] - half * 0.7))
        ep = e_inout(clamp((t - self.reveal_end() - self.hold) / self.pull))
        bcx, bcy = (self.bb[0] + self.bb[2]) / 2, (self.bb[1] + self.bb[3]) / 2
        cam = (lerp(fx, bcx, ep), lerp(fy, bcy, ep), lerp(z, self.fit, ep))
        return ops, cam

    def events(self, on):
        if on == "in_end":
            return [self.reveal_end()]
        if on == "pull":
            return [self.reveal_end() + self.hold]
        return Style.events(self, on)


class Cinematic(Style):
    """Letters resolve out of a blur; wide tracking tightens; elegant trailer title."""
    default_size = 104
    default_push = 0.05

    def setup(self):
        el = self.el
        self.pos, self.bb = el.layout(el.words)
        chars = []
        for w in el.words:
            x, y, s = self.pos[w.i]
            f = font_at(w.font, s)
            for ci, ch in enumerate(w.text):
                chars.append({"w": w, "ch": ch, "x": x + f.getlength(w.text[:ci]), "y": y, "s": s})
        self.chars = chars
        n = len(chars)
        span = float(el.opt("in_dur", max(0.8, n / float(el.opt("cps", 20)))))
        self.window = float(el.opt("letter_dur", 0.55))
        r = random.Random(el.seed)
        order = list(range(n))
        if el.opt("order", "left") == "random":
            r.shuffle(order)
        self.CT = [0.0] * n
        for rank, i in enumerate(order):
            self.CT[i] = float(el.opt("lead", 0)) + span * rank / max(1, n - 1)
        self.T = [min(self.CT[i] for i, c in enumerate(chars) if c["w"] is w) for w in el.words]
        self.anim = self.window
        self.mode = "fade"
        self.track = float(el.opt("tracking", 0.35))
        self.span = span
        lines = {}
        for c in chars:
            lines.setdefault(round(c["y"]), []).append(c)
        for ln in lines.values():
            xs = [c["x"] for c in ln]
            mid = (min(xs) + max(xs)) / 2
            for k, c in enumerate(ln):
                c["rel"] = (c["x"] - mid) / max(1, el.W)

    def char_times(self):
        return sorted(self.CT)

    def reveal_end(self):
        return max(self.CT) + self.window

    def frame(self, t):
        el = self.el
        tr = self.track * (1 - e_out(clamp(t / (self.span + self.window * 1.5))))
        ops = []
        for c, ct in zip(self.chars, self.CT):
            u = clamp((t - ct) / self.window)
            if u <= 0:
                continue
            e = e_out(u)
            s = c["s"]
            ops.append({"text": c["ch"], "font": c["w"].font, "size": s, "color": c["w"].color,
                        "x": c["x"] + c["rel"] * tr * el.W * 0.7, "y": c["y"], "alpha": e,
                        "blur": (1 - e) * s * 0.12, "dy": (1 - e) * s * 0.25, "scale": 1.25 - 0.25 * e})
        return ops, None


class Assemble(Style):
    """Letters fly in from random positions, spinning, and lock into place."""
    default_size = 112

    def setup(self):
        Cinematic.setup(self)
        el = self.el
        r = random.Random(el.seed + 3)
        for c in self.chars:
            c["fx"] = r.uniform(-0.6, 1.6) * el.W
            c["fy"] = r.choice([r.uniform(-0.4, 0.1), r.uniform(0.9, 1.4)]) * el.H
            c["fr"] = r.uniform(-240, 240)
            c["fs"] = r.uniform(0.4, 2.4)
        self.window = float(el.opt("letter_dur", 0.7))
        self.anim = self.window

    char_times = Cinematic.char_times
    reveal_end = Cinematic.reveal_end

    def frame(self, t):
        ops = []
        for c, ct in zip(self.chars, self.CT):
            u = clamp((t - ct) / self.window)
            if u <= 0:
                continue
            e = e_out(u)
            ops.append({"text": c["ch"], "font": c["w"].font, "size": c["s"], "color": c["w"].color,
                        "x": c["x"], "y": c["y"], "dx": (c["fx"] - c["x"]) * (1 - e), "dy": (c["fy"] - c["y"]) * (1 - e),
                        "rot": c["fr"] * (1 - e), "scale": lerp(c["fs"], 1.0, e), "alpha": clamp(u * 3)})
        return ops, None

    def events(self, on):
        if on == "lock":
            return [ct + self.window for ct in self.CT]
        return Style.events(self, on)



# ------------------------------------------------------------------ keyboard reveal
def _solve(A, b):
    """Tiny Gaussian elimination (no numpy)."""
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        M[c], M[p] = M[p], M[c]
        for r in range(n):
            if r != c and M[c][c]:
                f = M[r][c] / M[c][c]
                M[r] = [a - f * bb for a, bb in zip(M[r], M[c])]
    return [M[i][n] / M[i][i] for i in range(n)]


def perspective_coeffs(dst, src):
    """Coefficients for Image.transform(PERSPECTIVE): maps output quad `dst` back to input quad `src`."""
    A, b = [], []
    for (x, y), (u, v) in zip(dst, src):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y]); b.append(v)
    return _solve(A, b)


KB_ROWS = [
    [("`", 1), ("1", 1), ("2", 1), ("3", 1), ("4", 1), ("5", 1), ("6", 1), ("7", 1), ("8", 1), ("9", 1), ("0", 1),
     ("-", 1), ("=", 1), ("delete", 2)],
    [("tab", 1.5), ("Q", 1), ("W", 1), ("E", 1), ("R", 1), ("T", 1), ("Y", 1), ("U", 1), ("I", 1), ("O", 1), ("P", 1),
     ("[", 1), ("]", 1), ("\\", 1.5)],
    [("caps", 1.75), ("A", 1), ("S", 1), ("D", 1), ("F", 1), ("G", 1), ("H", 1), ("J", 1), ("K", 1), ("L", 1),
     (";", 1), ("'", 1), ("return", 2.25)],
    [("shift", 2.25), ("Z", 1), ("X", 1), ("C", 1), ("V", 1), ("B", 1), ("N", 1), ("M", 1), (",", 1), (".", 1),
     ("/", 1), ("shift", 2.75)],
    [("fn", 1), ("ctrl", 1), ("opt", 1), ("cmd", 1.25), (" ", 6), ("cmd", 1.25), ("opt", 1), ("<", 1), ("v", 1),
     (">", 1)],
]


class Keyboard(Style):
    """RGB-backlit keyboard; a scan beam sweeps across and switches every light off, then only the keys
    of the word light up one by one (laptop key sound per press) while the word appears above."""
    default_size = 170
    default_font = "/System/Library/Fonts/Supplemental/Arial Black.ttf"
    default_upper = True
    default_push = 0.05
    default_out = "none"
    tail = 0.6

    def setup(self):
        el = self.el
        self.word = " ".join(w.text for w in el.words)
        self.accent = rgb(el.opt("accent", "#5CF2FF"))
        W = el.W
        self.u = u = float(el.opt("key_unit", 76))
        gap = u * 0.1
        self.keys = []
        y = u * 0.35
        for r, row in enumerate(KB_ROWS):
            x = u * 0.35
            for label, wd in row:
                self.keys.append({"label": label, "box": (x + gap / 2, y + gap / 2, x + wd * u - gap / 2, y + u - gap / 2),
                                  "row": r})
                x += wd * u
            y += u
        self.KW, self.KH = int(15 * u + u * 0.7), int(5 * u + u * 0.7)
        # timeline
        self.lit_hold = float(el.opt("lit_hold", 0.7))
        self.sweep = float(el.opt("sweep_dur", 0.75))
        self.gap = float(el.opt("gap", 0.3))
        self.scan_t = float(el.opt("lead", 0.0)) + self.lit_hold
        t0 = self.scan_t + self.sweep + self.gap
        chars = [c for c in self.word]
        cps = float(el.opt("cps", 6))
        if el.opt("on_beats") and el.beats:
            per = (el.period or 0.5) * float(el.opt("beats_per_word", 1))
            first = next((b for b in el.beats if b >= t0 - 1e-3), t0)
            self.T = [first + i * per for i in range(len(chars))]
        else:
            self.T = [t0 + i / cps for i in range(len(chars))]
        self.chars = chars
        self.anim = 0.15
        self.mode = "fade"
        # which key each char presses
        self.press_key = []
        for c in chars:
            k = next((i for i, kk in enumerate(self.keys) if kk["label"] == c.upper()), None)
            self.press_key.append(k)
        # static base: chassis + dark keys with dim legends
        self.base = Image.new("RGBA", (self.KW, self.KH), (0, 0, 0, 0))
        d = ImageDraw.Draw(self.base)
        d.rounded_rectangle([0, 0, self.KW - 1, self.KH - 1], radius=int(u * 0.4),
                            fill=rgb(el.opt("chassis", "#16171B")) + (255,), outline=(48, 50, 58, 255), width=3)
        self.f_big = font_at(FONTS["bold"], u * 0.36)
        self.f_small = font_at(FONTS["bold"], u * 0.2)
        for k in self.keys:
            x0, y0, x1, y1 = k["box"]
            d.rounded_rectangle([x0, y0 + 3, x1, y1 + 3], radius=int(u * 0.14), fill=(6, 6, 8, 255))
            d.rounded_rectangle([x0, y0, x1, y1], radius=int(u * 0.14), fill=(30, 31, 36, 255))
            self._legend(d, k, (88, 90, 98, 255))
        # perspective: plane tilted away from the viewer
        tilt = float(el.opt("tilt", 0.22))
        bw = W * float(el.opt("kb_width", 1.35))
        bh = bw * self.KH / self.KW * (1 - tilt * 0.9)
        cx, cy = W / 2, el.H * float(el.opt("kb_position", 0.68))
        top_w = bw * (1 - tilt)
        self.quad = [(cx - top_w / 2, cy - bh / 2), (cx + top_w / 2, cy - bh / 2),
                     (cx + bw / 2, cy + bh / 2), (cx - bw / 2, cy + bh / 2)]
        self.coeffs = perspective_coeffs(self.quad, [(0, 0), (self.KW, 0), (self.KW, self.KH), (0, self.KH)])
        # word display
        self.wfont = font_at(el.words[0].font, el.size)
        self.wy = el.H * float(el.opt("word_position", 0.36))
        self.wx0 = (W - self.wfont.getlength(self.word)) / 2

    def _legend(self, d, k, col):
        x0, y0, x1, y1 = k["box"]
        lab = k["label"]
        f = self.f_big if len(lab) == 1 else self.f_small
        d.text(((x0 + x1) / 2, (y0 + y1) / 2), lab if lab != " " else "", font=f, fill=col, anchor="mm")

    def reveal_end(self):
        return self.T[-1] + 0.2 if self.T else self.scan_t + self.sweep

    def events(self, on):
        if on == "scan":
            return [self.scan_t]
        if on == "off":
            return [self.scan_t + self.sweep * 0.85]
        if on in ("keys", "chars", "words", "in"):
            return list(self.T)
        return Style.events(self, on)

    def kick(self, t):
        return 0

    def frame(self, t):
        return [], None

    def render_full(self, t):
        el = self.el
        u = self.u
        light = Image.new("RGBA", (self.KW, self.KH), (0, 0, 0, 0))
        d = ImageDraw.Draw(light)
        beam = None
        if t < self.scan_t + self.sweep:
            beam = (t - self.scan_t) / self.sweep * (self.KW + u * 2) - u
        n_typed = sum(1 for x in self.T if x <= t)
        pressed = {}
        for i in range(n_typed):
            k = self.press_key[i]
            if k is not None:
                pressed[k] = self.T[i]
        for idx, k in enumerate(self.keys):
            x0, y0, x1, y1 = k["box"]
            kx = (x0 + x1) / 2
            inten, col, dy = 0.0, None, 0
            # phase 1: RGB backlight wave, switched off as the scan beam passes
            off_at = self.scan_t + clamp((kx + u) / (self.KW + u * 2)) * self.sweep
            if t < off_at + 0.08:
                inten = 1.0 if t < off_at else 1 - (t - off_at) / 0.08
                h = (kx / self.KW * 0.85 - t * 0.35 + k["row"] * 0.04) % 1
                import colorsys
                col = tuple(int(v * 255) for v in colorsys.hsv_to_rgb(h, 0.85, 1))
            # phase 2: the word's keys light up when pressed
            if idx in pressed:
                dt = t - pressed[idx]
                pulse = 0.85 + 0.15 * math.sin((t - pressed[idx]) * 5) if dt > 0.4 else 1.0
                inten = max(inten, min(1.4, (1.4 - dt * 2.5)) if dt < 0.16 else pulse)
                col = self.accent
                dy = 4 * (1 - clamp(dt / 0.12)) if dt < 0.12 else 0
            if inten <= 0.01 or col is None:
                continue
            a = clamp(inten)
            strength = 1.0 if idx in pressed else 0.62
            fill = tuple(int(30 + (c * strength - 30) * a) for c in col)
            d.rounded_rectangle([x0, y0 + dy, x1, y1 + dy], radius=int(u * 0.14), fill=fill + (255,))
            lc = (255, 255, 255) if idx in pressed else tuple(min(255, int(c * 0.6 + 255 * 0.4 * a)) for c in col)
            self._legend(d, {"label": k["label"], "box": (x0, y0 + dy, x1, y1 + dy)}, lc + (255,))
        if beam is not None and -u < beam < self.KW + u:
            d.rectangle([beam - u * 0.06, 0, beam + u * 0.06, self.KH], fill=(255, 255, 255, 230))
        glow_l = light.filter(ImageFilter.GaussianBlur(u * 0.45))
        glow_s = light.filter(ImageFilter.GaussianBlur(u * 0.15))
        kb = self.base.copy()
        kb.alpha_composite(light)
        g2 = Image.new("RGBA", kb.size, (0, 0, 0, 0))
        g2.alpha_composite(glow_l)
        g2.alpha_composite(glow_l)
        # warp keyboard + glow into perspective
        W, H = el.W, el.H
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        big = Image.new("RGBA", (self.KW + 200, self.KH + 200), (0, 0, 0, 0))
        big.alpha_composite(g2, (100, 100))
        gl = big.transform((W, H), Image.PERSPECTIVE,
                           perspective_coeffs([(x, y) for x, y in self._expand(100)],
                                              [(0, 0), (big.width, 0), (big.width, big.height), (0, big.height)]),
                           Image.BICUBIC)
        layer.alpha_composite(kb.transform((W, H), Image.PERSPECTIVE, self.coeffs, Image.BICUBIC))
        gl.putalpha(gl.getchannel("A").point(lambda v: int(v * float(self.el.opt("bloom", 0.5)))))
        layer.alpha_composite(gl)   # light bloom on top of the keys
        # the word, typed above the keyboard
        typed = "".join(self.chars[:n_typed])
        if typed.strip():
            wl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            wd = ImageDraw.Draw(wl)
            last = self.T[n_typed - 1]
            sc = 1 + 0.18 * (1 - clamp((t - last) / 0.15))
            if self.el.opt("word_style", "glow") == "plain":
                wd.text((self.wx0, self.wy), typed, font=self.wfont, fill=el.color + (255,), anchor="lm")
            else:
                wd.text((self.wx0, self.wy), typed, font=self.wfont, fill=(255, 255, 255, 255), anchor="lm")
                gw = wl.filter(ImageFilter.GaussianBlur(el.size * 0.12))
                tint = Image.new("RGBA", (W, H), self.accent + (0,))
                tint.putalpha(gw.getchannel("A").point(lambda v: min(255, int(v * 2.2))))
                base = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                base.alpha_composite(tint)
                base.alpha_composite(wl)
                wl = base
            if sc != 1:  # punch on the newest letter: scale whole word slightly around its centre
                bb = wl.getbbox()
                if bb:
                    crop = wl.crop(bb)
                    nw, nh = int(crop.width * (1 + (sc - 1) * 0.25)), int(crop.height * (1 + (sc - 1) * 0.25))
                    crop = crop.resize((nw, nh), Image.BICUBIC)
                    wl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                    wl.alpha_composite(crop, (max(0, (bb[0] + bb[2]) // 2 - nw // 2), max(0, (bb[1] + bb[3]) // 2 - nh // 2)))
            layer.alpha_composite(wl)
        # slow push-in
        z = 1 + el.push * (t / el.dur)
        if z > 1.001:
            cw, ch = W / z, H / z
            layer = layer.resize((W, H), Image.BICUBIC, box=((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))
        if el.out == "fade" and el.out_dur and t > el.out_start:
            a = 1 - clamp((t - el.out_start) / el.out_dur)
            layer.putalpha(layer.getchannel("A").point(lambda v: int(v * a)))
        return layer

    def _expand(self, m):
        """Quad of the glow canvas (keyboard quad grown by margin m in keyboard pixels)."""
        q = self.quad
        sx = (q[2][0] - q[3][0]) / self.KW
        sy = (q[3][1] - q[0][1]) / self.KH
        mx, my = m * sx, m * sy
        topscale = (q[1][0] - q[0][0]) / (q[2][0] - q[3][0])
        return [(q[0][0] - mx * topscale, q[0][1] - my), (q[1][0] + mx * topscale, q[1][1] - my),
                (q[2][0] + mx, q[2][1] + my), (q[3][0] - mx, q[3][1] + my)]



# ------------------------------------------------------------------ realistic Apple keyboard (top-down)
SF = "/System/Library/Fonts/SFNS.ttf"
MBP_ROWS = [  # (label, width_u, kind) ; kind: L letter, N number (two legends), M modifier, F function
    ([("esc", 1.5, "Ml")] + [(f"F{i}", 1, "F") for i in range(1, 13)] + [("", 1, "F")], 0.72),
    ([("`~", 1, "N"), ("1!", 1, "N"), ("2@", 1, "N"), ("3#", 1, "N"), ("4$", 1, "N"), ("5%", 1, "N"), ("6^", 1, "N"),
      ("7&", 1, "N"), ("8*", 1, "N"), ("9(", 1, "N"), ("0)", 1, "N"), ("-_", 1, "N"), ("=+", 1, "N"),
      ("delete", 1.5, "Mr")], 1),
    ([("tab", 1.5, "Ml")] + [(c, 1, "L") for c in "QWERTYUIOP"] + [("[{", 1, "N"), ("]}", 1, "N"), ("\\|", 1, "N")], 1),
    ([("caps lock", 1.8, "Ml")] + [(c, 1, "L") for c in "ASDFGHJKL"] + [(";:", 1, "N"), ("'\"", 1, "N"),
                                                                      ("return", 1.7, "Mr")], 1),
    ([("shift", 2.3, "Ml")] + [(c, 1, "L") for c in "ZXCVBNM"] + [(",<", 1, "N"), (".>", 1, "N"), ("/?", 1, "N"),
                                                                  ("shift", 2.2, "Mr")], 1),
    ([("fn", 1, "Ml"), ("control", 1, "Ml"), ("option", 1, "Ml"), ("command", 1.25, "Ml"), ("", 5.0, "S"),
      ("command", 1.25, "Mr"), ("option", 1, "Mr"), ("◀", 1, "A"), ("▲▼", 1, "A2"), ("▶", 1, "A")], 1),
]
MOD_SYM = {"control": "⌃", "option": "⌥", "command": "⌘", "shift": "⇧", "tab": "⇥", "esc": "", "fn": "",
           "caps lock": "", "delete": "", "return": ""}


class AppleKeyboard(Style):
    """Top-down macro shot of a real-looking MacBook keyboard (black keys, white backlight). No on-screen text:
    the backlight is on, a scan wave switches it off, then a run of keys lights up one by one, each keycap
    showing the next letter of the word (any keys - the printed alphabet doesn't matter)."""
    default_push = 0.04
    default_out = "none"
    default_upper = True
    tail = 0.7

    def setup(self):
        el = self.el
        W, H = el.W, el.H
        self.word = " ".join(w.text for w in el.words).upper()
        n = len(self.word)
        u = float(el.opt("key_unit", min(190, W * 0.9 / (n + 0.6))))
        self.u = u
        self.light = rgb(el.opt("backlight", "#FFF8EE"))
        self.word_col = rgb(el.opt("accent", "#FFFFFF"))
        # -------- key geometry (world px)
        pad = u * 0.05
        mx, my = W, H * 0.9          # margins so the camera never sees past the deck
        self.ox, self.oy = mx, my
        keys, y = [], my
        for r, (row, h) in enumerate(MBP_ROWS):
            x = mx
            for label, wd, kind in row:
                box = (x + pad, y + pad, x + wd * u - pad, y + h * u - pad)
                if kind == "A2":   # stacked half-height up/down arrows
                    mid = y + h * u / 2
                    keys.append({"label": "▲", "kind": "A", "box": (box[0], box[1], box[2], mid - pad * 0.5), "row": r})
                    keys.append({"label": "▼", "kind": "A", "box": (box[0], mid + pad * 0.5, box[2], box[3]), "row": r})
                elif kind == "A" and r == 5:
                    keys.append({"label": label, "kind": "A", "box": (box[0], y + h * u * 0.5 + pad * 0.5, box[2], box[3]), "row": r})
                else:
                    keys.append({"label": label, "kind": kind, "box": box, "row": r})
                x += wd * u
            y += h * u
        self.keys = keys
        self.kb_box = (mx - u * 0.25, my - u * 0.25, mx + 14.5 * u + u * 0.25, y + u * 0.25)
        self.WW = int(mx * 2 + 14.5 * u)
        self.WH = int(y + H * 0.9)
        # -------- the run of keys that will spell the word
        row_i = int(el.opt("row", 3 if n <= 11 else 2))
        cands = [i for i, k in enumerate(keys) if k["row"] == row_i and abs((k["box"][2] - k["box"][0]) - (u - 2 * pad)) < 1]
        start = max(0, (len(cands) - n) // 2)
        run = cands[start:start + n]
        self.run = [(run[i], ch) for i, ch in enumerate(self.word) if i < len(run)]
        rb = [keys[i]["box"] for i in run]
        self.focus = ((rb[0][0] + rb[-1][2]) / 2, (rb[0][1] + rb[0][3]) / 2)
        self.word_keys = {i for i, ch in self.run if ch != " "}
        # -------- timeline
        self.lit_hold = float(el.opt("lit_hold", 0.8))
        self.sweep = float(el.opt("sweep_dur", 0.8))
        self.gap = float(el.opt("gap", 0.35))
        self.scan_t = float(el.opt("lead", 0.0)) + self.lit_hold
        t0 = self.scan_t + self.sweep + self.gap
        letters = [(i, ch) for i, ch in self.run if ch != " "]
        if el.opt("on_beats") and el.beats:
            per = (el.period or 0.5) * float(el.opt("beats_per_word", 1))
            first = next((b for b in el.beats if b >= t0 - 1e-3), t0)
            self.T = [first + j * per for j in range(len(letters))]
        else:
            cps = float(el.opt("cps", 5))
            self.T = [t0 + j / cps for j in range(len(letters))]
        self.letters = letters
        self.anim, self.mode = 0.15, "fade"
        self._build_static()

    # ---------------- static plates
    def _cap(self, k, legend=True):
        """One keycap, drawn 3x supersampled then downsampled for smooth, real edges."""
        u, SS = self.u, 3
        x0, y0, x1, y1 = k["box"]
        w, h = int(round(x1 - x0)), int(round(y1 - y0))
        im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        r = int(u * 0.13 * SS)
        # body with a soft top-lit gradient
        body = Image.new("RGBA", im.size, (0, 0, 0, 0))
        g = ImageDraw.Draw(body)
        for yy in range(im.size[1]):
            t = yy / max(1, im.size[1] - 1)
            c = int(38 - 16 * t)
            g.line([(0, yy), (im.size[0], yy)], fill=(c, c, c + 2, 255))
        m = Image.new("L", im.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, im.size[0] - 1, im.size[1] - 1], radius=r, fill=255)
        im.paste(body, (0, 0), m)
        # matte top surface (slightly inset) + top-edge highlight
        ins = int(u * 0.035 * SS)
        d.rounded_rectangle([ins, ins, im.size[0] - 1 - ins, im.size[1] - 1 - ins * 1.6], radius=max(1, r - ins),
                            fill=(27, 27, 30, 255))
        d.rounded_rectangle([ins, ins, im.size[0] - 1 - ins, im.size[1] - 1 - ins * 1.6], radius=max(1, r - ins),
                            outline=(52, 52, 56, 255), width=max(1, SS))
        im = im.resize((w, h), Image.LANCZOS)
        if legend:
            self._legend(ImageDraw.Draw(im), k, (x0, y0), (100, 100, 106, 255))
        return im

    def _legend(self, d, k, origin, col, override=None):
        u = self.u
        x0, y0, x1, y1 = k["box"]
        ox, oy = origin
        x0, y0, x1, y1 = x0 - ox, y0 - oy, x1 - ox, y1 - oy
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if override is not None:
            d.text((cx, cy), override, font=font_at(SF, u * 0.36), fill=col, anchor="mm")
            return
        lab, kind = k["label"], k["kind"]
        if kind == "L":
            d.text((cx, cy), lab, font=font_at(SF, u * 0.3), fill=col, anchor="mm")
        elif kind == "N":
            f = font_at(SF, u * 0.22)
            d.text((cx, cy - u * 0.15), lab[1], font=f, fill=col, anchor="mm")
            d.text((cx, cy + u * 0.15), lab[0], font=f, fill=col, anchor="mm")
        elif kind == "F":
            if lab:
                d.text((cx, y1 - u * 0.14), lab, font=font_at(SF, u * 0.13), fill=col, anchor="mm")
        elif kind == "A":
            d.text((cx, cy), lab, font=font_at(SF, u * 0.14), fill=col, anchor="mm")
        elif kind in ("Ml", "Mr"):
            f = font_at(SF, u * 0.15)
            sym = MOD_SYM.get(lab, "")
            if kind == "Ml":
                d.text((x0 + u * 0.12, y1 - u * 0.12), lab, font=f, fill=col, anchor="ls")
                if sym:
                    d.text((x1 - u * 0.12, y0 + u * 0.12), sym, font=font_at(SF, u * 0.17), fill=col, anchor="rt")
            else:
                d.text((x1 - u * 0.12, y1 - u * 0.12), lab, font=f, fill=col, anchor="rs")
                if sym:
                    d.text((x0 + u * 0.12, y0 + u * 0.12), sym, font=font_at(SF, u * 0.17), fill=col, anchor="lt")
            if lab == "caps lock":
                d.ellipse([x0 + u * 0.12, y0 + u * 0.12, x0 + u * 0.2, y0 + u * 0.2], fill=(70, 70, 74, 255))

    def _build_static(self):
        el, u = self.el, self.u
        WW, WH = self.WW, self.WH
        r = random.Random(el.seed)
        # space-grey aluminium deck: soft light falloff + fine grain + faint horizontal brushing
        deck = Image.new("RGB", (WW, WH))
        dd = ImageDraw.Draw(deck)
        cxw, cyw = self.focus
        for yy in range(0, WH, 2):
            t = abs(yy - cyw) / WH
            c = int(70 - 40 * t)
            dd.line([(0, yy), (WW, yy + 1)], fill=(c, c + 1, c + 4))
        noise = Image.effect_noise((WW, WH), 14).convert("RGB")
        deck = Image.blend(deck, noise, 0.05)
        br = Image.new("L", (WW, WH), 0)
        bd = ImageDraw.Draw(br)
        for _ in range(int(WH / 3)):
            yy = r.uniform(0, WH)
            bd.line([(0, yy), (WW, yy)], fill=r.randint(0, 30))
        br = br.filter(ImageFilter.GaussianBlur(2.0))
        deck = ImageChops_add(deck, Image.merge("RGB", (br, br, br)), 0.08)
        dd = ImageDraw.Draw(deck)
        # trackpad below the keyboard, hinge shadow above
        kb = self.kb_box
        tp_w = u * 8.2
        tp = ((kb[0] + kb[2]) / 2 - tp_w / 2, kb[3] + u * 0.55, (kb[0] + kb[2]) / 2 + tp_w / 2, kb[3] + u * 0.55 + u * 5)
        dd.rounded_rectangle(tp, radius=int(u * 0.25), fill=(64, 65, 69))
        dd.rounded_rectangle(tp, radius=int(u * 0.25), outline=(86, 87, 92), width=2)
        hinge = Image.new("L", (WW, WH), 0)
        ImageDraw.Draw(hinge).rectangle([0, 0, WW, kb[1] - u * 0.9], fill=255)
        hinge = hinge.filter(ImageFilter.GaussianBlur(u * 0.5))
        deck = Image.composite(Image.new("RGB", (WW, WH), (8, 8, 9)), deck, hinge)
        # speaker grilles either side of the keyboard
        dd = ImageDraw.Draw(deck)
        for side in (kb[0] - u * 1.1, kb[2] + u * 0.35):
            for gy in range(int(kb[1]), int(kb[3]), int(u * 0.11)):
                for gx in range(int(side), int(side + u * 0.75), int(u * 0.11)):
                    dd.ellipse([gx, gy, gx + u * 0.035, gy + u * 0.035], fill=(22, 22, 24))
        # black keyboard well
        well = Image.new("L", (WW, WH), 0)
        ImageDraw.Draw(well).rounded_rectangle(kb, radius=int(u * 0.2), fill=255)
        deck = Image.composite(Image.new("RGB", (WW, WH), (9, 9, 10)), deck, well)
        self.deck = deck
        # caps: plate A (all legends) and plate B (word keys blank, they get letters when they light)
        capsA = Image.new("RGBA", (WW, WH), (0, 0, 0, 0))
        capsB = Image.new("RGBA", (WW, WH), (0, 0, 0, 0))
        shadow = Image.new("L", (WW, WH), 0)
        sd = ImageDraw.Draw(shadow)
        self.blank = {}
        for i, k in enumerate(self.keys):
            x0, y0, x1, y1 = k["box"]
            sd.rounded_rectangle([x0, y0 + u * 0.03, x1, y1 + u * 0.05], radius=int(u * 0.13), fill=200)
            a = self._cap(k, True)
            capsA.alpha_composite(a, (int(round(x0)), int(round(y0))))
            if i in self.word_keys:
                b = self._cap(k, False)
                self.blank[i] = b
            else:
                capsB.alpha_composite(a, (int(round(x0)), int(round(y0))))
        shadow = shadow.filter(ImageFilter.GaussianBlur(u * 0.03))
        base = deck.convert("RGBA")
        sh = Image.new("RGBA", (WW, WH), (0, 0, 0, 0))
        sh.putalpha(shadow)
        base.alpha_composite(sh)
        self.plateA = base.copy()
        self.plateA.alpha_composite(capsA)
        self.plateB = base.copy()
        self.plateB.alpha_composite(capsB)
        self.plateA, self.plateB = self.plateA.convert("RGB"), self.plateB.convert("RGB")
        # where light can be seen leaking: the gaps (not on top of caps)
        capmask = capsA.getchannel("A")
        self.gap_mask = ImageChops.invert(capmask).point(lambda v: v)
        self.vignette = self._vignette()
        self.grain = [Image.effect_noise((el.W // 2, el.H // 2), 22).resize((el.W, el.H)) for _ in range(4)]

    def _vignette(self):
        el = self.el
        v = Image.new("L", (el.W // 4, el.H // 4), 0)
        ImageDraw.Draw(v).ellipse([-el.W * 0.1, -el.H * 0.02, el.W // 4 + el.W * 0.1, el.H // 4 + el.H * 0.02], fill=255)
        return v.filter(ImageFilter.GaussianBlur(el.W // 14)).resize((el.W, el.H), Image.BICUBIC)

    # ---------------- per-frame
    def intensities(self, t):
        """(intensity 0..1.5, colour, legend override) for each lit key."""
        out = {}
        u = self.u
        span = self.kb_box[2] - self.kb_box[0]
        for i, k in enumerate(self.keys):
            if t >= self.scan_t + self.sweep + 0.12:
                break
            kx = (k["box"][0] + k["box"][2]) / 2 - self.kb_box[0]
            off_at = self.scan_t + kx / span * self.sweep
            if t < off_at - 0.12:
                inten = 1.0 if t >= float(self.el.opt("lead", 0)) else 0
            elif t < off_at:
                inten = 1.0 + 0.6 * (1 - (off_at - t) / 0.12)      # scan band: flare just before going dark
            elif t < off_at + 0.1:
                inten = 1.6 * (1 - (t - off_at) / 0.1)
            else:
                inten = 0
            if inten > 0.01:
                out[i] = (inten, self.light, None)
        for j, (i, ch) in enumerate(self.letters):
            dt = t - self.T[j]
            if dt < 0:
                continue
            inten = 1.35 - 0.35 * clamp(dt / 0.25)
            if dt > 0.6:
                inten = 1.0 + 0.06 * math.sin((dt - 0.6) * 3)
            out[i] = (inten, self.word_col, ch)
        return out

    def render_full(self, t):
        el, u = self.el, self.u
        W, H = el.W, el.H
        z = 1 + el.push * (t / el.dur)
        drift = float(el.opt("drift", 0.25)) * u * (t / el.dur)
        fx, fy = self.focus[0] + drift, self.focus[1]
        cw, ch = W / z, H / z
        box = (int(fx - cw / 2), int(fy - ch / 2), int(fx - cw / 2) + int(cw), int(fy - ch / 2) + int(ch))
        after_scan = t >= self.scan_t + self.sweep * 0.5
        plate = self.plateB if after_scan else self.plateA
        frame = plate.crop(box).convert("RGBA")
        ox, oy = box[0], box[1]
        lit = self.intensities(t)
        d = ImageDraw.Draw(frame)
        # word keys after the scan: blank caps, pressed ones sink a touch
        if after_scan:
            pressed_at = {i: self.T[j] for j, (i, _) in enumerate(self.letters) if self.T[j] <= t}
            for i in self.word_keys:
                k = self.keys[i]
                cap = self.blank[i]
                x0, y0 = k["box"][0] - ox, k["box"][1] - oy
                dt = t - pressed_at[i] if i in pressed_at else None
                if dt is not None and dt < 0.14:
                    sc = 0.965 + 0.035 * (dt / 0.14) if dt > 0.05 else 0.965
                    cw2, ch2 = int(cap.width * sc), int(cap.height * sc)
                    d.rounded_rectangle([x0, y0, x0 + cap.width, y0 + cap.height], radius=int(u * 0.13), fill=(6, 6, 7, 255))
                    frame.alpha_composite(cap.resize((cw2, ch2), Image.LANCZOS),
                                          (int(x0 + (cap.width - cw2) / 2), int(y0 + (cap.height - ch2) / 2 + u * 0.01)))
                else:
                    frame.alpha_composite(cap, (int(round(x0)), int(round(y0))))
        # backlight: halo leaking through the gaps + glowing legends
        if lit:
            glow = Image.new("L", frame.size, 0)
            gd = ImageDraw.Draw(glow)
            legend = Image.new("RGBA", frame.size, (0, 0, 0, 0))
            ld = ImageDraw.Draw(legend)
            for i, (inten, col, ov) in lit.items():
                k = self.keys[i]
                x0, y0, x1, y1 = k["box"]
                if x1 < ox - u or x0 > ox + frame.width + u or y1 < oy - u or y0 > oy + frame.height + u:
                    continue
                e = u * 0.06
                gd.rounded_rectangle([x0 - ox - e, y0 - oy - e, x1 - ox + e, y1 - oy + e], radius=int(u * 0.16),
                                     fill=int(min(255, 150 * inten)))
                a = clamp(inten)
                lc = tuple(int(c * (0.35 + 0.65 * a) + 255 * 0.2 * a) for c in col)
                self._legend(ld, k, (ox, oy), (min(255, lc[0]), min(255, lc[1]), min(255, lc[2]), int(255 * a)), ov)
            halo = ImageChops.multiply(glow.filter(ImageFilter.GaussianBlur(u * 0.09)),
                                       self.gap_mask.crop(box))
            wide = ImageChops.multiply(glow.filter(ImageFilter.GaussianBlur(u * 0.35)), self.gap_mask.crop(box))
            halo = ImageChops.add(halo, wide.point(lambda v: v // 2))
            light = Image.merge("RGB", tuple(halo.point(lambda v, c=c: v * c // 255) for c in self.light))
            frame = Image.merge("RGBA", (*ImageChops.add(frame.convert("RGB"), light).split(), Image.new("L", frame.size, 255)))
            lg = legend.filter(ImageFilter.GaussianBlur(u * 0.035))
            frame.alpha_composite(lg)
            frame.alpha_composite(legend)
        frame = frame.convert("RGB")
        if frame.size != (W, H):
            frame = frame.resize((W, H), Image.BICUBIC)
        # macro depth of field: sharp on the word row, soft above/below
        small = frame.resize((W // 4, H // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(2.2)).resize((W, H), Image.BICUBIC)
        frame = Image.composite(frame, small, self._dof_mask())
        # vignette + grain
        frame = Image.composite(frame, Image.new("RGB", (W, H), (0, 0, 0)), self.vignette)
        gr = self.grain[int(t * el.fps) % len(self.grain)]
        frame = Image.blend(frame, Image.merge("RGB", (gr, gr, gr)), 0.035)
        if el.out == "fade" and el.out_dur and t > el.out_start:
            frame = Image.blend(frame, Image.new("RGB", (W, H), (0, 0, 0)), clamp((t - el.out_start) / el.out_dur))
        return frame.convert("RGBA")

    def _dof_mask(self):
        if getattr(self, "_dof", None) is None:
            el = self.el
            m = Image.new("L", (1, 256))
            depth = float(el.opt("focus_depth", 0.22))
            for i in range(256):
                y = i / 255
                dist = abs(y - 0.5)
                m.putpixel((0, i), int(255 * clamp(1 - (dist - depth) / 0.18)))
            self._dof = m.resize((el.W, el.H), Image.BICUBIC)
        return self._dof

    def reveal_end(self):
        return self.T[-1] + 0.25 if self.T else self.scan_t + self.sweep

    def events(self, on):
        if on == "scan":
            return [self.scan_t]
        if on == "off":
            return [self.scan_t + self.sweep * 0.9]
        if on in ("keys", "chars", "words", "in"):
            return list(self.T)
        return Style.events(self, on)

    def kick(self, t):
        return 0

    def frame(self, t):
        return [], None


def ImageChops_add(a, b, k):
    from PIL import ImageChops as IC
    return IC.add(a, b.point(lambda v: int(v * k)))



# ------------------------------------------------------------------ Aceternity keyboard (ui.aceternity.com/components/keyboard)
# Geometry in CSS px from the component source: key 24x24, radius 3.5, wrapper +1, gap 2, row pitch 27,
# chassis neutral-200 radius 12 pad 4, keys gray-100 with hairline + drop shadow + white inset top highlight.
ACE_ROWS = [
    [("esc", 40, "Ml")] + [(f"F{i}", 24, "F") for i in range(1, 13)] + [("touchid", 24, "T")],
    [(a + b, 24, "N") for a, b in zip("`1234567890-=", "~!@#$%^&*()—+")] + [("delete", 40, "Mr")],
    [("tab", 40, "Ml")] + [(c, 24, "L") for c in "QWERTYUIOP"] + [("[{", 24, "N"), ("]}", 24, "N"), ("\\|", 24, "N")],
    [("caps lock", 44.8, "Ml")] + [(c, 24, "L") for c in "ASDFGHJKL"] + [(";:", 24, "N"), ("'\"", 24, "N"),
                                                                       ("return", 45.6, "Mr")],
    [("shift", 58.4, "Ml")] + [(c, 24, "L") for c in "ZXCVBNM"] + [(",<", 24, "N"), (".>", 24, "N"), ("/?", 24, "N"),
                                                                   ("shift", 58.4, "Mr")],
    [("fn", 24, "B"), ("control", 24, "B"), ("option", 24, "B"), ("command", 32, "B"), ("", 131.2, "S"),
     ("command", 32, "B"), ("option", 24, "B"), ("arrows", 78.4, "AR")],
]
ACE_ICON = {1: "sun_s", 2: "sun_l", 3: "table", 4: "search", 5: "mic", 6: "moon", 7: "prev", 8: "play",
            9: "next", 10: "vol0", 11: "vol1", 12: "vol2"}


def draw_icon(d, name, cx, cy, sz, col, lw):
    """Small line icons approximating the Tabler set used by the component."""
    r = sz / 2
    if name in ("sun_s", "sun_l"):
        rr = r * (0.3 if name == "sun_s" else 0.36)
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=col, width=lw)
        L1, L2 = r * (0.55 if name == "sun_s" else 0.6), r * (0.8 if name == "sun_s" else 1.0)
        for k in range(8):
            a = k * math.pi / 4
            d.line([cx + math.cos(a) * L1, cy + math.sin(a) * L1, cx + math.cos(a) * L2, cy + math.sin(a) * L2],
                   fill=col, width=lw)
    elif name == "table":
        d.rounded_rectangle([cx - r * 0.8, cy - r * 0.7, cx + r * 0.8, cy + r * 0.7], radius=lw, outline=col, width=lw)
        d.line([cx - r * 0.8, cy - r * 0.2, cx + r * 0.8, cy - r * 0.2], fill=col, width=lw)
        d.line([cx - r * 0.25, cy - r * 0.2, cx - r * 0.25, cy + r * 0.7], fill=col, width=lw)
    elif name == "search":
        d.ellipse([cx - r * 0.7, cy - r * 0.7, cx + r * 0.25, cy + r * 0.25], outline=col, width=lw)
        d.line([cx + r * 0.15, cy + r * 0.15, cx + r * 0.75, cy + r * 0.75], fill=col, width=lw)
    elif name == "mic":
        d.rounded_rectangle([cx - r * 0.28, cy - r * 0.8, cx + r * 0.28, cy + r * 0.2], radius=int(r * 0.28),
                            outline=col, width=lw)
        d.arc([cx - r * 0.55, cy - r * 0.45, cx + r * 0.55, cy + r * 0.45], 0, 180, fill=col, width=lw)
        d.line([cx, cy + r * 0.45, cx, cy + r * 0.8], fill=col, width=lw)
    elif name == "moon":
        d.ellipse([cx - r * 0.7, cy - r * 0.7, cx + r * 0.7, cy + r * 0.7], outline=col, width=lw)
        d.ellipse([cx - r * 0.25, cy - r * 0.95, cx + r * 0.95, cy + r * 0.25], fill=(0, 0, 0, 0))
    elif name in ("prev", "play", "next"):
        def tri(x, flip):
            s_ = -1 if flip else 1
            d.polygon([(x - s_ * r * 0.35, cy - r * 0.45), (x - s_ * r * 0.35, cy + r * 0.45), (x + s_ * r * 0.3, cy)],
                      outline=col, fill=None, width=lw)
        if name == "prev":
            tri(cx - r * 0.25, True); tri(cx + r * 0.35, True)
        elif name == "next":
            tri(cx - r * 0.35, False); tri(cx + r * 0.25, False)
        else:
            tri(cx - r * 0.1, False); d.line([cx + r * 0.45, cy - r * 0.45, cx + r * 0.45, cy + r * 0.45], fill=col, width=lw)
    elif name.startswith("vol"):
        d.polygon([(cx - r * 0.75, cy - r * 0.25), (cx - r * 0.4, cy - r * 0.25), (cx - r * 0.05, cy - r * 0.6),
                   (cx - r * 0.05, cy + r * 0.6), (cx - r * 0.4, cy + r * 0.25), (cx - r * 0.75, cy + r * 0.25)],
                  outline=col, width=lw)
        waves = int(name[-1])
        for k in range(waves):
            rr = r * (0.35 + 0.3 * k)
            d.arc([cx - r * 0.05 - rr, cy - rr, cx - r * 0.05 + rr, cy + rr], -45, 45, fill=col, width=lw)
        if waves == 0:
            d.line([cx + r * 0.25, cy - r * 0.3, cx + r * 0.75, cy + r * 0.3], fill=col, width=lw)
            d.line([cx + r * 0.25, cy + r * 0.3, cx + r * 0.75, cy - r * 0.3], fill=col, width=lw)
    elif name == "world":
        d.ellipse([cx - r * 0.7, cy - r * 0.7, cx + r * 0.7, cy + r * 0.7], outline=col, width=lw)
        d.ellipse([cx - r * 0.3, cy - r * 0.7, cx + r * 0.3, cy + r * 0.7], outline=col, width=lw)
        d.line([cx - r * 0.7, cy, cx + r * 0.7, cy], fill=col, width=lw)
    elif name == "chev":
        d.line([cx - r * 0.45, cy + r * 0.2, cx, cy - r * 0.25, cx + r * 0.45, cy + r * 0.2], fill=col, width=lw)
    elif name == "option":
        d.line([cx - r * 0.75, cy - r * 0.55, cx - r * 0.25, cy - r * 0.55, cx + r * 0.3, cy + r * 0.55,
                cx + r * 0.75, cy + r * 0.55], fill=col, width=lw)
        d.line([cx + r * 0.15, cy - r * 0.55, cx + r * 0.75, cy - r * 0.55], fill=col, width=lw)
    elif name == "cmd":
        d.text((cx, cy), "⌘", font=font_at(SF, sz * 1.05), fill=col, anchor="mm")
    elif name.startswith("caret"):
        k = name[-1]
        pts = {"l": [(cx + r * 0.3, cy - r * 0.45), (cx + r * 0.3, cy + r * 0.45), (cx - r * 0.35, cy)],
               "r": [(cx - r * 0.3, cy - r * 0.45), (cx - r * 0.3, cy + r * 0.45), (cx + r * 0.35, cy)],
               "u": [(cx - r * 0.45, cy + r * 0.3), (cx + r * 0.45, cy + r * 0.3), (cx, cy - r * 0.35)],
               "d": [(cx - r * 0.45, cy - r * 0.3), (cx + r * 0.45, cy - r * 0.3), (cx, cy + r * 0.35)]}[k]
        d.polygon(pts, fill=col)


class AceternityKeyboard(AppleKeyboard):
    """The Aceternity UI keyboard (light keys), top-down, lit like a backlit keyboard in a dark room.
    Backlight on -> scan wave switches it off -> a run of keys lights up one by one spelling the word."""
    default_push = 0.035

    def setup(self):
        el = self.el
        W, H = el.W, el.H
        self.word = " ".join(w.text for w in el.words).upper()
        n = len(self.word)
        S = float(el.opt("css_px", min(8.0, W * 0.9 / ((n + 0.4) * 27))))   # px per CSS px
        self.S = S
        self.u = u = 24 * S
        self.light = rgb(el.opt("backlight", "#FFF6E8"))
        self.word_col = rgb(el.opt("accent", "#7DD3FC"))
        mx, my = W, H * 0.9
        cx0, cy0 = mx, my
        self.chassis = (cx0, cy0, cx0 + 400 * S, cy0 + (6 * 27 + 6) * S)
        keys = []
        for r, row in enumerate(ACE_ROWS):
            x = cx0 + 4 * S
            y = cy0 + (4 + 27 * r) * S
            for label, wcss, kind in row:
                bx = x + 0.5 * S
                by = y + 0.5 * S
                if kind == "AR":   # arrow cluster, right aligned: left, up/down stack, right
                    ax = x + (78.4 - 3 * 24 - 2 * 1) * S
                    keys.append({"label": "l", "kind": "AC", "box": (ax, by, ax + 24 * S, by + 24 * S), "row": r})
                    ax += 25 * S
                    keys.append({"label": "u", "kind": "AC", "box": (ax, by - 1 * S, ax + 24 * S, by + 11 * S), "row": r})
                    keys.append({"label": "d", "kind": "AC", "box": (ax, by + 13 * S, ax + 24 * S, by + 25 * S), "row": r})
                    ax += 25 * S
                    keys.append({"label": "r", "kind": "AC", "box": (ax, by, ax + 24 * S, by + 24 * S), "row": r})
                else:
                    keys.append({"label": label, "kind": kind, "box": (bx, by, bx + wcss * S, by + 24 * S), "row": r})
                x += (wcss + 1 + 2) * S
        self.keys = keys
        self.kb_box = self.chassis
        self.WW = int(mx * 2 + 400 * S)
        self.WH = int(self.chassis[3] + H * 0.9)
        row_i = int(el.opt("row", 3 if n <= 11 else 2))
        cands = [i for i, k in enumerate(keys) if k["row"] == row_i and abs((k["box"][2] - k["box"][0]) - u) < 1]
        start = max(0, (len(cands) - n) // 2)
        run = cands[start:start + n]
        self.run = [(run[i], ch) for i, ch in enumerate(self.word) if i < len(run)]
        rb = [keys[i]["box"] for i in run]
        self.focus = ((rb[0][0] + rb[-1][2]) / 2, (rb[0][1] + rb[0][3]) / 2)
        self.word_keys = {i for i, ch in self.run if ch != " "}
        self.lit_hold = float(el.opt("lit_hold", 0.8))
        self.sweep = float(el.opt("sweep_dur", 0.8))
        self.gap = float(el.opt("gap", 0.35))
        self.scan_t = float(el.opt("lead", 0.0)) + self.lit_hold
        t0 = self.scan_t + self.sweep + self.gap
        letters = [(i, ch) for i, ch in self.run if ch != " "]
        if el.opt("on_beats") and el.beats:
            per = (el.period or 0.5) * float(el.opt("beats_per_word", 1))
            first = next((b for b in el.beats if b >= t0 - 1e-3), t0)
            self.T = [first + j * per for j in range(len(letters))]
        else:
            self.T = [t0 + j / float(el.opt("cps", 5)) for j in range(len(letters))]
        self.letters = letters
        self.anim, self.mode = 0.15, "fade"
        self._build_static()

    # ---- drawing helpers
    def _radius(self, k):
        return 3.5 * self.S

    def _cap(self, k, legend=True, pressed=False):
        S, SS = self.S, 3
        x0, y0, x1, y1 = k["box"]
        w, h = int(round(x1 - x0)), int(round(y1 - y0))
        m = int(3 * S)            # room for the outer shadows
        W2, H2 = (w + 2 * m) * SS, (h + 2 * m) * SS
        im = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
        rr = int(self._radius(k) * SS)
        box = [m * SS, m * SS, (m + w) * SS - 1, (m + h) * SS - 1]
        # shadow 1: 0 0 1px rgba(0,0,0,.5)   shadow 2: 0 1px 1px rgba(0,0,0,.1)
        sh = Image.new("L", im.size, 0)
        ImageDraw.Draw(sh).rounded_rectangle(box, radius=rr, fill=128)
        sh = sh.filter(ImageFilter.GaussianBlur(1 * S * SS * 0.6))
        sh2 = Image.new("L", im.size, 0)
        ImageDraw.Draw(sh2).rounded_rectangle([box[0], box[1] + S * SS, box[2], box[3] + S * SS], radius=rr, fill=26)
        sh2 = sh2.filter(ImageFilter.GaussianBlur(1 * S * SS * 0.6))
        shadow = ImageChops.add(sh, sh2)
        black = Image.new("RGBA", im.size, (0, 0, 0, 0))
        black.putalpha(shadow)
        im.alpha_composite(black)
        d = ImageDraw.Draw(im)
        fill = (243, 244, 246, 255) if not pressed else (236, 237, 240, 255)
        d.rounded_rectangle(box, radius=rr, fill=fill)
        if not pressed:   # inset 0 1px 0 white: 1px white highlight along the top inner edge
            hl = Image.new("L", im.size, 0)
            hd = ImageDraw.Draw(hl)
            hd.rounded_rectangle(box, radius=rr, fill=255)
            hd.rounded_rectangle([box[0], box[1] + S * SS, box[2], box[3] + S * SS], radius=rr, fill=0)
            white = Image.new("RGBA", im.size, (255, 255, 255, 255))
            im.paste(white, (0, 0), hl)
        im = im.resize((W2 // SS, H2 // SS), Image.LANCZOS)
        if legend:
            self._legend(ImageDraw.Draw(im), k, (x0 - m, y0 - m), (64, 64, 64, 255))
        return im, m

    def _legend(self, d, k, origin, col, override=None):
        S = self.S
        x0, y0, x1, y1 = k["box"]
        ox, oy = origin
        x0, y0, x1, y1 = x0 - ox, y0 - oy, x1 - ox, y1 - oy
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        f5 = font_at(SF, 5 * S)
        lw = max(1, int(0.55 * S))
        if override is not None:
            d.text((cx, cy), override, font=font_at(SF, 11 * S), fill=col, anchor="mm")
            return
        lab, kind = k["label"], k["kind"]
        if kind == "L":
            d.text((cx, cy), lab, font=f5, fill=col, anchor="mm")
        elif kind == "N":
            d.text((cx, cy - 3.2 * S), lab[1], font=f5, fill=col, anchor="mm")
            d.text((cx, cy + 3.2 * S), lab[0], font=f5, fill=col, anchor="mm")
        elif kind == "F":
            i = int(lab[1:])
            draw_icon(d, ACE_ICON[i], cx, cy - 3.5 * S, 6 * S, col, lw)
            d.text((cx, cy + 5.5 * S), lab, font=f5, fill=col, anchor="mm")
        elif kind == "T":
            R = 8 * S
            d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=(212, 212, 212, 255))
            d.ellipse([cx - R + S, cy - R + S, cx + R - S, cy + R - S], fill=(245, 245, 245, 255))
        elif kind == "Ml":
            d.text((x0 + 4 * S, y1 - 2 * S), lab, font=f5, fill=col, anchor="ls")
        elif kind == "Mr":
            d.text((x1 - 4 * S, y1 - 2 * S), lab, font=f5, fill=col, anchor="rs")
        elif kind == "B":   # modifier row: icon/text top-left, label bottom-left
            top = {"fn": None, "control": "chev", "option": "option", "command": "cmd"}[lab]
            if lab == "fn":
                d.text((x0 + 4 * S, y0 + 4 * S), "fn", font=f5, fill=col, anchor="lt")
                draw_icon(d, "world", x0 + 7 * S, y1 - 7 * S, 6 * S, col, lw)
            else:
                draw_icon(d, top, x0 + 7 * S, y0 + 7 * S, 6 * S, col, lw)
                d.text((x0 + 4 * S, y1 - 4 * S), lab, font=f5, fill=col, anchor="ls")
        elif kind == "AC":
            draw_icon(d, "caret" + lab, cx, cy, 6 * S, col, lw)

    def _build_static(self):
        el, S = self.el, self.S
        WW, WH = self.WW, self.WH
        # dark desk with a soft pool of light, keyboard shadow on it
        desk = Image.new("RGB", (WW, WH), (14, 14, 16))
        spot = Image.new("L", (WW // 8, WH // 8), 0)
        fx, fy = self.focus
        ImageDraw.Draw(spot).ellipse([(fx - WW * 0.3) / 8, (fy - WH * 0.22) / 8, (fx + WW * 0.3) / 8, (fy + WH * 0.22) / 8], fill=90)
        spot = spot.filter(ImageFilter.GaussianBlur(40)).resize((WW, WH), Image.BICUBIC)
        desk = Image.composite(Image.new("RGB", (WW, WH), (44, 44, 48)), desk, spot)
        desk = Image.blend(desk, Image.effect_noise((WW, WH), 12).convert("RGB"), 0.04)
        base = desk.convert("RGBA")
        c = self.chassis
        shd = Image.new("L", (WW, WH), 0)
        ImageDraw.Draw(shd).rounded_rectangle([c[0], c[1] + 6 * S, c[2], c[3] + 10 * S], radius=int(12 * S), fill=170)
        shd = shd.filter(ImageFilter.GaussianBlur(10 * S))
        sh = Image.new("RGBA", (WW, WH), (0, 0, 0, 0))
        sh.putalpha(shd)
        base.alpha_composite(sh)
        # chassis: neutral-200, radius 12, 1px ring black/5 (drawn 2x for smooth corners)
        cw, ch = int(c[2] - c[0]), int(c[3] - c[1])
        cimg = Image.new("RGBA", (cw * 2, ch * 2), (0, 0, 0, 0))
        cd = ImageDraw.Draw(cimg)
        cd.rounded_rectangle([0, 0, cw * 2 - 1, ch * 2 - 1], radius=int(12 * S * 2), fill=(229, 229, 229, 255),
                             outline=(212, 212, 212, 255), width=int(2 * S))
        base.alpha_composite(cimg.resize((cw, ch), Image.LANCZOS), (int(c[0]), int(c[1])))
        capsA = Image.new("RGBA", (WW, WH), (0, 0, 0, 0))
        capsB = Image.new("RGBA", (WW, WH), (0, 0, 0, 0))
        self.blank, self.blank_p = {}, {}
        for i, k in enumerate(self.keys):
            a, m = self._cap(k, True)
            pos = (int(round(k["box"][0] - m)), int(round(k["box"][1] - m)))
            capsA.alpha_composite(a, pos)
            if i in self.word_keys:
                self.blank[i] = self._cap(k, False)
                self.blank_p[i] = self._cap(k, False, pressed=True)
            else:
                capsB.alpha_composite(a, pos)
        bright_A = base.copy(); bright_A.alpha_composite(capsA)
        bright_B = base.copy(); bright_B.alpha_composite(capsB)
        self.brightA, self.brightB = bright_A.convert("RGB"), bright_B.convert("RGB")
        # unlit look: dark room - the keyboard is a dim, cool grey shape
        amb = float(el.opt("ambient", 0.26))

        def dim(im):
            r_, g_, b_ = im.split()
            return Image.merge("RGB", (r_.point(lambda v: int(v * amb * 0.92)), g_.point(lambda v: int(v * amb * 0.96)),
                                       b_.point(lambda v: int(v * amb * 1.06))))
        self.darkA, self.darkB = dim(self.brightA), dim(self.brightB)

        def dim_rgba(im):
            return Image.merge("RGBA", (*dim(im.convert("RGB")).split(), im.getchannel("A")))
        self.blank_dim = {i: (dim_rgba(c), m) for i, (c, m) in self.blank.items()}
        self.blank_p_dim = {i: (dim_rgba(c), m) for i, (c, m) in self.blank_p.items()}
        self.keymask = capsA.getchannel("A").point(lambda v: 255 if v > 200 else 0)
        self.gap_mask = ImageChops.invert(self.keymask)
        self.vignette = self._vignette()
        self.grain = [Image.effect_noise((el.W // 2, el.H // 2), 22).resize((el.W, el.H)) for _ in range(4)]

    def render_full(self, t):
        el, u, S = self.el, self.u, self.S
        W, H = el.W, el.H
        z = 1 + el.push * (t / el.dur)
        drift = float(el.opt("drift", 0.2)) * u * (t / el.dur)
        fx, fy = self.focus[0] + drift, self.focus[1]
        cw, ch = W / z, H / z
        box = (int(fx - cw / 2), int(fy - ch / 2), int(fx - cw / 2) + int(cw), int(fy - ch / 2) + int(ch))
        after = t >= self.scan_t + self.sweep * 0.5
        bright = (self.brightB if after else self.brightA).crop(box).convert("RGBA")
        dark = (self.darkB if after else self.darkA).crop(box).convert("RGBA")
        lit = self.intensities(t)
        ox, oy = box[0], box[1]
        # word keys (blank caps) drawn into both plates; pressed ones shrink to 0.98
        if after:
            pressed_at = {i: self.T[j] for j, (i, _) in enumerate(self.letters) if self.T[j] <= t}
            for i in self.word_keys:
                k = self.keys[i]
                dt = t - pressed_at[i] if i in pressed_at else None
                down = dt is not None and dt < 0.12
                for plate, (src, srcp) in ((bright, (self.blank, self.blank_p)), (dark, (self.blank_dim, self.blank_p_dim))):
                    cap, m = srcp[i] if down else src[i]
                    if down:
                        cap = cap.resize((int(cap.width * 0.98), int(cap.height * 0.98)), Image.LANCZOS)
                    px = int(round((k["box"][0] + k["box"][2]) / 2 - ox - cap.width / 2))
                    py = int(round((k["box"][1] + k["box"][3]) / 2 - oy - cap.height / 2))
                    plate.alpha_composite(cap, (px, py))
        mask = Image.new("L", bright.size, 0)
        md = ImageDraw.Draw(mask)
        halo = Image.new("L", bright.size, 0)
        hd = ImageDraw.Draw(halo)
        legend = Image.new("RGBA", bright.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(legend)
        tint = Image.new("L", bright.size, 0)
        td = ImageDraw.Draw(tint)
        for i, (inten, col, ov) in lit.items():
            k = self.keys[i]
            x0, y0, x1, y1 = k["box"]
            if x1 < ox - u or x0 > ox + bright.width + u or y1 < oy - u or y0 > oy + bright.height + u:
                continue
            bx = [x0 - ox, y0 - oy, x1 - ox, y1 - oy]
            a = clamp(inten)
            if ov is None:   # backlight phase: cover the 3 css px gutters so lit neighbours merge (no dark corners)
                g2 = 2.2 * S
                md.rectangle([bx[0] - g2, bx[1] - g2, bx[2] + g2, bx[3] + g2], fill=int(255 * a))
            else:            # word keys: each cap glows on its own
                md.rounded_rectangle([bx[0] - S, bx[1] - S, bx[2] + S, bx[3] + S], radius=int(4 * S), fill=int(255 * a))
            e = 1.5 * S
            hk = 1.0 if ov is not None else float(el.opt("backlight_glow", 0.32))
            hd.rounded_rectangle([bx[0] - e, bx[1] - e, bx[2] + e, bx[3] + e], radius=int(5 * S),
                                 fill=int(min(255, 170 * inten * hk)))
            if ov is not None:
                td.rounded_rectangle(bx, radius=int(3.5 * S), fill=int(255 * a))
                self._legend(ld, k, (ox, oy), (40, 40, 44, int(255 * a)), ov)
        frame = Image.composite(bright, dark, mask.filter(ImageFilter.GaussianBlur(S * 0.8)).point(
            lambda v: int(v * float(el.opt("lit_level", 0.9)))))
        frame = frame.convert("RGB")
        # light spilling from under the lit keys into the gaps and onto the chassis
        gm = self.gap_mask.crop(box)
        near = ImageChops.multiply(halo.filter(ImageFilter.GaussianBlur(S * 1.6)), gm)
        wide = ImageChops.multiply(halo.filter(ImageFilter.GaussianBlur(S * 9)), gm).point(lambda v: v // 2)
        total = ImageChops.add(near, wide)
        for colmask, colour in ((total, self.light),):
            pass
        word_glow = None
        if any(ov is not None for _, _, ov in lit.values()):
            wmask = tint.filter(ImageFilter.GaussianBlur(S * 9)).point(lambda v: min(255, int(v * 0.9)))
            word_glow = Image.merge("RGB", tuple(wmask.point(lambda v, c=c: v * c // 255) for c in self.word_col))
            # the word keys' own light is the accent colour, the rest is the warm backlight
            total = ImageChops.subtract(total, wmask.point(lambda v: v // 2))
        light = Image.merge("RGB", tuple(total.point(lambda v, c=c: v * c // 255) for c in self.light))
        frame = ImageChops.add(frame, light)
        if word_glow is not None:
            frame = ImageChops.add(frame, word_glow)
            # a faint accent tint on the lit word caps themselves
            tt = Image.merge("RGB", tuple(tint.point(lambda v, c=c: int(v * (c - 255) * 0.12 / 255) + 0) for c in (255, 255, 255)))
            frame = ImageChops.subtract(frame, Image.merge("RGB", tuple(
                tint.point(lambda v, c=c: int(v * (255 - c) * 0.18 / 255)) for c in self.word_col)))
        frame = frame.convert("RGBA")
        frame.alpha_composite(legend.filter(ImageFilter.GaussianBlur(S * 0.25)))
        frame.alpha_composite(legend)
        frame = frame.convert("RGB")
        if frame.size != (W, H):
            frame = frame.resize((W, H), Image.BICUBIC)
        small = frame.resize((W // 4, H // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(2.0)).resize((W, H), Image.BICUBIC)
        frame = Image.composite(frame, small, self._dof_mask())
        frame = Image.composite(frame, Image.new("RGB", (W, H), (0, 0, 0)), self.vignette)
        gr = self.grain[int(t * el.fps) % len(self.grain)]
        frame = Image.blend(frame, Image.merge("RGB", (gr, gr, gr)), 0.03)
        if el.out == "fade" and el.out_dur and t > el.out_start:
            frame = Image.blend(frame, Image.new("RGB", (W, H), (0, 0, 0)), clamp((t - el.out_start) / el.out_dur))
        return frame.convert("RGBA")



# ------------------------------------------------------------------ MacBook top-down, legends only (matches the reference)
class MacbookKeyboard(AppleKeyboard):
    """Reference-matched: a whole MacBook seen from above in a dim room (warm light left, purple right, dock on the
    screen edge). Only the key legends glow; they switch off at random until the keyboard is black, then the word
    appears letter by letter as white legends on neighbouring keys of the QWERTY row."""
    default_push = 0.0
    tail = 0.5

    def setup(self):
        el = self.el
        W, H = el.W, el.H
        self.word = " ".join(w.text for w in el.words).upper()
        zoom = float(el.opt("zoom", 1.0))
        u = float(el.opt("key_unit", W * 0.775 / 14.5 * zoom))
        self.u = u
        pad = u * 0.05
        mx, my = W * 1.5, H * 1.2
        keys, y = [], my
        for r, (row, h) in enumerate(MBP_ROWS):
            x = mx
            for label, wd, kind in row:
                box = (x + pad, y + pad, x + wd * u - pad, y + h * u - pad)
                if kind == "A2":
                    mid = y + h * u / 2
                    keys.append({"label": "▲", "kind": "A", "box": (box[0], box[1], box[2], mid - pad * 0.5), "row": r})
                    keys.append({"label": "▼", "kind": "A", "box": (box[0], mid + pad * 0.5, box[2], box[3]), "row": r})
                elif kind == "A" and r == 5:
                    keys.append({"label": label, "kind": "A", "box": (box[0], y + h * u * 0.5 + pad * 0.5, box[2], box[3]), "row": r})
                elif kind == "F" and not label:
                    keys.append({"label": "", "kind": "TID", "box": box, "row": r})
                else:
                    keys.append({"label": label, "kind": kind, "box": box, "row": r})
                x += wd * u
            y += h * u
        self.keys = keys
        self.kb_box = (mx - u * 0.22, my - u * 0.22, mx + 14.5 * u + u * 0.22, y + u * 0.22)
        kb = self.kb_box
        bw = (kb[2] - kb[0]) * 1.25
        bcx = (kb[0] + kb[2]) / 2
        self.body = (bcx - bw / 2, kb[1] - u * 1.25, bcx + bw / 2, kb[3] + u * 6.2)
        self.WW, self.WH = int(mx * 2 + 14.5 * u), int(self.body[3] + H)
        n = len(self.word)
        row_i = int(el.opt("row", 2))
        cands = [i for i, k in enumerate(keys) if k["row"] == row_i and abs((k["box"][2] - k["box"][0]) - (u - 2 * pad)) < 1]
        start = int(el.opt("start_key", max(0, (len(cands) - n) // 2)))
        run = cands[start:start + n]
        self.run = [(run[i], ch) for i, ch in enumerate(self.word) if i < len(run)]
        self.word_keys = {i for i, ch in self.run if ch != " "}
        self.focus = ((kb[0] + kb[2]) / 2, (kb[1] + kb[3]) / 2 + float(el.opt("frame_offset", 0.0)) * u)
        # timeline (reference: lit ~0.4 s, random switch-off ~0.55 s, ~0.1 s per letter)
        self.lit_hold = float(el.opt("lit_hold", 0.5))
        self.sweep = float(el.opt("off_dur", el.opt("sweep_dur", 0.55)))
        self.gap = float(el.opt("gap", 0.12))
        self.scan_t = float(el.opt("lead", 0.0)) + self.lit_hold
        rnd = random.Random(el.seed + 11)
        self.off_at = [self.scan_t + rnd.random() ** 0.8 * self.sweep for _ in keys]
        t0 = self.scan_t + self.sweep + self.gap
        letters = [(i, ch) for i, ch in self.run if ch != " "]
        if el.opt("on_beats") and el.beats:
            per = (el.period or 0.5) * float(el.opt("beats_per_word", 1))
            first = next((b for b in el.beats if b >= t0 - 1e-3), t0)
            self.T = [first + j * per for j in range(len(letters))]
        else:
            self.T = [t0 + j / float(el.opt("cps", 9)) for j in range(len(letters))]
        self.letters = letters
        self.anim, self.mode = 0.05, "fade"
        self._build_static()

    def _legend(self, d, k, origin, col, override=None):
        if k["kind"] == "F" and k["label"] and override is None:
            u = self.u
            x0, y0, x1, y1 = k["box"]
            ox, oy = origin
            cx = (x0 + x1) / 2 - ox
            icon = ACE_ICON.get(int(k["label"][1:]))
            draw_icon(d, icon, cx, y0 - oy + (y1 - y0) * 0.38, u * 0.2, col, max(1, int(u * 0.025)))
            d.text((cx, y1 - oy - u * 0.1), k["label"], font=font_at(SF, u * 0.105), fill=col, anchor="mm")
            return
        if k["kind"] == "TID":
            return
        if k["kind"] in ("Ml", "Mr") and k["label"] in ("tab", "shift", "esc", "fn", "caps lock", "delete", "return"):
            k = dict(k, kind=k["kind"] + "_plain")
            u = self.u
            x0, y0, x1, y1 = k["box"]
            ox, oy = origin
            f = font_at(SF, u * 0.15)
            if k["kind"] == "Ml_plain":
                d.text((x0 - ox + u * 0.12, y1 - oy - u * 0.12), k["label"], font=f, fill=col, anchor="ls")
            else:
                d.text((x1 - ox - u * 0.12, y1 - oy - u * 0.12), k["label"], font=f, fill=col, anchor="rs")
            return
        AppleKeyboard._legend(self, d, k, origin, col, override)

    def _build_static(self):
        el, u = self.el, self.u
        WW, WH = self.WW, self.WH
        r = random.Random(el.seed)
        desk = Image.new("RGB", (WW, WH), (10, 9, 11))
        b = self.body
        # screen edge above the body (bottom bezel + dock reflection)
        dd = ImageDraw.Draw(desk)
        scr = (b[0] + u * 0.2, 0, b[2] - u * 0.2, b[1] + u * 0.05)
        sw, sh_ = int(scr[2] - scr[0]), int(scr[3] - scr[1])
        wall = Image.new("RGB", (max(1, sw // 8), max(1, sh_ // 8)), (8, 12, 18))
        wdr = ImageDraw.Draw(wall)
        for _ in range(9):   # soft wallpaper blobs (dim teal / blue / violet)
            cx_, cy_ = r.uniform(0, wall.width), r.uniform(wall.height * 0.4, wall.height)
            rad = r.uniform(wall.width * 0.1, wall.width * 0.3)
            c = r.choice([(20, 70, 90), (25, 45, 95), (55, 35, 85), (15, 60, 70)])
            wdr.ellipse([cx_ - rad, cy_ - rad, cx_ + rad, cy_ + rad], fill=c)
        wall = wall.filter(ImageFilter.GaussianBlur(wall.width * 0.06)).resize((sw, sh_), Image.BICUBIC)
        fade = Image.new("L", (1, 256))
        for i_ in range(256):
            fade.putpixel((0, i_), int(255 * (i_ / 255) ** 2.2))
        desk.paste(wall, (int(scr[0]), int(scr[1])), fade.resize((sw, sh_)))
        dd = ImageDraw.Draw(desk)
        bezel_h = u * 0.55
        dd.rectangle([scr[0], scr[3] - bezel_h, scr[2], scr[3]], fill=(4, 4, 5))
        dock_h = u * 0.62
        dk_w = u * 15.5
        dcx = (scr[0] + scr[2]) / 2
        dock = [dcx - dk_w / 2, scr[3] - bezel_h - dock_h - u * 0.08, dcx + dk_w / 2, scr[3] - bezel_h - u * 0.08]
        glass = desk.crop(tuple(int(v) for v in dock))
        glass = Image.blend(glass, Image.new("RGB", glass.size, (60, 64, 72)), 0.35)
        gm = Image.new("L", glass.size, 0)
        ImageDraw.Draw(gm).rounded_rectangle([0, 0, glass.size[0] - 1, glass.size[1] - 1], radius=int(u * 0.18), fill=255)
        desk.paste(glass, (int(dock[0]), int(dock[1])), gm)
        dd = ImageDraw.Draw(desk)
        cols = [(40, 140, 255), (255, 70, 80), (60, 200, 100), (255, 200, 40), (170, 100, 255), (235, 235, 240),
                (40, 190, 230), (255, 140, 40), (110, 120, 140), (230, 60, 150), (30, 120, 220), (50, 180, 90)]
        isz = u * 0.44
        dx = dock[0] + u * 0.12
        k_ = 0
        while dx + isz < dock[2] - u * 0.1:
            c = tuple(int(v * 0.8) for v in cols[r.randrange(len(cols))])
            iy = dock[1] + (dock_h - isz) / 2
            dd.rounded_rectangle([dx, iy, dx + isz, iy + isz], radius=int(isz * 0.24), fill=c)
            dd.rounded_rectangle([dx + isz * 0.12, iy + isz * 0.1, dx + isz * 0.88, iy + isz * 0.3],
                                 radius=int(isz * 0.1), fill=tuple(min(255, int(v * 1.25 + 20)) for v in c))
            dx += isz + u * 0.1 + (u * 0.22 if k_ in (20, 25) else 0)
            k_ += 1
        # aluminium body with the room's light: warm on the left, purple on the right
        bw, bh = int(b[2] - b[0]), int(b[3] - b[1])
        body = Image.new("RGB", (bw, bh))
        bd = ImageDraw.Draw(body)
        warm, cool = rgb(el.opt("light_left", "#7C6462")), rgb(el.opt("light_right", "#57547E"))
        for xx in range(bw):
            t = xx / max(1, bw - 1)
            t = t * t * (3 - 2 * t)
            bd.line([(xx, 0), (xx, bh)], fill=tuple(int(warm[i] + (cool[i] - warm[i]) * t) for i in range(3)))
        shade = Image.new("L", (bw, bh), 0)
        sd = ImageDraw.Draw(shade)
        for yy in range(bh):
            sd.line([(0, yy), (bw, yy)], fill=int(150 * (yy / bh) ** 1.3))
        body = Image.composite(Image.new("RGB", (bw, bh), (20, 18, 24)), body, shade)
        body = Image.blend(body, Image.effect_noise((bw, bh), 30).convert("RGB"), 0.04)
        # brighter strip along the hinge edge, where the screen's light falls
        hl = Image.new("L", (bw, bh), 0)
        ImageDraw.Draw(hl).rectangle([0, 0, bw, u * 0.55], fill=60)
        hl = hl.filter(ImageFilter.GaussianBlur(u * 0.3))
        body = Image.composite(Image.new("RGB", (bw, bh), (150, 140, 160)), body, hl)
        bm = Image.new("L", (bw * 2, bh * 2), 0)
        ImageDraw.Draw(bm).rounded_rectangle([0, 0, bw * 2 - 1, bh * 2 - 1], radius=int(u * 0.9 * 2), fill=255)
        bm = bm.resize((bw, bh), Image.LANCZOS)
        # hinge notches at the top corners
        nd = ImageDraw.Draw(bm)
        for nx in (u * 1.6, bw - u * 1.6 - u * 1.3):
            nd.rectangle([nx, 0, nx + u * 1.3, u * 0.12], fill=0)
        desk.paste(body, (int(b[0]), int(b[1])), bm)
        # trackpad
        kb = self.kb_box
        tw, th = u * 7.4, u * 4.6
        tcx = (kb[0] + kb[2]) / 2
        tp = [tcx - tw / 2, kb[3] + u * 0.55, tcx + tw / 2, kb[3] + u * 0.55 + th]
        tpl = desk.crop(tuple(int(v) for v in tp))
        tpl = Image.blend(tpl, Image.new("RGB", tpl.size, (30, 28, 34)), 0.35)
        tm = Image.new("L", tpl.size, 0)
        ImageDraw.Draw(tm).rounded_rectangle([0, 0, tpl.size[0] - 1, tpl.size[1] - 1], radius=int(u * 0.3), fill=255)
        desk.paste(tpl, (int(tp[0]), int(tp[1])), tm)
        # keyboard well + near-black keys with barely-visible edges
        plate = desk.convert("RGBA")
        wl = Image.new("RGBA", plate.size, (0, 0, 0, 0))
        wd = ImageDraw.Draw(wl)
        wd.rounded_rectangle(kb, radius=int(u * 0.22), fill=(5, 5, 6, 255))
        for k in self.keys:
            x0, y0, x1, y1 = k["box"]
            wd.rounded_rectangle([x0, y0, x1, y1], radius=int(u * 0.12), fill=(7, 7, 8, 255),
                                 outline=(12, 12, 13, 255), width=max(1, int(u * 0.02)))
        plate.alpha_composite(wl)
        self.plateA = self.plateB = plate.convert("RGB")
        self.vignette = self._vignette()
        self.grain = [Image.effect_noise((el.W // 2, el.H // 2), 26).resize((el.W, el.H)) for _ in range(4)]

    def intensities(self, t):
        out = {}
        lead = float(self.el.opt("lead", 0))
        for i, k in enumerate(self.keys):
            if t < lead:
                break
            off = self.off_at[i]
            if t < off:
                out[i] = (1.0, (238, 238, 242), None)
            elif t < off + 0.05:
                out[i] = (1 - (t - off) / 0.05, (238, 238, 242), None)
        for j, (i, ch) in enumerate(self.letters):
            dt = t - self.T[j]
            if dt >= 0:
                out[i] = (clamp(dt / 0.04), (245, 245, 248), ch)
        return out

    def render_full(self, t):
        el, u = self.el, self.u
        W, H = el.W, el.H
        z = 1 + el.push * (t / el.dur)
        fx, fy = self.focus
        cw, ch = W / z, H / z
        box = (int(fx - cw / 2), int(fy - ch / 2), int(fx - cw / 2) + int(cw), int(fy - ch / 2) + int(ch))
        frame = self.plateA.crop(box).convert("RGBA")
        ox, oy = box[0], box[1]
        legend = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(legend)
        for i, (inten, col, ov) in self.intensities(t).items():
            a = clamp(inten)
            if a <= 0.01:
                continue
            k = self.keys[i]
            if ov is not None:
                f = font_at(SF, u * float(el.opt("letter_size", 0.27)))
                x0, y0, x1, y1 = k["box"]
                ld.text(((x0 + x1) / 2 - ox, (y0 + y1) / 2 - oy), ov, font=f, fill=col + (int(255 * a),), anchor="mm")
            else:
                self._legend(ld, k, (ox, oy), col + (int(255 * a),))
        frame.alpha_composite(legend.filter(ImageFilter.GaussianBlur(u * 0.04)).point(lambda v: v) if False else
                              _soften(legend, u))
        frame.alpha_composite(legend)
        frame = frame.convert("RGB")
        if frame.size != (W, H):
            frame = frame.resize((W, H), Image.BICUBIC)
        frame = Image.composite(frame, Image.new("RGB", (W, H), (0, 0, 0)), self.vignette)
        gr = self.grain[int(t * el.fps) % len(self.grain)]
        frame = Image.blend(frame, Image.merge("RGB", (gr, gr, gr)), 0.035)
        if el.out == "fade" and el.out_dur and t > el.out_start:
            frame = Image.blend(frame, Image.new("RGB", (W, H), (0, 0, 0)), clamp((t - el.out_start) / el.out_dur))
        return frame.convert("RGBA")

    def events(self, on):
        if on == "scan":
            return [self.scan_t]
        if on == "off":
            return [self.scan_t + self.sweep]
        return AppleKeyboard.events(self, on)


def _soften(legend, u):
    """Faint bloom around lit legends (camera softness, not a halo)."""
    g = legend.filter(ImageFilter.GaussianBlur(max(1, u * 0.05)))
    g.putalpha(g.getchannel("A").point(lambda v: int(v * 0.55)))
    return g



# ------------------------------------------------------------------ real MacBook photo plates (from the user's reference)
MB_ASSETS = os.path.join(os.path.dirname(HERE), "assets", "macbook")
MB_GEOM = {"well": (160, 168, 1098, 554), "u": 62.8, "letter_cy": 335, "letter_dx": -4, "cap_h": 17}


class MacbookPhoto(Style):
    """Uses REAL frames of a MacBook (top-down, dim room) taken from the user's reference video:
    plate A = keycaps visible + legends lit, plate B = black keyboard + legends glowing, plate C = fully dark.
    Sequence (reference timing): A -> B (keys go black) -> legends switch off at random (B->C per key)
    -> the word appears letter by letter as white legends on neighbouring QWERTY keys -> hold."""
    default_push = 0.0
    default_out = "none"
    default_upper = True
    tail = 0.4

    def setup(self):
        el = self.el
        self.word = " ".join(w.text for w in el.words).upper()
        d = el.opt("plates_dir", MB_ASSETS)
        self.A = Image.open(os.path.join(d, "keys_lit.png")).convert("RGB")
        self.B = Image.open(os.path.join(d, "legends_lit.png")).convert("RGB")
        self.C = Image.open(os.path.join(d, "dark.png")).convert("RGB")
        g = dict(MB_GEOM)
        u = g["u"]
        x0, y0 = g["well"][0] + 0.22 * u, g["well"][1] + 0.22 * u
        keys, y = [], y0
        for r, (row, h) in enumerate(MBP_ROWS):
            x = x0
            for label, wd, kind in row:
                keys.append({"label": label, "kind": kind, "row": r,
                             "box": (x + 0.04 * u, y + 0.04 * u, x + wd * u - 0.04 * u, y + h * u - 0.04 * u)})
                x += wd * u
            y += h * u
        self.keys, self.u = keys, u
        n = len(self.word)
        row_i = int(el.opt("row", 2))
        cands = [i for i, k in enumerate(keys) if k["row"] == row_i and k["kind"] in ("L", "N")]
        start = int(el.opt("start_key", max(0, (len(cands) - n) // 2)))
        run = cands[start:start + n]
        self.letters = []
        for j, ch in enumerate(self.word):
            if j < len(run) and ch != " ":
                b = keys[run[j]]["box"]
                cy = g["letter_cy"] if row_i == 2 else (b[1] + b[3]) / 2 + 8
                self.letters.append(((b[0] + b[2]) / 2 + g["letter_dx"], cy, ch))
        # timeline (reference: A ~0.35 s, B, random off ~0.65 s, gap, ~0.09 s per letter)
        lead = float(el.opt("lead", 0.0))
        self.t_b = lead + float(el.opt("keys_hold", 0.35))
        self.scan_t = self.t_b + float(el.opt("legend_hold", 0.08))
        self.sweep = float(el.opt("off_dur", 0.65))
        rnd = random.Random(el.seed + 5)
        self.off_at = [self.scan_t + rnd.random() ** 0.9 * self.sweep for _ in keys]
        t0 = self.scan_t + self.sweep + float(el.opt("gap", 0.2))
        if el.opt("on_beats") and el.beats:
            per = (el.period or 0.5) * float(el.opt("beats_per_word", 1))
            first = next((b for b in el.beats if b >= t0 - 1e-3), t0)
            self.T = [first + j * per for j in range(len(self.letters))]
        else:
            self.T = [t0 + j / float(el.opt("cps", 11)) for j in range(len(self.letters))]
        self.anim, self.mode = 0.05, "fade"
        # letter rendering to match the reference (SF regular, 17 px cap height, slightly soft)
        self.font = font_at(SF, g["cap_h"] / 0.705 * float(el.opt("letter_scale", 1.0)))
        self._compose_setup()

    def _compose_setup(self):
        el = self.el
        W, H = el.W, el.H
        pw, ph = self.A.size
        zoom = float(el.opt("zoom", 1.0))
        # foreground: the plate cropped around the laptop, scaled to the reel width
        cw = min(pw, int(1056 / zoom))
        ch = min(ph, int(cw * H / W))
        cx = float(el.opt("center_x", 629))
        cy = float(el.opt("center_y", 361))
        self.crop = (int(cx - cw / 2), int(max(0, cy - ch / 2)), int(cx - cw / 2) + cw, int(max(0, cy - ch / 2)) + ch)
        if self.crop[3] > ph:
            self.crop = (self.crop[0], ph - ch, self.crop[2], ph)
        self.fg_w = W
        self.fg_h = int(round(ch * W / cw))
        self.fg_y = (H - self.fg_h) // 2 + int(float(el.opt("frame_offset", 0)) * H)
        # background: continue the photo itself - its top edge (screen) stretched upward, its bottom edge
        # (palm rest / desk) stretched downward, blurred and darkening away from the shot
        fg0 = self.C.crop(self.crop).resize((self.fg_w, self.fg_h), Image.LANCZOS)
        bg = Image.new("RGB", (W, H), (0, 0, 0))
        strip = max(8, self.fg_h // 40)
        top_h, bot_h = self.fg_y + strip * 2, H - (self.fg_y + self.fg_h) + strip * 2
        if top_h > 0:
            top = fg0.crop((0, 0, W, strip)).resize((W, top_h), Image.BILINEAR).filter(ImageFilter.GaussianBlur(34))
            g = Image.new("L", (1, 256))
            for i in range(256):
                g.putpixel((0, i), int(255 * (i / 255) ** 1.8))
            bg.paste(Image.composite(top, Image.new("RGB", top.size, (0, 0, 0)), g.resize(top.size)), (0, 0))
        if bot_h > 0:
            bot = fg0.crop((0, self.fg_h - strip, W, self.fg_h)).resize((W, bot_h), Image.BILINEAR).filter(
                ImageFilter.GaussianBlur(34))
            g = Image.new("L", (1, 256))
            for i in range(256):
                g.putpixel((0, i), int(255 * (1 - i / 255) ** 1.6))
            bg.paste(Image.composite(bot, Image.new("RGB", bot.size, (0, 0, 0)), g.resize(bot.size)),
                     (0, self.fg_y + self.fg_h - strip * 2))
        self.bg = bg
        m = Image.new("L", (W, self.fg_h), 255)
        md = ImageDraw.Draw(m)
        fe = max(4, strip * 2)
        for i in range(fe):
            a = int(255 * (i / fe))
            md.line([(0, i), (W, i)], fill=a)
            md.line([(0, self.fg_h - 1 - i), (W, self.fg_h - 1 - i)], fill=a)
        self.fg_mask = m
        self.grain = [Image.effect_noise((W // 2, H // 2), 20).resize((W, H)) for _ in range(5)]
        # per-key masks are cheap rectangles; build them on the fly

    def reveal_end(self):
        return self.T[-1] + 0.15 if self.T else self.scan_t + self.sweep

    def events(self, on):
        if on in ("lights", "black"):
            return [self.t_b]
        if on == "scan":
            return [self.scan_t]
        if on == "off":
            return [self.scan_t + self.sweep]
        if on in ("keys", "chars", "words", "in"):
            return list(self.T)
        return Style.events(self, on)

    def kick(self, t):
        return 0

    def frame(self, t):
        return [], None

    def plate_at(self, t):
        if t < self.t_b:
            return self.A.copy()
        img = self.C.copy()
        mask = Image.new("L", img.size, 0)
        md = ImageDraw.Draw(mask)
        any_on = False
        for k, off in zip(self.keys, self.off_at):
            if t < off:
                md.rectangle(k["box"], fill=255)
                any_on = True
            elif t < off + 0.04:
                md.rectangle(k["box"], fill=int(255 * (1 - (t - off) / 0.04)))
                any_on = True
        if any_on:
            img = Image.composite(self.B, img, mask)
        # our word, drawn like the reference legends
        lay = None
        for (x, y, ch), tt in zip(self.letters, self.T):
            if t < tt:
                continue
            a = clamp((t - tt) / 0.035)
            if lay is None:
                lay = Image.new("RGBA", (img.width * 2, img.height * 2), (0, 0, 0, 0))
                ld = ImageDraw.Draw(lay)
                f2 = font_at(SF, self.font.size * 2)
            ld.text((x * 2, y * 2), ch, font=f2, fill=(250, 250, 252, int(255 * a)), anchor="mm")
        if lay is not None:
            lay = lay.resize(img.size, Image.LANCZOS)
            glow = lay.filter(ImageFilter.GaussianBlur(1.6))
            glow.putalpha(glow.getchannel("A").point(lambda v: int(v * 0.5)))
            base = img.convert("RGBA")
            base.alpha_composite(glow)
            base.alpha_composite(lay.filter(ImageFilter.GaussianBlur(0.35)))
            img = base.convert("RGB")
        return img

    def render_full(self, t):
        el = self.el
        W, H = el.W, el.H
        plate = self.plate_at(t)
        fg = plate.crop(self.crop).resize((self.fg_w, self.fg_h), Image.LANCZOS)
        frame = self.bg.copy()
        frame.paste(fg, (0, self.fg_y), self.fg_mask)
        # camera: slow push-in toward the word row, plus a small kick on every letter
        push = float(el.opt("push", 0.12))
        z = 1 + push * clamp(t / el.dur)   # constant creep: the shot never settles
        pu = float(el.opt("unit_punch", 0.025))
        past = [x for x in self.T if x <= t]
        if past and pu:
            z *= 1 + pu * math.exp(-(t - past[-1]) * 10)
        if z > 1.0005:
            sc = self.fg_w / (self.crop[2] - self.crop[0])
            fy = self.fg_y + (MB_GEOM["letter_cy"] - self.crop[1]) * sc
            fx = W / 2
            cw, ch = W / z, H / z
            x0 = min(max(0, fx - cw / 2), W - cw)
            y0 = min(max(0, fy - ch / 2), H - ch)
            frame = frame.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch))
        gr = self.grain[int(t * el.fps) % len(self.grain)]
        frame = Image.blend(frame, Image.merge("RGB", (gr, gr, gr)), 0.025)
        if el.out == "fade" and el.out_dur and t > el.out_start:
            frame = Image.blend(frame, Image.new("RGB", (W, H), (0, 0, 0)), clamp((t - el.out_start) / el.out_dur))
        return frame.convert("RGBA")



class Lockup(QuickWords):
    """Poster-style word-by-word text from the user's reference (text-on-photo.mp4): bold condensed caps snap in
    one word at a time; stacked lines; `*WORD*` = huge accent word with the small words locked to its edges
    ("THE / *BLOOD* / SIR"). Pair with "behind": true to tuck it behind the photo's subject."""
    default_style = "shadow"
    default_font = "/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf"
    default_upper = True
    default_size = 120
    default_wps = 3.6
    default_push = 0.0
    default_align = "left"
    default_tight = True
    default_out = "fade"

    def setup(self):
        el = self.el
        el.spec.setdefault("reflow", False)
        if not el.opt("accent"):
            el.accent = rgb("#D21E32")
            for w in el.words:
                if w.emph and el.emph_style in ("color", "underline"):
                    w.color = el.accent
        if any(w.emph for w in el.words):
            big = float(el.opt("emph_scale", 2.3))
            for w in el.words:
                if w.emph:
                    w.size = el.size * big
            if el.opt("align") is None and "/" in str(el.spec.get("text", "")):
                el.spec["align"] = "lockup"
        super().setup()

    def word_op(self, w, x, y, size, u, extra=None):
        ops = Style.word_op(self, w, x, y, size, u, extra)
        if w.emph:
            for op in ops:
                if op.get("kind", "text") == "text":
                    op["alpha"] = op.get("alpha", 1) * float(self.el.opt("emph_alpha", 0.93))
        return ops


STYLES = {"lockup": Lockup, "keyboard": MacbookPhoto, "macbook_photo": MacbookPhoto, "macbook": MacbookKeyboard, "aceternity_keyboard": AceternityKeyboard, "apple_keyboard": AppleKeyboard, "keyboard_rgb": Keyboard, "quick_words": QuickWords, "image_text": ImageText, "build": Build, "punch": Punch, "one_word": Punch, "captions": Captions, "stack": Stack,
          "camera_type": CameraType, "cinematic": Cinematic, "assemble": Assemble}

try:  # launch-ad effects (keynote, montage, badge, logo_morph, aura, pile)
    import ad_fx  # noqa: E402,F401
except Exception as _e:  # pragma: no cover
    sys.stderr.write(f"ad_fx not loaded: {_e}\n")


# ------------------------------------------------------------------ preview CLI
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--style", default="build", choices=sorted(STYLES))
    ap.add_argument("--text", required=True)
    ap.add_argument("--duration", type=float, default=4.0)
    ap.add_argument("--bg", default="#101014")
    ap.add_argument("--sfx")
    ap.add_argument("--on", default="words")
    ap.add_argument("--spec", default="{}", help="extra JSON fields for the element")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    import text_fx
    W, H, fps = 1080, 1920, 30
    spec = {"sentence": a.style, "text": a.text, **json.loads(a.spec)}
    if a.sfx:
        spec["sfx"] = {"file": a.sfx, "on": a.on}
    el = KEl(spec, W, H, fps, a.duration)
    work = os.path.splitext(a.out)[0]
    mov, bg = work + "_text.mov", work + "_bg.png"
    text_fx.render_overlay([el], W, H, fps, a.duration, mov)
    make_card.make_text_card(" ", bg, (W, H), a.bg, a.bg)
    cmd = ["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-loop", "1", "-t", str(a.duration), "-i", bg, "-i", mov]
    fc = "[0:v][1:v]overlay=0:0,format=yuv420p[v]"
    maps = ["-map", "[v]"]
    ev = el.sfx_events()
    if ev:
        cmd += ["-i", ev[0][1]]
        n = len(ev)
        fc += f";[2:a]asplit={n}" + "".join(f"[s{i}]" for i in range(n))
        for i, (t, _, vol, _) in enumerate(ev):
            fc += f";[s{i}]volume={vol},adelay={int(t * 1000)}:all=1[d{i}]"
        fc += ";" + "".join(f"[d{i}]" for i in range(n)) + \
            f"amix=inputs={n}:normalize=0,apad=whole_dur={a.duration},atrim=end={a.duration}[a]"
        maps += ["-map", "[a]"]
    subprocess.run(cmd + ["-filter_complex", fc] + maps + ["-t", str(a.duration), "-c:v", "libx264",
                                                           "-pix_fmt", "yuv420p", "-c:a", "aac", a.out], check=True)
    os.remove(mov)
    os.remove(bg)
    print(json.dumps({"output": a.out, "words": len(el.words), "reveal_end": round(el.S.reveal_end(), 2),
                      "sfx_hits": len(ev)}))


if __name__ == "__main__":
    main()
