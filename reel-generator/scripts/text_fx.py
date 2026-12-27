#!/usr/bin/env python3
"""Animated text effects for reels: typewriter, word pop, scramble, letter drop, highlight, glow, glitch ...

Every text element is laid out glyph by glyph. Each frame, the element's effects change the
state of each glyph (alpha, offset, scale, rotation, colour, displayed character) and of the
whole block (offset, scale, blur, glow, RGB split). Effects stack, so
  {"in": ["typewriter"], "loop": ["glow", "wave"], "out": "typewriter_back"}
types the line out, keeps it glowing and waving, then deletes it.

Phases
  in    entrance; runs over `in_dur` from the element's start
  loop  emphasis; runs for the whole life of the element (gets seconds, not progress)
  out   exit; runs over the last `out_dur` seconds

Each effect also reports *events*, the moments its units appear (every char for typewriter,
every word for word_pop, the impact for slam ...). The renderer plays the element's `sfx` on those
events, so a key click lands on every typed character and a pop on every word.

Adding an effect on the fly: drop a .py file into scripts/custom_effects/ (or a folder listed in
the reel config's "text_effects_dirs") that does

    from text_fx import effect, ease
    @effect("my_effect", "in", unit="word", window=0.4, desc="what it looks like")
    def my_effect(G, S, el):
        for g in G:
            u = el.u(g)                # 0..1 progress of this glyph's unit
            g.alpha *= u
            g.dy += (1 - ease.out_cubic(u)) * 80

Preview without a reel:
  text_fx.py list
  text_fx.py preview --text "I almost quit." --in typewriter --loop glow --out /tmp/t.mp4 [--sfx key.mp3]
"""
import argparse
import colorsys
import glob
import importlib.util
import json
import math
import os
import random
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
if __name__ == "__main__":  # so custom effects doing `from text_fx import effect` register here
    sys.modules.setdefault("text_fx", sys.modules[__name__])
from PIL import Image, ImageChops, ImageDraw, ImageFilter  # noqa: E402

import make_card  # noqa: E402

FONTS = {  # short names usable as "font" on a text element
    "impact": "/System/Library/Fonts/Supplemental/Impact.ttf",
    "black": "/System/Library/Fonts/Supplemental/Arial Black.ttf",
    "arial_black": "/System/Library/Fonts/Supplemental/Arial Black.ttf",
    "bold": "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "rounded": "/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf",
    "condensed": "/System/Library/Fonts/Supplemental/Arial Narrow Bold.ttf",
    "typewriter": "/System/Library/Fonts/Supplemental/Courier New Bold.ttf",
    "courier": "/System/Library/Fonts/Supplemental/Courier New Bold.ttf",
    "american_typewriter": "/System/Library/Fonts/Supplemental/AmericanTypewriter.ttc",
    "serif": "/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
    "georgia": "/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
    "serif_italic": "/System/Library/Fonts/Supplemental/Georgia Bold Italic.ttf",
    "didot": "/System/Library/Fonts/Supplemental/Didot.ttc",
    "futura": "/System/Library/Fonts/Supplemental/Futura.ttc",
    "marker": "/System/Library/Fonts/Supplemental/Chalkduster.ttf",
    "hand": "/System/Library/Fonts/Supplemental/Bradley Hand Bold.ttf",
    "mono": "/System/Library/Fonts/Menlo.ttc",
}

SCRAMBLE_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789#$%&@*+=?!<>/"


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


class ease:  # noqa: N801  (namespace)
    @staticmethod
    def linear(t):
        return t

    @staticmethod
    def out_cubic(t):
        return 1 - (1 - t) ** 3

    @staticmethod
    def in_cubic(t):
        return t ** 3

    @staticmethod
    def in_out(t):
        return t * t * (3 - 2 * t)

    @staticmethod
    def out_back(t, s=1.9):
        t -= 1
        return 1 + (s + 1) * t ** 3 + s * t ** 2

    @staticmethod
    def out_elastic(t):
        if t <= 0 or t >= 1:
            return clamp(t)
        return 2 ** (-10 * t) * math.sin((t * 10 - 0.75) * (2 * math.pi) / 3) + 1

    @staticmethod
    def out_bounce(t):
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
    if isinstance(c, (tuple, list)):
        return tuple(int(v) for v in c[:3])
    return make_card.hex_rgb(c)


