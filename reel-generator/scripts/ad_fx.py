#!/usr/bin/env python3
"""Launch-ad effects (from the user's reference `Trending/references/good-ad.mp4`, a 'Sol' product ad).

Registered as kinetic styles, so they go in a scene's `texts` list with "effect": "<name>" (or "sentence"):

  keynote     minimal Apple-keynote title card: small white SF Semibold on black, words fade in, the line
              re-centres; `**word**` = bigger + Bold ("Until **now.**")
  montage     ONE big word held while photos cut underneath on the beat ("Light": torch -> candle -> bulb -> LED);
              several groups chain ("Light", "Maps", "Money" ...). A group can use a small bottom label instead.
  badge       app icon whose red notification badge ticks 6 -> 7 -> 15 -> 99 with a pop on every change
  logo_morph  a line appears ("Until **now.**"), then one letter (the "o") grows, flies to centre and turns
              into your logo; the rest of the line fades; optional wordmark
  aura        a soft iridescent light ring (pink / cyan / violet, slowly rotating) around a UI card / screenshot
              or a line of text - the 'AI is working' glow
  pile        icons (envelopes by default) fall from the top and stack into a pile with a little bounce

Missing assets are generated (a mail app icon, an envelope, a placeholder logo, a mock email card) so every
effect works out of the box; pass your own PNGs with "icon", "logo", "image", "images" / "groups".
"""
import colorsys
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter

import kinetic as K
from kinetic import Style, Build, clamp, lerp, e_out, e_in, e_inout, e_back, rgb, font_at

SF = "/System/Library/Fonts/SFNS.ttf"
SF_SEMI = SF + "#Semibold"
SF_BOLD = SF + "#Bold"


# ------------------------------------------------------------------ generated placeholder assets
def _vgrad(w, h, top, bot):
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(h):
        t = y / max(1, h - 1)
        d.line([(0, y), (w, y)], fill=tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)))
    return im


def gen_mail_icon(size=512):
    """iOS-style Mail icon (blue squircle + white envelope)."""
    S = size * 2
    body = _vgrad(S, S, (28, 150, 255), (90, 200, 250)).convert("RGBA")
    m = Image.new("L", (S, S), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * 0.225), fill=255)
    body.putalpha(m)
    d = ImageDraw.Draw(body)
    ew, eh = S * 0.62, S * 0.44
    x0, y0 = (S - ew) / 2, (S - eh) / 2
    d.rounded_rectangle([x0, y0, x0 + ew, y0 + eh], radius=int(S * 0.04), fill=(255, 255, 255, 255))
    lw = max(2, int(S * 0.028))
    blue = (60, 160, 245, 255)
    d.line([(x0 + S * 0.02, y0 + S * 0.03), (S / 2, y0 + eh * 0.55), (x0 + ew - S * 0.02, y0 + S * 0.03)], fill=blue,
           width=lw, joint="curve")
    return body.resize((size, size), Image.LANCZOS)


def gen_envelope(w=220):
    h = int(w * 0.68)
    S = 2
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    W2, H2 = w * S, h * S
    d.rounded_rectangle([2, 2, W2 - 3, H2 - 3], radius=int(W2 * 0.05), fill=(252, 252, 255, 255),
                        outline=(160, 175, 200, 255), width=max(2, int(W2 * 0.018)))
    lw = max(2, int(W2 * 0.016))
    c = (150, 165, 190, 255)
    d.line([(W2 * 0.04, H2 * 0.06), (W2 / 2, H2 * 0.58), (W2 * 0.96, H2 * 0.06)], fill=c, width=lw, joint="curve")
    d.line([(W2 * 0.04, H2 * 0.94), (W2 * 0.4, H2 * 0.48)], fill=c, width=lw)
    d.line([(W2 * 0.96, H2 * 0.94), (W2 * 0.6, H2 * 0.48)], fill=c, width=lw)
    return im.resize((w, h), Image.LANCZOS)


def gen_logo(size=512, seed=3):
    """Placeholder brand mark: a warm rosette of petals with a centre ring (stand-in until the user gives a logo)."""
    S = size * 2
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = S / 2
    n = 12
    for k in range(n):
        a = k * 2 * math.pi / n
        r = S * 0.26
        px, py = c + math.cos(a) * r, c + math.sin(a) * r
        hue = 0.03 + 0.06 * math.sin(a)
        col = tuple(int(v * 255) for v in colorsys.hsv_to_rgb(hue, 0.75, 1.0))
        pr = S * 0.13
        d.ellipse([px - pr, py - pr, px + pr, py + pr], outline=col + (255,), width=int(S * 0.035))
    d.ellipse([c - S * 0.12, c - S * 0.12, c + S * 0.12, c + S * 0.12], outline=(255, 110, 70, 255), width=int(S * 0.05))
    return im.resize((size, size), Image.LANCZOS)


def gen_card(w=760, title="Board update - Q3", status="Reply is ready"):
    """Mock email/assistant card (white, rounded, soft shadow) used when no screenshot is given."""
    h = int(w * 0.62)
    S = 2
    W2, H2 = w * S, h * S
    im = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, W2 - 1, H2 - 1], radius=int(W2 * 0.04), fill=(255, 255, 255, 255),
                        outline=(228, 230, 236, 255), width=3)
    f_t = font_at(SF_SEMI, W2 * 0.045)
    f_s = font_at(SF, W2 * 0.03)
    pad = W2 * 0.06
    d.ellipse([pad, pad, pad + W2 * 0.07, pad + W2 * 0.07], fill=(255, 140, 90, 255))
    d.text((pad + W2 * 0.1, pad + W2 * 0.035), title, font=f_t, fill=(20, 20, 24, 255), anchor="lm")
    y = pad + W2 * 0.13
    widths = [0.86, 0.78, 0.82, 0.6, 0.74]
    for wd in widths:
        d.rounded_rectangle([pad, y, pad + (W2 - 2 * pad) * wd, y + W2 * 0.022], radius=int(W2 * 0.011),
                            fill=(232, 234, 240, 255))
        y += W2 * 0.045
    cw = f_s.getlength(status) + W2 * 0.07
    cx0, cy0 = W2 - pad - cw, H2 - pad - W2 * 0.06
    d.rounded_rectangle([cx0, cy0, cx0 + cw, cy0 + W2 * 0.06], radius=int(W2 * 0.03), fill=(20, 20, 24, 255))
    d.text((cx0 + cw / 2, cy0 + W2 * 0.03), status, font=f_s, fill=(255, 255, 255, 255), anchor="mm")
    return im.resize((w, h), Image.LANCZOS)


def load_rgba(path):
    from PIL import ImageOps
    return ImageOps.exif_transpose(Image.open(path)).convert("RGBA")


def cover(im, W, H, zoom=1.0):
    im = im.convert("RGB")
    sc = max(W / im.width, H / im.height) * zoom
    im = im.resize((max(W, int(im.width * sc + 0.5)), max(H, int(im.height * sc + 0.5))), Image.LANCZOS)
    l, t = (im.width - W) // 2, (im.height - H) // 2
    return im.crop((l, t, l + W, t + H))