def lerp_color(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


# ------------------------------------------------------------------ effect registry
EFFECTS = {}


class Effect:
    def __init__(self, name, kind, fn, unit, window, desc, dur, events, reverse):
        self.name, self.kind, self.fn, self.unit = name, kind, fn, unit
        self.window, self.desc, self.dur, self.events, self.reverse = window, desc, dur, events, reverse


def effect(name, kind, unit="block", window=0.4, desc="", dur=None, events="units", aliases=(), reverse=False):
    """Register an effect.

    kind    in | loop | out
    unit    char | word | line | block  (what el.u(g) staggers over)
    window  fraction of the phase each unit's animation takes (0 = instant switch, like typewriter)
    dur     default phase length in s (None = 0.6 for in, 0.4 for out); a callable gets the element
    events  "units" (sfx on every unit start), "end" (once, when the phase finishes), "start", or "none"
    reverse stagger from the last unit to the first (deleting text, exits)
    """
    def deco(fn):
        e = Effect(name, kind, fn, unit, window, desc, dur, events, reverse)
        EFFECTS[name] = e
        for a in aliases:
            EFFECTS[a] = e
        return fn
    return deco


class Glyph:
    __slots__ = ("ch", "x", "y", "w", "ci", "wi", "li", "space", "wcx", "lcx", "cy",
                 "alpha", "dx", "dy", "scale", "rot", "color", "draw", "clip", "pivot")

    def reset(self, color):
        self.alpha, self.dx, self.dy, self.scale, self.rot = 1.0, 0.0, 0.0, 1.0, 0.0
        self.color, self.draw, self.clip, self.pivot = color, None, None, None


class El:
    """One text element: layout, timing and the per-frame context the effects read."""

    def __init__(self, spec, W, H, fps, scene_dur, beats=(), period=None, font=None, idx=0):
        self.spec, self.W, self.H, self.fps = spec, W, H, fps
        self.opts = dict(spec.get("options") or {})
        self.text = str(spec.get("text", ""))
        if spec.get("uppercase"):
            self.text = self.text.upper()
        self.start = float(spec.get("start", 0))
        self.end = float(spec.get("end", scene_dur))
        self.dur = max(0.05, self.end - self.start)
        self.seed = int(spec.get("seed", 1234 + idx * 97))
        self.color = rgb(spec.get("color", "#FFFFFF"))
        self.style = spec.get("style", "outline")
        self.beats = [b - self.start for b in beats if b >= self.start - 1e-3]  # relative to element start
        self.period = period
        self.names = {ph: self._names(spec.get(ph)) for ph in ("in", "loop", "out")}
        for ph, names in self.names.items():
            for n in names:
                if n not in EFFECTS:
                    raise ValueError(f"unknown text effect '{n}'. Run text_fx.py list for options.")
                if EFFECTS[n].kind != ph:
                    raise ValueError(f"'{n}' is an '{EFFECTS[n].kind}' effect; put it under \"{EFFECTS[n].kind}\", not \"{ph}\"")
        self._layout(font)
        self.on_beats = bool(spec.get("on_beats")) and bool(self.beats)
        self.unit_dur = float(spec.get("unit_dur", 0.22))
        self.in_dur = self._phase_dur("in")
        self.out_dur = self._phase_dur("out") if self.names["out"] else 0.0
        self.out_start = self.dur - self.out_dur
        self.frame = 0
        self.lt = 0.0
        self.p = 0.0
        self._cur = None
        self.glitch_windows = self._glitch_schedule() if "glitch" in self.names["loop"] else []

    @staticmethod
    def _names(v):
        if not v:
            return []
        return [v] if isinstance(v, str) else list(v)

    def opt(self, key, default=None):
        return self.opts.get(key, self.spec.get(key, default))

    # ---------------- layout
    def _layout(self, font):
        fpath = self.spec.get("font") or font
        fpath = FONTS.get(str(fpath).lower(), fpath) if fpath else None
        size = int(self.spec.get("size", self.W * 0.09))
        max_w = self.W * float(self.spec.get("max_width", 0.84))
        tmp = ImageDraw.Draw(Image.new("RGB", (8, 8)))
        while True:
            f = make_card.load_font(fpath, size)
            lines = make_card._wrap(tmp, self.text, f, max_w)
            widest = max((tmp.textlength(l, font=f) for l in lines), default=0)
            if widest <= max_w or size <= 28:
                break
            size -= 4
        self.font, self.size = f, size
        asc, desc = f.getmetrics()
        self.asc, self.desc = asc, desc
        self.lh = int(size * float(self.spec.get("line_spacing", 1.18)))
        total = self.lh * (len(lines) - 1) + asc + desc
        pos = self.spec.get("position", "center")
        if isinstance(pos, (int, float)):
            cy = self.H * float(pos)
        else:
            cy = self.H * {"top": 0.2, "upper": 0.33, "center": 0.5, "lower": 0.66, "bottom": 0.76}.get(pos, 0.5)
        y0 = cy - total / 2
        align = self.spec.get("align", "center")
        self.G, self.lines = [], []
        ci = wi = 0
        for li, line in enumerate(lines):
            lw = tmp.textlength(line, font=f)
            x0 = (self.W - lw) / 2 if align == "center" else (self.W * 0.08 if align == "left" else self.W * 0.92 - lw)
            y = y0 + li * self.lh
            self.lines.append({"x0": x0, "w": lw, "y": y, "glyphs": []})
            prev_space = True
            for j, ch in enumerate(line):
                g = Glyph()
                g.ch, g.li, g.space = ch, li, ch.isspace()
                g.x = x0 + tmp.textlength(line[:j], font=f)
                g.w = tmp.textlength(ch, font=f)
                g.y = y
                g.cy = y + asc * 0.6
                if g.space:
                    g.ci, g.wi = -1, wi
                    if not prev_space:
                        wi += 1
                else:
                    g.ci, g.wi = ci, wi
                    ci += 1
                prev_space = g.space
                self.G.append(g)
                self.lines[-1]["glyphs"].append(g)
            if not prev_space:
                wi += 1
        self.nc, self.nw, self.nl = ci, max(1, wi), max(1, len(lines))
        for g in self.G:  # word / line centres, used as scale pivots
            if g.space:
                g.wi = -1
        words = {}
        for g in self.G:
            if not g.space:
                words.setdefault(g.wi, []).append(g)
        for ws in words.values():
            c = (ws[0].x + ws[-1].x + ws[-1].w) / 2
            for g in ws:
                g.wcx = c
        for ln in self.lines:
            for g in ln["glyphs"]:
                g.lcx = ln["x0"] + ln["w"] / 2
                if g.space:
                    g.wcx = g.x
        self.block_c = (self.W / 2, y0 + total / 2)
        self.drawn = [g for g in self.G if not g.space]

    # ---------------- timing
    def count(self, unit):
        return {"char": self.nc, "word": self.nw, "line": self.nl}.get(unit, 1)

    def _phase_dur(self, ph):
        key = "in_dur" if ph == "in" else "out_dur"
        if self.spec.get(key) is not None:
            return float(self.spec[key])
        if ph == "in" and self.on_beats:
            n = max(self.count(EFFECTS[n].unit) for n in self.names["in"]) if self.names["in"] else 1
            return self._beat_start(n - 1) + self.unit_dur
        best = 0.0
        for n in self.names[ph]:
            d = EFFECTS[n].dur
            d = d(self) if callable(d) else d
            best = max(best, d if d is not None else (0.6 if ph == "in" else 0.4))
        return min(best, self.dur * (0.9 if ph == "in" else 0.5))

    def _beat_start(self, k):
        b = self.beats
        if k < len(b):
            return max(0.0, b[k])
        per = self.period or 0.5
        return max(0.0, b[-1] + (k - len(b) + 1) * per)

    def unit_index(self, g, unit):
        if unit == "char":
            return g.ci
        if unit == "word":
            return g.wi
        if unit == "line":
            return g.li
        return 0

    def unit_start(self, e, k, n):
        """Start of unit k as a fraction of the phase (or seconds when on_beats)."""
        if e.reverse:
            k = n - 1 - k
        if e.window <= 1e-6:
            return k / max(1, n)
        return (1 - e.window) * k / max(1, n - 1) if n > 1 else 0.0

    def u(self, g, unit=None):
        """Progress 0..1 of glyph g's unit for the effect currently running."""
        e = self._cur
        unit = unit or e.unit
        n = self.count(unit)
        k = self.unit_index(g, unit)
        if unit == "block" or n <= 1:
            return self.p if e.window > 1e-6 or unit == "block" else (1.0 if self.p > 0 else 0.0)
        if e.kind == "in" and self.on_beats:
            kk = n - 1 - k if e.reverse else k
            return clamp((self.lt - self._beat_start(kk)) / max(1e-3, self.unit_dur))
        s = self.unit_start(e, k, n)
        if e.window <= 1e-6:
            return 1.0 if self.p >= s and self.p > 0 else 0.0
        return clamp((self.p - s) / e.window)

    def phase_events(self, ph):
        """Event times (seconds from element start) produced by this phase's effects."""
        out = []
        base = 0.0 if ph == "in" else self.out_start
        dur = self.in_dur if ph == "in" else self.out_dur
        for n in (self.names[ph] if ph != "loop" else []):
            e = EFFECTS[n]
            if e.events == "none":
                continue
            if e.events == "end":
                out.append(base + dur)
            elif e.events == "start" or e.unit == "block":
                out.append(base)
            else:
                cnt = self.count(e.unit)
                for k in range(cnt):
                    if ph == "in" and self.on_beats:
                        out.append(self._beat_start(k))
                    else:
                        out.append(base + self.unit_start(e, k, cnt) * dur)
        if ph == "loop":
            out += [w[0] for w in self.glitch_windows]
        out = sorted(set(round(t, 3) for t in out if 0 <= t <= self.dur))
        dedup = []
        for t in out:
            if not dedup or t - dedup[-1] > 0.025:
                dedup.append(t)
        return dedup

    def _glitch_schedule(self):
        r = random.Random(self.seed + 7)
        every = float(self.opt("glitch_every", 0.9))
        t, wins = r.uniform(0.15, every), []
        while t < self.dur - 0.1:
            d = r.uniform(0.07, 0.16)
            wins.append((t, t + d))
            t += d + r.uniform(every * 0.6, every * 1.4)
        return wins

    def rng(self, salt=0):
        return random.Random(self.seed * 1000003 + self.frame * 7919 + salt)

    # ---------------- per-frame state
    def state_at(self, t):
        """Return (glyphs, block_state) at element-local time t, or None when not visible."""
        if t < 0 or t > self.dur:
            return None
        self.lt = t
        self.frame = int(round(t * self.fps))
        for g in self.G:
            g.reset(self.color)
        S = {"alpha": 1.0, "dx": 0.0, "dy": 0.0, "scale": 1.0, "rot": 0.0, "blur": 0.0,
             "glow": 0.0, "glow_color": rgb(self.opt("glow_color", self.spec.get("color", "#FFFFFF"))),
             "rgb_split": 0.0, "cursor": None, "highlight": {}, "slices": 0}
        for ph in ("in", "loop", "out"):
            if ph == "out" and (not self.names["out"] or t < self.out_start):
                continue
            if ph == "in":
                self.p = clamp(t / self.in_dur) if self.in_dur > 0 else 1.0
            elif ph == "out":
                self.p = clamp((t - self.out_start) / self.out_dur) if self.out_dur > 0 else 1.0
            else:
                self.p = t
            for n in self.names[ph]:
                self._cur = EFFECTS[n]
                self._cur.fn(self.G, S, self)
        return self.G, S


# ================================================================== built-in effects
# ---------------- IN
def _cps_dur(el, default_cps=16.0):
    return el.nc / float(el.opt("cps", default_cps))


@effect("typewriter", "in", unit="char", window=0, dur=_cps_dur, aliases=("type",),
        desc="characters appear one by one with a cursor. options: cps (chars/s, default 16), cursor (true)")
def _typewriter(G, S, el):
    last = None
    for g in G:
        if g.space:
            continue
        if el.u(g) < 1:
            g.alpha = 0
        else:
            last = g
    if el.opt("cursor", True):
        S["cursor"] = last if last is not None else "start"


@effect("word_pop", "in", unit="word", window=0.35, aliases=("word_by_word", "pop_words"),
        desc="each word pops in with an overshoot. Great with on_beats: true")
def _word_pop(G, S, el):
    s0 = float(el.opt("from_scale", 0.3))
    for g in G:
        u = el.u(g)
        g.alpha *= clamp(u * 3)
        g.scale *= s0 + (1 - s0) * ease.out_back(u)
        g.pivot = (g.wcx, g.cy)


@effect("fade_up", "in", unit="word", window=0.5, aliases=("rise",),
        desc="words fade in while rising, staggered. options: distance (px, 60)")
def _fade_up(G, S, el):
    d = float(el.opt("distance", 60))
    for g in G:
        u = ease.out_cubic(el.u(g))
        g.alpha *= u
        g.dy += (1 - u) * d


@effect("mask_up", "in", unit="line", window=0.55, aliases=("reveal_up",),
        desc="each line slides up from behind an invisible edge (premium title look)")
def _mask_up(G, S, el):
    for g in G:
        u = ease.out_cubic(el.u(g))
        g.dy += (1 - u) * el.lh * 1.05
        g.clip = el.lines[g.li]["y"] + el.asc + el.desc * 0.9


@effect("letter_drop", "in", unit="char", window=0.3, aliases=("drop_in",),
        desc="letters fall from above and bounce into place")
def _letter_drop(G, S, el):
    d = float(el.opt("distance", 260))
    for g in G:
        u = el.u(g)
        g.alpha *= clamp(u * 5)
        g.dy -= (1 - ease.out_bounce(u)) * d


@effect("scramble", "in", unit="char", window=0, aliases=("decode", "hacker"),
        desc="random symbols resolve into the text left to right. options: chars")
def _scramble(G, S, el):
    if el.p <= 0:
        for g in G:
            g.alpha = 0
        return
    pool = el.opt("chars", SCRAMBLE_CHARS)
    r = el.rng(11)
    for g in G:
        if not g.space and el.u(g) < 1:
            g.draw = r.choice(pool)
            g.alpha *= 0.85


@effect("flicker_in", "in", unit="char", window=0.5, desc="letters flicker on like a failing neon sign")
def _flicker_in(G, S, el):
    r = el.rng(5)
    for g in G:
        u = el.u(g)
        if u >= 1:
            continue
        g.alpha *= (0.9 if r.random() < u else 0.0)


@effect("slam", "in", events="end", dur=0.35, aliases=("zoom_slam", "impact"),
        desc="the whole block slams in from huge to normal; sfx lands on the impact")
def _slam(G, S, el):
    u = ease.out_cubic(el.p)
    S["scale"] *= 1 + (float(el.opt("from_scale", 3.0)) - 1) * (1 - u)
    S["alpha"] *= clamp(el.p * 2.5)


@effect("pop", "in", dur=0.45, aliases=("scale_in",), desc="the block scales up from 0 with a bounce")
def _pop(G, S, el):
    S["scale"] *= max(0.001, ease.out_back(el.p))
    S["alpha"] *= clamp(el.p * 3)


@effect("slide_in", "in", dur=0.5, desc="the block slides in. options: from = left | right | up | down")
def _slide_in(G, S, el):
    u = 1 - ease.out_cubic(el.p)
    side = el.opt("from", "left")
    if side in ("left", "right"):
        S["dx"] += (-1 if side == "left" else 1) * u * el.W
    else:
        S["dy"] += (-1 if side == "up" else 1) * u * el.H * 0.5
    S["alpha"] *= clamp(el.p * 2)


@effect("split_lines", "in", unit="line", window=0.6,
        desc="lines slide in from alternating sides and meet in the middle")
def _split_lines(G, S, el):
    for g in G:
        u = 1 - ease.out_cubic(el.u(g))
        g.dx += (-1 if g.li % 2 == 0 else 1) * u * el.W * 0.9
        g.alpha *= clamp(1 - u)


@effect("blur_in", "in", dur=0.6, desc="the block comes into focus from a heavy blur")
def _blur_in(G, S, el):
    S["blur"] += (1 - ease.out_cubic(el.p)) * float(el.opt("blur", 24))
    S["alpha"] *= clamp(el.p * 1.6)


@effect("highlight", "in", unit="line", window=0.6, aliases=("marker",),
        desc="a marker swipes behind each line. options: highlight_color (#FFD400), highlight_full (false)")
def _highlight(G, S, el):
    for li in range(el.nl):
        e = el._cur
        n = el.nl
        if el.on_beats:
            v = clamp((el.lt - el._beat_start(li)) / max(1e-3, el.unit_dur))
        else:
            s = el.unit_start(e, li, n)
            v = clamp((el.p - s) / e.window)
        S["highlight"][li] = max(S["highlight"].get(li, 0), ease.in_out(v))


@effect("karaoke", "in", unit="word", window=0.12, aliases=("word_highlight",),
        desc="all words visible but dim; each lights up in highlight_color as it is 'sung'")
def _karaoke(G, S, el):
    hc = rgb(el.opt("highlight_color", "#FFD400"))
    for g in G:
        u = el.u(g)
        g.color = lerp_color(g.color, hc, u)
        g.alpha *= 0.4 + 0.6 * u


# ---------------- LOOP (emphasis)
@effect("wave", "loop", unit="char", desc="letters bob in a travelling wave. options: amp (14), speed (1.2)")
def _wave(G, S, el):
    a, sp = float(el.opt("amp", 14)), float(el.opt("speed", 1.2))
    for g in G:
        g.dy += a * math.sin(2 * math.pi * sp * el.lt - g.ci * 0.5)


@effect("bounce", "loop", unit="word", desc="words hop one after another (on the beat if a song is set)")
def _bounce(G, S, el):
    per = el.period or 0.5
    a = float(el.opt("amp", 26))
    k = int(el.lt / per) % max(1, el.nw)
    ph = (el.lt % per) / per
    for g in G:
        if g.wi == k:
            g.dy -= a * math.sin(math.pi * ph)


@effect("pulse", "loop", desc="the block thumps; on every beat when a song is set. options: amp (0.06)")
def _pulse(G, S, el):
    a = float(el.opt("amp", 0.06))
    if el.beats:
        past = [b for b in el.beats if b <= el.lt]
        since = el.lt - past[-1] if past else 9
        S["scale"] *= 1 + a * math.exp(-since * 9)
    else:
        S["scale"] *= 1 + a * 0.5 * (1 + math.sin(2 * math.pi * 1.6 * el.lt))


@effect("shake", "loop", desc="handheld jitter of the whole block. options: amp (7)")
def _shake(G, S, el):
    a = float(el.opt("amp", 7))
    r = el.rng(3)
    S["dx"] += r.uniform(-a, a)
    S["dy"] += r.uniform(-a, a)


@effect("jitter", "loop", unit="char", desc="each letter wobbles slightly, hand-drawn 'boil' look")
def _jitter(G, S, el):
    r = random.Random(el.seed + el.frame // 3)
    a = float(el.opt("amp", 3))
    for g in G:
        g.dx += r.uniform(-a, a)
        g.dy += r.uniform(-a, a)
        g.rot += r.uniform(-a, a)


@effect("float", "loop", desc="the block drifts gently up and down")
def _float(G, S, el):
    S["dy"] += float(el.opt("amp", 12)) * math.sin(2 * math.pi * 0.5 * el.lt)


@effect("glow", "loop", desc="soft neon glow. options: glow (radius, 18), glow_color")
def _glow(G, S, el):
    S["glow"] = max(S["glow"], float(el.opt("glow", 18)))


@effect("glitch", "loop", events="start",
        desc="random RGB-split / slice glitches; sfx plays on each glitch. options: glitch_every (0.9 s)")
def _glitch(G, S, el):
    for a, b in el.glitch_windows:
        if a <= el.lt <= b:
            r = el.rng(9)
            S["rgb_split"] = r.uniform(8, 18)
            S["dx"] += r.uniform(-14, 14)
            S["slices"] = r.randint(2, 5)
            return


@effect("rainbow", "loop", unit="char", desc="letters cycle through hues")
def _rainbow(G, S, el):
    for g in G:
        h = (el.lt * 0.35 + g.ci * 0.06) % 1
        g.color = tuple(int(v * 255) for v in colorsys.hsv_to_rgb(h, 0.75, 1))


@effect("cursor_blink", "loop", desc="keeps a blinking cursor after the text (typewriter adds one automatically)")
def _cursor_blink(G, S, el):
    if S["cursor"] is None:
        vis = [g for g in G if not g.space and g.alpha > 0.01]
        S["cursor"] = vis[-1] if vis else "start"


# ---------------- OUT
@effect("fade_out", "out", desc="the block fades away")
def _fade_out(G, S, el):
    S["alpha"] *= 1 - el.p


@effect("typewriter_back", "out", unit="char", window=0, reverse=True,
        dur=lambda el: el.nc / (float(el.opt("cps", 16)) * 1.8), aliases=("delete", "backspace"),
        desc="text is deleted from the end, like backspace")
def _typewriter_back(G, S, el):
    last = None
    for g in G:
        if g.space:
            continue
        if el.u(g) >= 1:
            g.alpha = 0
        elif g.alpha > 0:
            last = g
    if el.opt("cursor", True):
        S["cursor"] = last if last is not None else "start"


@effect("scramble_out", "out", unit="char", window=0, reverse=True, desc="letters dissolve into random symbols and vanish")
def _scramble_out(G, S, el):
    r = el.rng(13)
    pool = el.opt("chars", SCRAMBLE_CHARS)
    for g in G:
        if g.space:
            continue
        u = el.u(g)
        if u >= 1:
            g.alpha = 0
        elif el.p > 0 and r.random() < 0.5 + el.p * 0.5:
            g.draw = r.choice(pool)


@effect("drop_out", "out", unit="char", window=0.5, desc="letters fall away with a tumble")
def _drop_out(G, S, el):
    for g in G:
        u = el.u(g)
        g.dy += ease.in_cubic(u) * el.H * 0.45
        g.rot += u * (35 if g.ci % 2 else -35)
        g.alpha *= 1 - u * u


@effect("slide_out", "out", desc="the block slides out. options: to = left | right | up | down")
def _slide_out(G, S, el):
    u = ease.in_cubic(el.p)
    side = el.opt("to", "right")
    if side in ("left", "right"):
        S["dx"] += (-1 if side == "left" else 1) * u * el.W
    else:
        S["dy"] += (-1 if side == "up" else 1) * u * el.H * 0.5


@effect("zoom_out", "out", aliases=("blow_up",), desc="the block blows up toward the camera and fades")
def _zoom_out(G, S, el):
    S["scale"] *= 1 + ease.in_cubic(el.p) * 1.8
    S["alpha"] *= 1 - el.p


@effect("word_out", "out", unit="word", window=0.4, desc="words shrink away one by one")
def _word_out(G, S, el):
    for g in G:
        u = el.u(g)
        g.scale *= max(0.001, 1 - ease.in_cubic(u))
        g.pivot = (g.wcx, g.cy)
        g.alpha *= 1 - u


@effect("mask_down", "out", unit="line", window=0.55, desc="lines sink down behind an invisible edge")
def _mask_down(G, S, el):
    for g in G:
        g.dy += ease.in_cubic(el.u(g)) * el.lh * 1.05
        g.clip = el.lines[g.li]["y"] + el.asc + el.desc * 0.9


@effect("blur_out", "out", desc="the block blurs out")
def _blur_out(G, S, el):
    S["blur"] += ease.in_cubic(el.p) * float(el.opt("blur", 24))
    S["alpha"] *= 1 - el.p


# ================================================================== drawing
class Renderer:
    def __init__(self, el):
        self.el = el
        s = el.size
        self.stroke = int(el.spec.get("stroke", max(3, s // 11) if el.style in ("outline",) else 0))
        self.stroke_color = rgb(el.spec.get("stroke_color", "#000000"))
        self.shadow = el.style == "shadow"
        self.pad = self.stroke + (int(s * 0.08) if self.shadow else 0) + 6
        self.tiles = {}

    def tile(self, ch, color):
        key = (ch, color)
        t = self.tiles.get(key)
        if t is None:
            el, p = self.el, self.pad
            w = int(el.font.getlength(ch)) + 2 * p + 2
            h = el.asc + el.desc + 2 * p
            t = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            d = ImageDraw.Draw(t)
            if self.shadow:
                o = max(3, el.size // 18)
                d.text((p + o, p + o), ch, font=el.font, fill=(0, 0, 0, 150), anchor="la")
                t = t.filter(ImageFilter.GaussianBlur(o * 0.6))
                d = ImageDraw.Draw(t)
            fill = color if el.style != "box" else rgb(el.spec.get("box_text_color", "#0E0E0E"))
            d.text((p, p), ch, font=el.font, fill=fill, anchor="la",
                   stroke_width=self.stroke, stroke_fill=self.stroke_color)
            self.tiles[key] = t
        return t

    def draw(self, G, S):
        el = self.el
        W, H = el.W, el.H
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        # line boxes (style "box") and highlight markers sit behind the glyphs
        for li, ln in enumerate(el.lines):
            vis = [g for g in ln["glyphs"] if not g.space and g.alpha > 0.02]
            pad_x, pad_y = el.size * 0.3, el.size * 0.1
            top, bot = ln["y"] - pad_y, ln["y"] + el.asc + el.desc * 0.6 + pad_y
            if el.style == "box" and vis:
                right = max(g.x + g.w + g.dx for g in vis)
                a = int(255 * max(g.alpha for g in vis))
                d.rounded_rectangle([ln["x0"] - pad_x, top, right + pad_x, bot], radius=int(el.size * 0.25),
                                    fill=rgb(el.spec.get("box_color", "#FFFFFF")) + (a,))
            hv = S["highlight"].get(li, 0)
            if hv > 0:
                hc = rgb(el.opt("highlight_color", "#FFD400"))
                ht = top if el.opt("highlight_full", False) else ln["y"] + el.asc * 0.45
                d.rectangle([ln["x0"] - pad_x * 0.5, ht,
                             ln["x0"] - pad_x * 0.5 + (ln["w"] + pad_x) * hv, bot], fill=hc + (235,))
        p = self.pad
        for g in el.drawn:
            if g.alpha <= 0.01:
                continue
            t = self.tile(g.draw or g.ch, tuple(g.color))
            tw, th = t.size
            cx = g.x - p + tw / 2
            cy = g.y - p + th / 2
            if g.scale != 1 or g.rot:
                if g.scale != 1 and g.pivot:
                    px, py = g.pivot
                    cx = px + (cx - px) * g.scale
                    cy = py + (cy - py) * g.scale
                nw, nh = max(1, int(tw * g.scale)), max(1, int(th * g.scale))
                if (nw, nh) != (tw, th):
                    t = t.resize((nw, nh), Image.BICUBIC)
                if g.rot:
                    t = t.rotate(-g.rot, resample=Image.BICUBIC, expand=True)
            if g.alpha < 0.999:
                t = t.copy()
                t.putalpha(t.getchannel("A").point(lambda v, a=g.alpha: int(v * a)))
            x = int(round(cx + g.dx - t.size[0] / 2))
            y = int(round(cy + g.dy - t.size[1] / 2))
            if g.clip is not None:
                keep = int(g.clip - y)
                if keep <= 0:
                    continue
                if keep < t.size[1]:
                    t = t.crop((0, 0, t.size[0], keep))
            layer.alpha_composite(t, (max(0, x), max(0, y)), (max(0, -x), max(0, -y)))
        cur = S["cursor"]
        if cur is not None and not (el.lt > el.in_dur and int(el.lt * 2.2) % 2 == 1 and el.lt < el.out_start):
            if cur == "start":
                ln = el.lines[0]
                cx, cy0 = ln["x0"], ln["y"]
            else:
                cx, cy0 = cur.x + cur.w + cur.dx + el.size * 0.06, cur.y + cur.dy
            col = rgb(el.opt("cursor_color", el.spec.get("color", "#FFFFFF")))
            bw = max(4, el.size // 12)
            if self.stroke:
                d.rectangle([cx - self.stroke, cy0 - self.stroke, cx + bw + self.stroke,
                             cy0 + el.asc + el.desc * 0.4 + self.stroke], fill=self.stroke_color + (255,))
            d.rectangle([cx, cy0, cx + bw, cy0 + el.asc + el.desc * 0.4], fill=col + (255,))
        bbox = layer.getbbox()
        if not bbox:
            return None
        # block transforms
        if S["scale"] != 1 or S["dx"] or S["dy"] or S["rot"]:
            crop = layer.crop(bbox)
            bx, by = el.block_c
            sc = max(0.001, S["scale"])
            nw, nh = max(1, int(crop.size[0] * sc)), max(1, int(crop.size[1] * sc))
            if sc != 1:
                crop = crop.resize((nw, nh), Image.BICUBIC)
            if S["rot"]:
                crop = crop.rotate(-S["rot"], resample=Image.BICUBIC, expand=True)
            ccx = bx + ((bbox[0] + bbox[2]) / 2 - bx) * sc + S["dx"]
            ccy = by + ((bbox[1] + bbox[3]) / 2 - by) * sc + S["dy"]
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            x, y = int(ccx - crop.size[0] / 2), int(ccy - crop.size[1] / 2)
            sx, sy = max(0, -x), max(0, -y)
            if sx < crop.size[0] and sy < crop.size[1] and x < W and y < H:
                layer.alpha_composite(crop, (max(0, x), max(0, y)), (sx, sy))
            bbox = layer.getbbox()
            if not bbox:
                return None
        if S["blur"] > 0.5:
            layer = self._region(layer, bbox, int(S["blur"] * 3),
                                 lambda im: im.filter(ImageFilter.GaussianBlur(S["blur"])))
        if S["slices"]:
            layer = self._slices(layer, bbox, S["slices"])
        if S["rgb_split"] > 0:
            layer = self._rgb_split(layer, int(S["rgb_split"]))
        if S["glow"] > 0:
            layer = self._glow(layer, bbox, S["glow"], S["glow_color"])
        if S["alpha"] < 0.999:
            layer.putalpha(layer.getchannel("A").point(lambda v: int(v * clamp(S["alpha"]))))
        return layer

    @staticmethod
    def _region(layer, bbox, m, fn):
        W, H = layer.size
        box = (max(0, bbox[0] - m), max(0, bbox[1] - m), min(W, bbox[2] + m), min(H, bbox[3] + m))
        out = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        out.paste(fn(layer.crop(box)), box[:2])
        return out

    def _glow(self, layer, bbox, radius, color):
        m = int(radius * 3)

        def fx(im):
            a = im.getchannel("A").filter(ImageFilter.GaussianBlur(radius))
            a = a.point(lambda v: min(255, int(v * 1.8)))
            g = Image.new("RGBA", im.size, color + (0,))
            g.putalpha(a)
            g.alpha_composite(im)
            return g
        return self._region(layer, bbox, m, fx)

    def _rgb_split(self, layer, k):
        r, g, b, a = layer.split()
        zero = Image.new("L", layer.size, 0)
        red = Image.merge("RGBA", (Image.new("L", layer.size, 255), zero, zero, ImageChops.offset(a, -k, 0)))
        cyan = Image.merge("RGBA", (zero, Image.new("L", layer.size, 255), Image.new("L", layer.size, 255),
                                    ImageChops.offset(a, k, 0)))
        out = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        red.putalpha(red.getchannel("A").point(lambda v: int(v * 0.8)))
        cyan.putalpha(cyan.getchannel("A").point(lambda v: int(v * 0.8)))
        out.alpha_composite(red)
        out.alpha_composite(cyan)
        out.alpha_composite(layer)
        return out

    def _slices(self, layer, bbox, n):
        r = self.el.rng(21)
        out = layer.copy()
        x0, y0, x1, y1 = bbox
        for _ in range(n):
            h = r.randint(6, max(8, (y1 - y0) // 4))
            y = r.randint(y0, max(y0, y1 - h))
            off = r.randint(-40, 40)
            strip = layer.crop((0, y, layer.size[0], y + h))
            out.paste((0, 0, 0, 0), (0, y, layer.size[0], y + h))
            out.paste(strip, (off, y))
        return out


# ================================================================== public API
def load_plugins(dirs=()):
    """Import custom effect files (scripts/custom_effects/*.py plus any extra dirs)."""
    for d in [os.path.join(HERE, "custom_effects")] + list(dirs):
        for f in sorted(glob.glob(os.path.join(d, "*.py"))):
            name = "fx_" + os.path.splitext(os.path.basename(f))[0]
            if name in sys.modules:
                continue
            spec = importlib.util.spec_from_file_location(name, f)
            mod = importlib.util.module_from_spec(spec)
            sys.modules[name] = mod
            spec.loader.exec_module(mod)


def build_elements(specs, W, H, fps, dur, beats=(), period=None, font=None):
    """Elements with "sentence" use the kinetic-typography engine (kinetic.py); the rest use text_fx."""
    import kinetic
    out = []
    for i, s in enumerate(specs):
        cls = kinetic.KEl if (s.get("sentence") or s.get("effect")) else El
        out.append(cls(s, W, H, fps, dur, beats, period, font, i))
    return out


def sfx_events(el):
    """[(time_rel_to_scene, file, volume, jitter)] for an element's `sfx` spec."""
    if hasattr(el, "sfx_events"):
        return el.sfx_events()
    spec = el.spec.get("sfx")
    if not spec:
        return []
    items = spec if isinstance(spec, list) else [spec]
    out = []
    for it in items:
        if isinstance(it, str):
            it = {"file": it}
        on = it.get("on", "in")
        if isinstance(on, list):
            times = [float(x) for x in on]
        elif on in ("in", "out", "loop"):
            times = el.phase_events(on)
        elif on == "start":
            times = [0.0]
        elif on == "in_end":
            times = [el.in_dur]
        elif on == "out_start":
            times = [el.out_start] if el.out_dur else []
        elif on == "end":
            times = [el.dur]
        else:
            raise ValueError(f"unknown sfx 'on' value: {on}")
        offset = float(it.get("offset", 0))
        for t in times:
            out.append((el.start + t + offset, it["file"], float(it.get("volume", 0.8)), float(it.get("jitter", 0.25))))
    return out


def render_overlay(els, W, H, fps, dur, out_path):
    """Render all elements of one scene into a transparent .mov (qtrle, RGBA)."""
    N = max(1, round(dur * fps))
    rends = [None if hasattr(e, "render") else Renderer(e) for e in els]
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba",
                             "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-frames:v", str(N),
                             "-c:v", "qtrle", "-pix_fmt", "argb", out_path], stdin=subprocess.PIPE)
    empty = bytes(W * H * 4)
    try:
        for f in range(N):
            t = f / fps
            frame = None
            for el, r in zip(els, rends):
                if r is None:
                    layer = el.render(t - el.start)
                else:
                    st = el.state_at(t - el.start)
                    if st is None:
                        continue
                    layer = r.draw(*st)
                if layer is None:
                    continue
                if frame is None:
                    frame = layer
                else:
                    frame.alpha_composite(layer)
            proc.stdin.write(frame.tobytes() if frame is not None else empty)
    finally:
        proc.stdin.close()
        proc.wait()
    if proc.returncode:
        sys.exit("ffmpeg failed while encoding text overlay")
    return out_path


def describe():
    seen, rows = set(), []
    for name, e in EFFECTS.items():
        if id(e) in seen:
            continue
        seen.add(id(e))
        al = [k for k, v in EFFECTS.items() if v is e and k != e.name]
        rows.append((e.kind, e.name, al, e.desc))
    return rows


def main():
    load_plugins()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    pv = sub.add_parser("preview", help="render one text element on a plain background")
    pv.add_argument("--text", required=True)
    pv.add_argument("--in", dest="in_", default="")
    pv.add_argument("--loop", default="")
    pv.add_argument("--out-fx", default="")
    pv.add_argument("--duration", type=float, default=3.0)
    pv.add_argument("--style", default="outline")
    pv.add_argument("--font")
    pv.add_argument("--size", type=int)
    pv.add_argument("--color", default="#FFFFFF")
    pv.add_argument("--bg", default="#111111")
    pv.add_argument("--sfx")
    pv.add_argument("--options", default="{}", help="JSON options for the effects")
    pv.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.cmd == "list":
        for kind in ("in", "loop", "out"):
            print(f"\n[{kind}]")
            for k, n, al, desc in describe():
                if k == kind:
                    print(f"  {n:<16} {desc}" + (f"  (aliases: {', '.join(al)})" if al else ""))
        return
    W, H, fps = 1080, 1920, 30
    spl = lambda s: [x for x in s.split(",") if x]  # noqa: E731
    spec = {"text": a.text, "in": spl(a.in_), "loop": spl(a.loop), "out": spl(a.out_fx), "style": a.style,
            "color": a.color, "options": json.loads(a.options)}
    if a.font:
        spec["font"] = a.font
    if a.size:
        spec["size"] = a.size
    if a.sfx:
        spec["sfx"] = a.sfx
    el = build_elements([spec], W, H, fps, a.duration)[0]
    work = os.path.splitext(a.out)[0]
    mov, bg = work + "_text.mov", work + "_bg.png"
    render_overlay([el], W, H, fps, a.duration, mov)
    make_card.make_text_card(" ", bg, (W, H), a.bg, a.bg)
    cmd = ["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-loop", "1", "-t", str(a.duration), "-i", bg, "-i", mov]
    fc = "[0:v][1:v]overlay=0:0,format=yuv420p[v]"
    maps = ["-map", "[v]"]
    ev = sfx_events(el)
    if ev:
        cmd += ["-i", ev[0][1]]
        n = len(ev)
        fc += f";[2:a]asplit={n}" + "".join(f"[s{i}]" for i in range(n))
        for i, (t, _, vol, _) in enumerate(ev):
            fc += f";[s{i}]volume={vol},adelay={int(t * 1000)}:all=1[d{i}]"
        fc += ";" + "".join(f"[d{i}]" for i in range(n)) + f"amix=inputs={n}:normalize=0,apad=whole_dur={a.duration},atrim=end={a.duration}[a]"
        maps += ["-map", "[a]"]
    cmd += ["-filter_complex", fc] + maps + ["-t", str(a.duration), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                                             "-c:a", "aac", a.out]
    subprocess.run(cmd, check=True)
    for f in (mov, bg):
        os.remove(f)
    print(json.dumps({"output": a.out, "in_dur": round(el.in_dur, 3), "events": len(ev)}))


if __name__ == "__main__":
    main()