def text_tile(text, fpath, size, color, shadow=0.0, glow=None):
    f = font_at(fpath, size)
    pad = int(size * 0.35)
    w = int(f.getlength(text)) + 2 * pad
    asc, desc = f.getmetrics()
    h = asc + desc + 2 * pad
    im = Image.new("RGBA", (max(1, w), max(1, h)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if shadow:
        d.text((pad, pad + size * 0.04), text, font=f, fill=(0, 0, 0, int(255 * shadow)), anchor="la")
        im = im.filter(ImageFilter.GaussianBlur(size * 0.08))
        d = ImageDraw.Draw(im)
    d.text((pad, pad), text, font=f, fill=tuple(color) + (255,), anchor="la")
    return im, pad


def paste_center(dst, im, cx, cy, alpha=1.0, scale=1.0, rot=0.0):
    if scale != 1.0:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.LANCZOS)
    if rot:
        im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    if alpha < 0.999:
        im = im.copy()
        im.putalpha(im.getchannel("A").point(lambda v, a=alpha: int(v * a)))
    x, y = int(round(cx - im.width / 2)), int(round(cy - im.height / 2))
    sx, sy = max(0, -x), max(0, -y)
    if sx >= im.width or sy >= im.height or x >= dst.width or y >= dst.height:
        return
    if x + im.width > dst.width or y + im.height > dst.height:
        im = im.crop((0, 0, min(im.width, dst.width - x), min(im.height, dst.height - y)))
    dst.alpha_composite(im, (max(0, x), max(0, y)), (sx, sy))


class FullFrame(Style):
    """Base for effects that draw their own frame (render_full)."""
    allow_empty = True
    default_push = 0.0
    default_out = "none"
    tail = 0.3

    def fit_time(self):
        pass

    def kick(self, t):
        return 0

    def frame(self, t):
        return [], None

    def path(self, key):
        p = self.el.opt(key)
        return p if p and os.path.exists(str(p)) else None

    def ev(self, on, table):
        if on in table:
            return list(table[on])
        return Style.events(self, on)


# ------------------------------------------------------------------ keynote title card
class Keynote(Build):
    """Small white SF Semibold on black; words fade in; `**word**` = bigger Bold."""
    default_style = "plain"
    default_font = SF_SEMI
    default_size = 66
    default_wps = 2.6
    default_push = 0.0
    word_mode = "fade"
    anim = 0.32

    def setup(self):
        el = self.el
        for w in el.words:
            if w.emph:
                if not el.opt("emph_font"):
                    w.font = SF_BOLD
                if not el.opt("accent"):
                    w.color = el.color
                if w.emph == 2 and el.opt("emph_big") is None:
                    w.size = el.size * 1.45
        super().setup()
        self.shift = float(el.opt("shift_dur", 0.4))


# ------------------------------------------------------------------ montage
class Montage(FullFrame):
    """One big word held while images cut on the beat; groups chain."""

    def setup(self):
        el = self.el
        W, H = el.W, el.H
        groups = el.opt("groups") or [{"word": " ".join(w.text for w in el.words if w.text != "·"),
                                       "images": el.opt("images") or []}]
        if el.beats and el.period and el.opt("cut") is None:
            per = el.period * float(el.opt("beats_per_cut", 0.5))
        else:
            per = float(el.opt("cut", 0.35))
        self.per = per
        t = float(el.opt("lead", 0.0))
        self.cuts, self.group_start, self.imgs, self.words = [], [], [], []
        zoom = 1.0 + float(el.opt("push_cut", 0.04))
        for gi, g in enumerate(groups):
            self.group_start.append(t)
            ims = []
            look = g.get("grade", el.opt("grade"))
            for p in g.get("images", []):
                try:
                    im0 = cover(load_rgba(p), W, H, zoom)
                    if look:
                        from grade import apply_grade
                        im0 = apply_grade(im0, look, float(el.opt("grade_strength", 1.0)))
                    ims.append(im0)
                except Exception:
                    continue
            if not ims:
                ims = [Image.new("RGB", (W, H), (20, 20, 24))]
            gper = float(g.get("cut", per))
            for k, im in enumerate(ims):
                self.cuts.append((t, gi, len(self.imgs)))
                self.imgs.append(im)
                t += gper * float(g.get("hold_last", 1.6) if k == len(ims) - 1 else 1.0)
            self.words.append(g)
        self.end_t = t
        self.T = [c[0] for c in self.cuts]
        size = float(el.opt("size", W * 0.2))
        self.tiles = []
        for g in self.words:
            word = g.get("word", "")
            if not word:
                self.tiles.append(None)
                continue
            if g.get("label"):
                self.tiles.append(("label", text_tile(word, SF_SEMI, float(el.opt("label_size", W * 0.034)),
                                                      rgb(el.opt("label_color", "#F2D45C")), shadow=0.6)))
                continue
            s = size
            while font_at(SF_SEMI, s).getlength(word) > W * 0.9 and s > 40:
                s -= 4
            self.tiles.append(("word", text_tile(word, el.opt("font", SF_SEMI), s, rgb(el.opt("color", "#FFFFFF")),
                                                 shadow=float(el.opt("shadow", 0.55)))))
        self.wy = H * float(el.opt("word_position", 0.5))

    def reveal_end(self):
        return self.end_t

    def events(self, on):
        return self.ev(on, {"cuts": self.T, "words": self.T, "groups": self.group_start, "in": self.T})

    def render_full(self, t):
        el = self.el
        W, H = el.W, el.H
        cur = None
        for c in self.cuts:
            if c[0] <= t:
                cur = c
        if cur is None:
            return None
        t0, gi, ii = cur
        im = self.imgs[ii]
        # subtle push within each cut (the cover image has a few % of margin)
        p = clamp((t - t0) / max(0.05, self.per))
        z = 1 + float(el.opt("push_cut", 0.04)) * (1 - e_out(p))
        if z > 1.0005:
            cw, ch = W / z, H / z
            im = im.resize((W, H), Image.BICUBIC, box=((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))
        sh = float(el.opt("shake", 0))
        if sh:
            r = random.Random(int(t * el.fps))
            frame = im.transform(im.size, Image.AFFINE, (1, 0, r.uniform(-sh, sh), 0, 1, r.uniform(-sh, sh)), Image.BICUBIC)
            im = frame
        frame = im.convert("RGBA")
        tile = self.tiles[gi]
        if tile:
            kind, (img, pad) = tile
            if kind == "word":
                paste_center(frame, img, W / 2, self.wy)
            else:
                paste_center(frame, img, W / 2, H * float(el.opt("label_position", 0.86)))
        return frame


# ------------------------------------------------------------------ badge counter
class Badge(FullFrame):
    """App icon with a red badge counting up; each change pops (sfx on "counts")."""

    def setup(self):
        el = self.el
        W, H = el.W, el.H
        self.counts = [int(c) for c in (el.opt("counts") or [6, 7, 15, 99])]
        ip = self.path("icon")
        size = int(float(el.opt("icon_size", 0.34)) * W)
        icon = load_rgba(ip) if ip else gen_mail_icon(size)
        self.icon = icon.resize((size, size), Image.LANCZOS)
        sh = Image.new("RGBA", (size + 120, size + 120), (0, 0, 0, 0))
        sm = Image.new("L", sh.size, 0)
        ImageDraw.Draw(sm).rounded_rectangle([60, 75, 60 + size, 75 + size], radius=int(size * 0.22), fill=150)
        sh.putalpha(sm.filter(ImageFilter.GaussianBlur(size * 0.07)))
        self.shadow = sh
        lead = float(el.opt("lead", 0.0))
        self.t_icon = lead
        first = lead + float(el.opt("first_after", 0.35))
        if el.opt("on_beats") and el.beats:
            per = (el.period or 0.5) * float(el.opt("beats_per_count", 1))
            b0 = next((b for b in el.beats if b >= first - 1e-3), first)
            self.T = [b0 + i * per for i in range(len(self.counts))]
        else:
            step = float(el.opt("step", 0.45))
            self.T = [first + i * step for i in range(len(self.counts))]
        self.cy = H * float(el.opt("position", 0.45))
        self.size = size

    def reveal_end(self):
        return self.T[-1] + 0.2

    def events(self, on):
        return self.ev(on, {"counts": self.T, "in": self.T, "words": self.T, "start": [self.t_icon]})

    def _badge(self, n):
        txt = "99+" if n > 99 else str(n)
        d0 = self.size * 0.34
        f = font_at(SF_SEMI, d0 * 0.58)
        w = max(d0, f.getlength(txt) + d0 * 0.55)
        S = 3
        im = Image.new("RGBA", (int(w * S) + 8, int(d0 * S) + 8), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([4, 4, 4 + w * S, 4 + d0 * S], radius=int(d0 * S / 2), fill=(255, 59, 48, 255))
        d.text((4 + w * S / 2, 4 + d0 * S / 2), txt, font=font_at(SF_SEMI, d0 * 0.58 * S), fill=(255, 255, 255, 255),
               anchor="mm")
        return im.resize((im.width // S, im.height // S), Image.LANCZOS)

    def render_full(self, t):
        el = self.el
        if t < self.t_icon:
            return None
        W, H = el.W, el.H
        frame = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        u = clamp((t - self.t_icon) / 0.35)
        sc = 0.6 + 0.4 * e_back(u)
        k = sum(1 for x in self.T if x <= t) - 1
        bounce = 0.0
        if k >= 0:
            dt = t - self.T[k]
            bounce = 0.04 * math.sin(clamp(dt / 0.18) * math.pi)
        cx, cy = W / 2, self.cy
        paste_center(frame, self.shadow, cx, cy + self.size * 0.04, alpha=u, scale=sc)
        paste_center(frame, self.icon, cx, cy, alpha=clamp(u * 2), scale=sc * (1 + bounce))
        if k >= 0:
            dt = t - self.T[k]
            bs = 1 + 0.35 * (1 - e_out(clamp(dt / 0.16)))
            b = self._badge(self.counts[k])
            bx = cx + self.size * 0.5 * sc - self.size * 0.06
            by = cy - self.size * 0.5 * sc + self.size * 0.06
            paste_center(frame, b, bx, by, scale=bs)
        return frame


# ------------------------------------------------------------------ letter -> logo morph
class LogoMorph(FullFrame):
    """Line appears; one letter grows, travels to centre and becomes the logo; the rest fades."""
    default_size = 92

    def setup(self):
        el = self.el
        W, H = el.W, el.H
        for w in el.words:
            if w.font == K.DEFAULT_FONT or not el.opt("font"):
                w.font = SF_BOLD if w.emph else SF_SEMI
            if w.emph == 2 and el.opt("emph_big") is None:
                w.size = el.size * 1.45
            if not el.opt("accent"):
                w.color = el.color
        self.pos, _ = el.layout(el.words)
        self.T = el.unit_times(el.words)
        self.anim = 0.32
        # the letter that becomes the logo
        target = str(el.opt("morph_char", "o")).lower()
        cand = sorted(el.words, key=lambda w: (0 if w.emph else 1, -w.i))
        self.mw, self.mk = None, None
        for w in cand:
            k = w.text.lower().find(target)
            if k >= 0:
                self.mw, self.mk = w, k
                break
        if self.mw is None:
            self.mw, self.mk = el.words[-1], 0
        lp = self.path("logo")
        self.logo_px = int(float(el.opt("logo_size", 0.42)) * W)
        logo = load_rgba(lp) if lp else gen_logo(self.logo_px)
        r = self.logo_px / max(logo.width, logo.height)
        self.logo = logo.resize((max(1, int(logo.width * r)), max(1, int(logo.height * r))), Image.LANCZOS)
        self.hold = float(el.opt("hold", 0.6))
        self.md = float(el.opt("morph_dur", 0.9))
        self.t_m = self.T[-1] + self.anim + self.hold
        self.logo_cy = H * float(el.opt("logo_position", 0.46))
        self.wordmark = el.opt("wordmark")
        w = self.mw
        x, y, s = self.pos[w.i]
        f = font_at(w.font, s)
        pre = w.text[:self.mk]
        ch = w.text[self.mk]
        bb = f.getbbox(ch, anchor="la")
        lx = x + f.getlength(pre)
        self.letter = (lx + (bb[0] + bb[2]) / 2, y + (bb[1] + bb[3]) / 2, bb[3] - bb[1])
        self.parts = {"pre": pre, "ch": ch, "post": w.text[self.mk + 1:], "x": x, "y": y, "s": s, "f": f, "lx": lx}

    def reveal_end(self):
        return self.t_m + self.md

    def events(self, on):
        return self.ev(on, {"words": self.T, "in": self.T, "morph": [self.t_m], "logo": [self.t_m + self.md * 0.55],
                            "wordmark": [self.t_m + self.md + 0.2]})

    def _draw_text(self, d, text, font, x, y, col, a):
        if text and a > 0.01:
            d.text((x, y), text, font=font, fill=tuple(col) + (int(255 * a),), anchor="la")

    def render_full(self, t):
        el = self.el
        W, H = el.W, el.H
        frame = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(frame)
        p = clamp((t - self.t_m) / self.md) if t >= self.t_m else 0.0
        others = 1 - clamp(p / 0.35)
        for w in el.words:
            if self.T[w.i] > t:
                continue
            a = clamp((t - self.T[w.i]) / self.anim)
            x, y, s = self.pos[w.i]
            f = font_at(w.font, s)
            if w is self.mw:
                P = self.parts
                self._draw_text(d, P["pre"], f, x, y, w.color, a * others)
                self._draw_text(d, P["post"], f, P["lx"] + f.getlength(P["ch"]), y, w.color, a * others)
                if p <= 0:
                    self._draw_text(d, P["ch"], f, P["lx"], y, w.color, a)
            else:
                self._draw_text(d, w.text, f, x, y, w.color, a * others)
        if p > 0:
            lx, ly, lh = self.letter
            e = e_inout(p)
            cx, cy = lerp(lx, W / 2, e), lerp(ly, self.logo_cy, e)
            P = self.parts
            la = 1 - clamp((p - 0.3) / 0.3)
            if la > 0.01:
                tile, pad = text_tile(P["ch"], self.mw.font, P["s"], self.mw.color)
                sc = lerp(1.0, self.logo_px / max(1, lh) * 0.75, e)
                paste_center(frame, tile, cx, cy, alpha=la, scale=min(sc, 30))
            ga = clamp((p - 0.28) / 0.35)
            if ga > 0.01:
                sc = lerp(lh / self.logo_px, 1.0, e_out(clamp((p - 0.2) / 0.8)))
                rot = (1 - e_out(clamp((p - 0.2) / 0.8))) * float(el.opt("spin", 90))
                glow = self.logo.filter(ImageFilter.GaussianBlur(self.logo_px * 0.08))
                paste_center(frame, glow, cx, cy, alpha=ga * 0.55, scale=sc * 1.08, rot=rot)
                paste_center(frame, self.logo, cx, cy, alpha=ga, scale=sc, rot=rot)
        if self.wordmark and t > self.t_m + self.md:
            a = clamp((t - self.t_m - self.md - 0.15) / 0.4)
            tile, pad = text_tile(str(self.wordmark), SF_SEMI, el.size * 0.95, el.color)
            paste_center(frame, tile, W / 2, self.logo_cy + self.logo_px * 0.62 + el.size * 0.3 * (1 - a), alpha=a)
        return frame


# ------------------------------------------------------------------ aura glow ring
class Aura(FullFrame):
    """Soft iridescent ring (rotating hues) around a card / screenshot or a line of text."""

    def setup(self):
        el = self.el
        W, H = el.W, el.H
        self.bg = el.opt("bg", "#FFFFFF")
        ip = self.path("image")
        self.card = None
        if ip or el.opt("card", False):
            card = load_rgba(ip) if ip else gen_card(int(W * 0.7), el.opt("card_title", "Board update - Q3"),
                                                     el.opt("card_status", "Reply is ready"))
            cw = int(float(el.opt("card_width", 0.62)) * W)
            r = cw / card.width
            card = card.resize((cw, int(card.height * r)), Image.LANCZOS)
            m = Image.new("L", card.size, 0)
            ImageDraw.Draw(m).rounded_rectangle([0, 0, card.width - 1, card.height - 1], radius=int(cw * 0.035), fill=255)
            card.putalpha(Image.composite(card.getchannel("A"), m, m))
            sh = Image.new("RGBA", (card.width + 160, card.height + 160), (0, 0, 0, 0))
            sm = Image.new("L", sh.size, 0)
            ImageDraw.Draw(sm).rounded_rectangle([80, 100, 80 + card.width, 100 + card.height], radius=int(cw * 0.035), fill=90)
            sh.putalpha(sm.filter(ImageFilter.GaussianBlur(cw * 0.04)))
            self.card, self.card_shadow = card, sh
        txt = " ".join(w.text for w in el.words if w.text != "·")
        self.text = txt
        self.text_col = rgb(el.opt("color", "#111111" if str(self.bg).upper() in ("#FFFFFF", "#FFF") else "#FFFFFF"))
        self.R = float(el.opt("radius", 0.36)) * W
        self.cy = H * float(el.opt("position", 0.5))
        self.lead = float(el.opt("lead", 0.0))
        self.t_card = self.lead + float(el.opt("card_after", 0.35))
        self.T = [self.lead, self.t_card]
        self.colors = [rgb(c) for c in (el.opt("colors") or ["#FF7AD9", "#9D7BFF", "#5CE1FF", "#7DFFCF", "#FFB86B"])]

    def reveal_end(self):
        return self.t_card + 0.5

    def events(self, on):
        return self.ev(on, {"start": [self.lead], "card": [self.t_card], "in": [self.lead], "words": [self.t_card]})

    def _ring(self, t, a):
        """Pastel light ring. Colour and coverage are blurred separately (no grey fringes from transparent pixels)."""
        el = self.el
        W, H = el.W, el.H
        q = 4
        w, h = W // q, H // q
        base = rgb(self.bg) if self.bg not in (None, "none", "transparent") else (255, 255, 255)
        col = Image.new("RGB", (w, h), base)
        cov = Image.new("L", (w, h), 0)
        dc, dv = ImageDraw.Draw(col), ImageDraw.Draw(cov)
        grow = 0.82 + 0.18 * e_out(clamp((t - self.lead) / 0.7))
        R = self.R / q * grow * (1 + 0.025 * math.sin(t * 2.2))
        cx, cy = w / 2, self.cy / q
        n = 48
        rot = t * float(el.opt("spin", 0.35))
        band = R * 0.3
        for k in range(n):
            ang = k * 2 * math.pi / n + rot
            pos = (k / n + t * 0.05) % 1
            ci = pos * len(self.colors)
            c0, c1 = self.colors[int(ci) % len(self.colors)], self.colors[(int(ci) + 1) % len(self.colors)]
            f = ci - int(ci)
            c = tuple(int(c0[i] + (c1[i] - c0[i]) * f) for i in range(3))
            px, py = cx + math.cos(ang) * R, cy + math.sin(ang) * R
            dc.ellipse([px - band, py - band, px + band, py + band], fill=c)
            dv.ellipse([px - band, py - band, px + band, py + band], fill=255)
        rr = R * 0.72   # clean core
        dc.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=base)
        dv.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=0)
        col = col.filter(ImageFilter.GaussianBlur(band * 0.8))
        cov = cov.filter(ImageFilter.GaussianBlur(band * 0.8)).point(lambda v: int(v * float(el.opt("intensity", 0.95))))
        im = col.convert("RGBA")
        im.putalpha(cov)
        im = im.resize((W, H), Image.BICUBIC)
        if a < 0.999:
            im.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
        return im

    def render_full(self, t):
        el = self.el
        if t < self.lead:
            return None
        W, H = el.W, el.H
        bgc = self.bg
        frame = Image.new("RGBA", (W, H), (0, 0, 0, 0) if bgc in (None, "none", "transparent") else rgb(bgc) + (255,))
        a = clamp((t - self.lead) / 0.5)
        frame.alpha_composite(self._ring(t, a))
        u = clamp((t - self.t_card) / 0.45)
        if u > 0:
            if self.card is not None:
                sc = 0.96 + 0.04 * e_out(u)
                paste_center(frame, self.card_shadow, W / 2, self.cy + 10, alpha=u, scale=sc)
                paste_center(frame, self.card, W / 2, self.cy, alpha=u, scale=sc)
                if self.text:
                    tile, pad = text_tile(self.text, SF_SEMI, el.size * 0.7, self.text_col)
                    paste_center(frame, tile, W / 2, self.cy + self.card.height * 0.5 + el.size * 1.2, alpha=u)
            elif self.text:
                tile, pad = text_tile(self.text, SF_SEMI, float(el.opt("size", 64)), self.text_col)
                paste_center(frame, tile, W / 2, self.cy, alpha=u, scale=0.97 + 0.03 * e_out(u))
        return frame


# ------------------------------------------------------------------ falling pile
class Pile(FullFrame):
    """Icons fall in from the top and stack into a pile at the bottom."""

    def setup(self):
        el = self.el
        W, H = el.W, el.H
        ip = self.path("icon")
        iw = int(float(el.opt("icon_size", 0.2)) * W)
        icon = load_rgba(ip) if ip else gen_envelope(iw)
        r = iw / icon.width
        self.icon = icon.resize((iw, int(icon.height * r)), Image.LANCZOS)
        n = int(el.opt("count", 38))
        rnd = random.Random(el.seed + 17)
        lead = float(el.opt("lead", 0.0))
        span = float(el.opt("drop_dur", 2.2))
        floor = H * float(el.opt("floor", 1.0))
        colw = iw * 0.25
        ncol = int(W / colw) + 2
        heights = [floor] * ncol
        self.items = []
        fall = float(el.opt("fall", 0.5))
        for i in range(n):
            t0 = lead + span * (i / max(1, n - 1)) ** 0.85
            rot = rnd.uniform(-35, 35)
            tile = self.icon.rotate(rot, resample=Image.BICUBIC, expand=True)
            best = None
            for _ in range(4):   # prefer the lowest spot so the pile grows evenly
                xx = rnd.uniform(W * 0.02, W * 0.98)
                a0 = max(0, int((xx - tile.width * 0.4) / colw))
                a1 = min(ncol - 1, int((xx + tile.width * 0.4) / colw))
                tp = min(heights[a0:a1 + 1])
                if best is None or tp > best[0]:
                    best = (tp, xx, a0, a1)
            top, x, c0, c1 = best
            land = top - tile.height * 0.32
            for c in range(c0, c1 + 1):
                heights[c] = min(heights[c], land - tile.height * 0.12)
            self.items.append({"t0": t0, "x": x, "land": land, "tile": tile, "fall": fall * rnd.uniform(0.85, 1.15),
                               "y0": -tile.height - rnd.uniform(0, H * 0.15)})
        self.T = [it["t0"] + it["fall"] for it in self.items]

    def reveal_end(self):
        return max(self.T)

    def events(self, on):
        every = int(self.el.opt("sfx_every", 1))
        return self.ev(on, {"lands": self.T[::max(1, every)], "in": self.T[::max(1, every)],
                            "words": self.T[::max(1, every)], "start": [self.items[0]["t0"]]})

    def render_full(self, t):
        el = self.el
        W, H = el.W, el.H
        frame = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        any_ = False
        for it in self.items:
            dt = t - it["t0"]
            if dt < 0:
                continue
            any_ = True
            p = clamp(dt / it["fall"])
            y = lerp(it["y0"], it["land"], e_in(p) if p < 1 else 1)
            if p >= 1:   # tiny settle bounce
                b = dt - it["fall"]
                y = it["land"] - it["tile"].height * 0.06 * max(0, math.sin(min(1, b / 0.16) * math.pi)) * (1 if b < 0.16 else 0)
            paste_center(frame, it["tile"], it["x"], y + it["tile"].height / 2)
        return frame if any_ else None


# ------------------------------------------------------------------ sticker (logo / image pop-in)
class Sticker(FullFrame):
    """An image (logo, icon, product shot) that pops in with a soft glow; optional slow float."""

    def setup(self):
        el = self.el
        W, H = el.W, el.H
        ip = self.path("image") or self.path("logo") or self.path("icon")
        im = load_rgba(ip) if ip else gen_logo(400)
        size = int(float(el.opt("size", 0.22)) * W)
        r = size / max(im.width, im.height)
        self.im = im.resize((max(1, int(im.width * r)), max(1, int(im.height * r))), Image.LANCZOS)
        if el.opt("tint"):   # recolour a dark logo so it reads on dark backgrounds (keeps its shape / alpha)
            solid = Image.new("RGBA", self.im.size, rgb(el.opt("tint")) + (0,))
            solid.putalpha(self.im.getchannel("A"))
            self.im = solid
        gc = el.opt("glow_color")
        g = self.im.filter(ImageFilter.GaussianBlur(size * 0.12))
        if gc:
            col = Image.new("RGBA", g.size, rgb(gc) + (0,))
            col.putalpha(g.getchannel("A"))
            g = col
        self.glow = g
        self.t0 = float(el.opt("lead", 0.0))
        self.T = [self.t0]
        self.cx = W * float(el.opt("x", 0.5))
        self.cy = H * float(el.opt("position", 0.3))

    def reveal_end(self):
        return self.t0 + 0.4

    def events(self, on):
        return self.ev(on, {"start": [self.t0], "in": [self.t0], "words": [self.t0]})

    def render_full(self, t):
        el = self.el
        if t < self.t0:
            return None
        u = clamp((t - self.t0) / 0.35)
        sc = 0.55 + 0.45 * e_back(u)
        fl = float(el.opt("float", 6)) * math.sin((t - self.t0) * 2.0)
        frame = Image.new("RGBA", (el.W, el.H), (0, 0, 0, 0))
        paste_center(frame, self.glow, self.cx, self.cy + fl, alpha=u * float(el.opt("glow", 0.7)), scale=sc * 1.1)
        paste_center(frame, self.im, self.cx, self.cy + fl, alpha=clamp(u * 2), scale=sc)
        if el.out == "fade" and el.out_dur and t > el.out_start:
            frame.putalpha(frame.getchannel("A").point(lambda v, a=1 - clamp((t - el.out_start) / el.out_dur): int(v * a)))
        return frame


def register():
    K.STYLES.update({"keynote": Keynote, "montage": Montage, "badge": Badge, "logo_morph": LogoMorph,
                     "aura": Aura, "pile": Pile, "sticker": Sticker})


register()
