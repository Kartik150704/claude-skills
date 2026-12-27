#!/usr/bin/env python3
"""Render a vertical reel (hook flash -> story scenes) from a JSON config with ffmpeg.

Usage:
  render_reel.py reel.json            # renders, prints timeline, writes <output>_contact.jpg
  render_reel.py reel.json --dry-run  # only computes/prints the timeline (fast; use to check beat sync)
  render_reel.py --list-effects       # print transition + motion names

All relative paths in the config resolve against the config file's directory.
See references/config.md for the full schema.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_card  # noqa: E402
import beats as beatlib  # noqa: E402
import text_fx  # noqa: E402

XFADE = set("""fade wipeleft wiperight wipeup wipedown slideleft slideright slideup slidedown
circlecrop rectcrop distance fadeblack fadewhite radial smoothleft smoothright smoothup smoothdown
circleopen circleclose vertopen vertclose horzopen horzclose dissolve pixelize diagtl diagtr diagbl
diagbr hlslice hrslice vuslice vdslice hblur fadegrays wipetl wipetr wipebl wipebr squeezeh squeezev
zoomin fadefast fadeslow hlwind hrwind vuwind vdwind coverleft coverright coverup coverdown
revealleft revealright revealup revealdown""".split())

# Friendly names -> ffmpeg xfade transition. "cut" = hard cut.
TRANSITIONS = {
    "cut": "cut", "none": "cut", "hard_cut": "cut",
    "soft_curtain_close": "vertclose", "soft_curtain_open": "vertopen",
    "crossfade": "fade", "fade": "fade", "dissolve": "dissolve",
    "flash_white": "fadewhite", "flash": "fadewhite", "dip_white": "fadewhite",
    "dip_black": "fadeblack", "fade_black": "fadeblack",
    "slide_up": "slideup", "slide_down": "slidedown", "slide_left": "slideleft", "slide_right": "slideright",
    "push_up": "slideup", "push_left": "slideleft",
    "wipe_up": "wipeup", "wipe_down": "wipedown", "wipe_left": "wipeleft", "wipe_right": "wiperight",
    "smooth_up": "smoothup", "smooth_left": "smoothleft",
    "cover_up": "coverup", "reveal_up": "revealup",
    "zoom_in": "zoomin", "zoom": "zoomin",
    "circle_open": "circleopen", "circle_close": "circleclose", "iris_open": "circleopen", "iris_close": "circleclose",
    "pixelate": "pixelize", "pixelize": "pixelize", "blur": "hblur", "radial": "radial", "clock_wipe": "radial",
    "squeeze": "squeezev", "slices": "hlslice", "blinds": "vdslice", "wind": "hlwind", "diagonal": "diagtl",
    "grayscale_fade": "fadegrays",
}

# Crisp custom transitions (ffmpeg's vertopen/vertclose are soft blurry blends, not curtains).
# xfade custom: P runs 1 -> 0, so Q=(1-P) is progress 0 -> 1; E is Q with smoothstep easing.
_E = "(((1-P)*(1-P))*(3-2*(1-P)))"


def _curtain_expr(kind, axis, color):
    c, half = ("X", "W") if axis == "v" else ("Y", "H")
    dist = f"abs({c}-{half}/2)"
    if kind == "close":   # next scene slides in from both edges and meets in the middle
        return f"if(gt({dist},{half}/2*(1-{_E})),B,A)"
    if kind == "open":    # current scene splits from the middle, revealing the next
        return f"if(lt({dist},{half}/2*{_E}),B,A)"
    # "full": solid curtain panels close over the scene, then open on the next one
    r, g, b = (int(color.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
    y = 16 + 65.481 * r + 128.553 * g + 24.966 * b
    u = 128 - 37.797 * r - 74.203 * g + 112.0 * b
    v = 128 + 112.0 * r - 93.786 * g - 18.214 * b
    panel = f"if(eq(PLANE,0),{y:.1f},if(eq(PLANE,1),{u:.1f},{v:.1f}))"
    q = "(1-P)"
    return (f"if(lt({q},0.5),if(gt({dist},{half}/2*(1-2*{q})),{panel},A),"
            f"if(lt({dist},{half}/2*(2*{q}-1)),B,{panel}))")


CUSTOM = {
    "curtain_close": ("close", "v"), "curtain_close_vertical": ("close", "v"),
    "curtain_open": ("open", "v"), "curtain_open_vertical": ("open", "v"),
    "curtain": ("full", "v"), "stage_curtain": ("full", "v"),
    "curtain_close_horizontal": ("close", "h"), "curtain_open_horizontal": ("open", "h"),
    "curtain_horizontal": ("full", "h"),
}

MOTIONS = ["none", "zoom_in", "zoom_out", "pan_left", "pan_right", "pan_up", "pan_down",
           "shake", "punch", "pulse"]


def die(msg):
    sys.exit(f"ERROR: {msg}")


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write("ffmpeg failed:\n  " + " ".join(cmd) + "\n" + r.stderr[-3000:] + "\n")
        sys.exit(1)
    return r


def probe_duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nk=1:nw=1", path], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return None


# ------------------------------------------------------------------ helpers
class Ctx:
    def __init__(self, cfg, cfg_dir):
        self.cfg = cfg
        self.dir = cfg_dir
        self.W, self.H = cfg.get("size", [1080, 1920])
        self.fps = int(cfg.get("fps", 30))
        self.font = cfg.get("font")
        self.cap_style = cfg.get("caption_style", "outline")
        self.cap_pos = cfg.get("caption_position", "bottom")
        out = self.path(cfg.get("output", "reel.mp4"))
        self.out = out
        self.build = os.path.join(os.path.dirname(out), ".reel_build")
        os.makedirs(self.build, exist_ok=True)
        self.n = 0

    def path(self, p):
        if p is None:
            return None
        p = os.path.expanduser(p)
        return p if os.path.isabs(p) else os.path.normpath(os.path.join(self.dir, p))

    def tmp(self, stem, ext):
        self.n += 1
        return os.path.join(self.build, f"{self.n:03d}_{stem}.{ext}")


def normalize_image(ctx, src):
    """Apply EXIF rotation and convert odd formats so ffmpeg sees an upright RGB image."""
    if not os.path.exists(src):
        die(f"image not found: {src}")
    try:
        from PIL import Image, ImageOps
        im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
        out = ctx.tmp("img", "png")
        im.save(out)
        return out
    except Exception:
        return src


def transition_of(spec):
    if not spec:
        return "cut", 0.0, None
    if isinstance(spec, str):
        spec = {"type": spec}
    name = str(spec.get("type", "cut")).lower().replace("-", "_").replace(" ", "_")
    if name in CUSTOM:
        kind, axis = CUSTOM[name]
        t = "custom:" + _curtain_expr(kind, axis, spec.get("color", "#0E0E0E"))
        default_d = 0.9 if kind == "full" else 0.5
        return t, float(spec.get("duration", default_d)), spec.get("sfx")
    t = TRANSITIONS.get(name, name if name in XFADE else None)
    if t is None:
        die(f"unknown transition '{name}'. Run --list-effects for options.")
    d = 0.0 if t == "cut" else float(spec.get("duration", 0.5))
    return t, d, spec.get("sfx")


def motion_expr(motion, N, fps, amount, pulse=None):
    """zoompan z/x/y expressions. Input is pre-scaled to 2x for smooth sub-pixel motion."""
    cx, cy = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    p = f"(on/{max(1, N - 1)})"
    a = amount
    if motion == "none":
        return "1", cx, cy
    if motion == "zoom_in":
        return f"1+{a}*{p}", cx, cy
    if motion == "zoom_out":
        return f"1+{a}*(1-{p})", cx, cy
    z = f"{1 + max(a, 0.08)}"
    if motion == "pan_left":
        return z, f"(iw-iw/zoom)*(1-{p})", cy
    if motion == "pan_right":
        return z, f"(iw-iw/zoom)*{p}", cy
    if motion == "pan_up":
        return z, cx, f"(ih-ih/zoom)*(1-{p})"
    if motion == "pan_down":
        return z, cx, f"(ih-ih/zoom)*{p}"
    if motion == "shake":
        return ("1.10", "iw/2-(iw/zoom/2)+iw*0.007*sin(on*2.3)+iw*0.004*sin(on*5.7)",
                "ih/2-(ih/zoom/2)+ih*0.005*cos(on*2.9)+ih*0.003*sin(on*6.1)")
    if motion == "punch":  # snaps from zoomed-in to rest over ~0.25 s — gives each flash an impact
        k = max(1, int(fps * 0.25))
        return f"1+{max(a, 0.15)}*pow(max(0,1-on/{k}),2)", cx, cy
    if motion == "pulse":  # zoom bump on every beat of the song
        period, phase = pulse or (0.5, 0.0)
        return (f"1+{max(a, 0.06)}*exp(-mod(on/{fps}-{phase:.4f}+{period * 50:.4f},{period:.4f})*9)", cx, cy)
    die(f"unknown motion '{motion}'. Options: {', '.join(MOTIONS)}")


def caption_list(caps, dur):
    """Strings are spread evenly across the scene; dicts carry explicit start/end."""
    if not caps:
        return []
    if isinstance(caps, (str, dict)):
        caps = [caps]
    out, n = [], len(caps)
    for i, c in enumerate(caps):
        if isinstance(c, str):
            out.append((c, dur * i / n, dur * (i + 1) / n))
        else:
            out.append((c["text"], float(c.get("start", 0)), float(c.get("end", dur))))
    return out


def render_clip(ctx, src, out, dur, motion="none", amount=0.1, captions=None, kind="image",
                video_start=0.0, pulse=None, cap_style=None, cap_pos=None, overlay=None, mask=None,
                behind=None, subject=None):
    W, H, fps = ctx.W, ctx.H, ctx.fps
    N = max(1, round(dur * fps))
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    if kind == "video":
        cmd += ["-ss", str(video_start), "-t", f"{dur + 0.5:.3f}", "-i", src]
        base = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,"
                f"fps={fps},tpad=stop_mode=clone:stop_duration={dur:.3f}[b0]")
    else:
        cmd += ["-i", src]
        z, x, y = motion_expr(motion, N, fps, amount, pulse)
        base = (f"[0:v]scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2},setsar=1,"
                f"zoompan=z='{z}':x='{x}':y='{y}':d={N}:s={W}x{H}:fps={fps}[b0]")
    graph, last = [base], "[b0]"
    if mask:  # dim / blur / vignette the background, fading in at mask.start (so text over photos reads)
        m = mask if isinstance(mask, dict) else {}
        k = 1 - float(m.get("dim", 0.55))
        st, fd = float(m.get("start", 0.0)), max(0.01, float(m.get("fade", 0.35)))
        chain = f"gblur=sigma={float(m.get('blur', 8))}," if float(m.get("blur", 8)) > 0 else ""
        chain += f"format=gbrp,colorchannelmixer=rr={k:.3f}:gg={k:.3f}:bb={k:.3f}"
        if m.get("vignette", True):
            chain += ",vignette=angle=PI/4.5"
        graph.append(f"[b0]format=yuv420p,split[m0][m1];[m1]{chain},format=yuv420p[m2];"
                     f"[m0][m2]blend=all_expr='A+(B-A)*clip((T-{st:.3f})/{fd:.3f},0,1)'[bm]")
        last = "[bm]"
    caps = caption_list(captions, dur)
    for i, (text, s, e) in enumerate(caps):   # caption inputs first (their indices are 1..n)
        png = make_card.make_caption(text, ctx.tmp("cap", "png"), (W, H), cap_style or ctx.cap_style,
                                     cap_pos or ctx.cap_pos, ctx.font)
        cmd += ["-loop", "1", "-t", f"{dur:.3f}", "-i", png]
    if behind and subject and kind == "image":
        # text BEHIND the subject: behind-text layer, then the subject cut-out on top, moving exactly like the photo
        k = cmd.count("-i")
        cmd += ["-i", behind]
        graph.append(f"[{k}:v]fps={fps},format=rgba[bh];{last}[bh]overlay=0:0:eof_action=pass[bbh]")
        k = cmd.count("-i")
        cmd += ["-i", subject]
        z, x, y = motion_expr(motion, N, fps, amount, pulse)
        graph.append(f"[{k}:v]format=rgba,scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2},"
                     f"setsar=1,zoompan=z='{z}':x='{x}':y='{y}':d={N}:s={W}x{H}:fps={fps},format=rgba[sj];"
                     f"[bbh][sj]overlay=0:0[bsj]")
        last = "[bsj]"
    elif behind:   # no subject available: behind-text just sits under the front text
        k = cmd.count("-i")
        cmd += ["-i", behind]
        graph.append(f"[{k}:v]fps={fps},format=rgba[bh];{last}[bh]overlay=0:0:eof_action=pass[bbh]")
        last = "[bbh]"
    for i, (text, s, e) in enumerate(caps):
        f = min(0.12, (e - s) / 4)
        graph.append(f"[{i + 1}:v]format=rgba,fade=t=in:st={s:.3f}:d={f:.3f}:alpha=1,"
                     f"fade=t=out:st={max(s, e - f):.3f}:d={f:.3f}:alpha=1[c{i}]")
        graph.append(f"{last}[c{i}]overlay=0:0:enable='between(t,{s:.3f},{e:.3f})'[b{i + 1}]")
        last = f"[b{i + 1}]"
    if overlay:  # animated text layer (transparent .mov from text_fx)
        k = cmd.count("-i")
        cmd += ["-i", overlay]
        graph.append(f"[{k}:v]fps={fps},format=rgba[tx];{last}[tx]overlay=0:0:eof_action=pass[btx]")
        last = "[btx]"
    graph.append(f"{last}format=yuv420p[v]")
    cmd += ["-filter_complex", ";".join(graph), "-map", "[v]", "-frames:v", str(N), "-r", str(fps),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p", out]
    run(cmd)
    return N / fps


def render_html_scene(ctx, spec, dur):
    """Render an HTML template scene (templates/<name>/index.html) to an mp4 with render_template.mjs."""
    skill = os.path.dirname(HERE)
    tpl = spec.get("template", "product")
    tdir = tpl if os.path.isabs(tpl) else os.path.join(skill, "templates", tpl)
    if not os.path.exists(os.path.join(tdir, "index.html")):
        die(f"html template not found: {tdir}")
    def absify(v):   # make relative asset paths absolute (also inside lists / objects)
        if isinstance(v, str) and v and not v.startswith(("http", "#", "/")) and os.path.exists(ctx.path(v)):
            return ctx.path(v)
        if isinstance(v, list):
            return [absify(x) for x in v]
        if isinstance(v, dict):
            return {k: absify(x) for k, x in v.items()}
        return v
    data = absify(dict(spec.get("data", {})))
    dpath = ctx.tmp("html_data", "json")
    with open(dpath, "w") as fh:
        json.dump(data, fh)
    out = ctx.tmp("html_scene", "mp4")
    r = subprocess.run(["node", os.path.join(HERE, "html", "render_template.mjs"), tdir, dpath, out,
                        "--dur", f"{dur + 0.2:.3f}", "--fps", str(ctx.fps), "--w", str(ctx.W), "--h", str(ctx.H)],
                       capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(out):
        die("html template render failed:\n" + r.stdout[-1500:] + r.stderr[-1500:])
    return out


def source_for(ctx, item, idx, role, dur=None):
    """Return (path, kind) for a hook item or scene: image, video, html template, or a generated text card."""
    if item.get("html"):
        return render_html_scene(ctx, item["html"], dur or float(item.get("duration", 3.0))), "video"
    if item.get("video"):
        return ctx.path(item["video"]), "video"
    if item.get("image"):
        return normalize_image(ctx, ctx.path(item["image"])), "image"
    if item.get("color"):  # plain / gradient background, e.g. for animated-text scenes
        out = ctx.tmp(f"{role}bg", "png")
        make_card.make_text_card(" ", out, (ctx.W, ctx.H), item["color"], item["color"])
        return out, "image"
    if item.get("text") is not None:
        bg, fg = make_card.PALETTE[idx % len(make_card.PALETTE)]
        out = ctx.tmp(f"{role}card", "png")
        make_card.make_text_card(item["text"], out, (ctx.W, ctx.H), item.get("bg", bg), item.get("fg", fg),
                                 ctx.font, item.get("uppercase", True), item.get("subtext"))
        return out, "image"
    die(f"{role} item {idx} needs 'image', 'video', 'text' or 'color': {item}")


# ------------------------------------------------------------------ main pipeline
def closing_curtain(ctx, src, cuts, items_end, hold, cc):
    """Top+bottom black bars that step further closed at every flash, fully shut at the end, then hold black."""
    color = cc.get("color", "#000000")
    # one continuous close from the first flash to the end of the last one (no stepping), then hold black.
    # `ease` > 1 starts slow and speeds up; 1 is linear. `steps: true` restores the old per-flash stepping.
    end = items_end
    if cc.get("steps"):
        ramp = max(0.04, float(cc.get("ramp", 0.12)))
        steps = list(cuts[1:]) + [end - ramp]
        n = len(steps)
        cap = float(cc.get("max_before_shut", 0.7))
        w = [cap / (n - 1)] * (n - 1) + [1 - cap] if n > 1 else [1.0]
        lvl = "+".join(f"{wk:.5f}*min(1,max(0,(t-{c:.4f})/{ramp}))" for wk, c in zip(w, steps))
    else:
        ease = float(cc.get("ease", 1.0))
        lvl = f"pow(min(1,max(0,t/{end:.4f})),{ease})"
    h = f"ceil(main_h/2*({lvl}))+if(gte(t,{end - 0.001:.4f}),4,0)"
    W, H = ctx.W, ctx.H
    o = ctx.tmp("hook_curtain", "mp4")
    fc = (f"[0:v]tpad=stop_duration={hold:.4f}:stop_mode=clone[base];"
          f"color=c={color}:s={W}x{H // 2 + 4}:r={ctx.fps}[p1];color=c={color}:s={W}x{H // 2 + 4}:r={ctx.fps}[p2];"
          f"[base][p1]overlay=x=0:y='({h})-overlay_h':eval=frame:shortest=1[t1];"
          f"[t1][p2]overlay=x=0:y='main_h-({h})':eval=frame:shortest=1,format=yuv420p[v]")
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-filter_complex", fc, "-map", "[v]", "-an",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-r", str(ctx.fps), o])
    return o


def resolve_asset_paths(ctx, specs):
    """Make effect asset paths (icon, logo, image, images, groups[].images) absolute, relative to the config."""
    for sp in specs:
        for k in ("icon", "logo", "image", "fill_image", "plates_dir"):
            if isinstance(sp.get(k), str):
                sp[k] = ctx.path(sp[k])
        if isinstance(sp.get("images"), list):
            sp["images"] = [ctx.path(p) for p in sp["images"]]
        if isinstance(sp.get("groups"), list):
            sp["groups"] = [dict(g, images=[ctx.path(p) for p in g.get("images", [])]) for g in sp["groups"]]
    return specs


def resolve_text_specs(specs, beats_rel, vis_from):
    """Resolve "beat:N" start/end values (N-th beat after the scene becomes visible, 1-based)."""
    out = []
    after = [b for b in beats_rel if b >= vis_from - 0.02]
    for sp in specs or []:
        sp = dict(sp)
        for key in ("start", "end"):
            v = sp.get(key)
            if isinstance(v, str) and v.startswith("beat:"):
                n = float(v.split(":", 1)[1])
                if not after:
                    die(f"text '{sp.get('text', '')[:20]}' uses {key}={v} but there is no song / no beats")
                k = int(n) - 1
                sp[key] = after[k] if k < len(after) else after[-1]
            elif isinstance(v, str):
                sp[key] = float(v)
        out.append(sp)
    return out


def subject_cutout(ctx, src, opts):
    """RGBA png of the scene photo's subject (people / hands / held objects) for text-behind-subject."""
    import subject as subjlib
    opts = opts if isinstance(opts, dict) else {}
    matte = opts.get("matte")
    if matte:
        mpath = ctx.path(matte)
    else:
        mpath = subjlib.subject_matte(src, ctx.tmp("matte", "png"), opts.get("mode", "auto"),
                                      int(opts.get("bright", 150)), cache_dir=ctx.build)
    from PIL import Image
    im = Image.open(src).convert("RGBA")
    im.putalpha(Image.open(mpath).convert("L").resize(im.size))
    out = ctx.tmp("subject", "png")
    im.save(out)
    return out


def resolve_mask(m, beats_rel, pl):
    if not m:
        return None
    m = dict(m) if isinstance(m, dict) else {}
    v = m.get("start", 0.15)
    if isinstance(v, str) and v.startswith("beat:"):
        after = [b for b in beats_rel if b >= pl["visible_from"] - pl["start"] - 0.02]
        k = int(float(v.split(":")[1])) - 1
        v = after[min(k, len(after) - 1)] if after else 0.15
    m["start"] = float(v)
    return m


def text_layer(ctx, specs, dur, beats_rel, period, offset, events, tag):
    """Render a scene's animated texts; append their sfx events (absolute times) to `events`."""
    try:
        els = text_fx.build_elements(specs, ctx.W, ctx.H, ctx.fps, dur, beats_rel, period, ctx.font)
    except ValueError as e:
        die(str(e))
    for el in els:
        for t, f, vol, jit in text_fx.sfx_events(el):
            events.append((offset + t, ctx.path(f), vol, jit))
    if ctx.dry:
        return None
    return text_fx.render_overlay(els, ctx.W, ctx.H, ctx.fps, dur, ctx.tmp(f"{tag}_text", "mov"))


def build(cfg_path, dry_run=False):
    cfg_path = os.path.abspath(cfg_path)
    with open(cfg_path) as fh:
        cfg = json.load(fh)
    ctx = Ctx(cfg, os.path.dirname(cfg_path))
    ctx.dry = dry_run
    text_fx.load_plugins([ctx.path(d) for d in cfg.get("text_effects_dirs", [])])
    text_events = []
    fps = ctx.fps
    hook = cfg.get("hook") or {}
    scenes = cfg.get("scenes") or []
    audio = cfg.get("audio") or {}
    items = hook.get("items") or []
    if not items and not scenes:
        die("config needs hook.items and/or scenes")

    # ---------- hook timing (frame-quantised so cuts land exactly on frames)
    item_frames = max(2, round(float(hook.get("item_duration", 0.3)) * fps))
    flash_frames = 2 if hook.get("flash") else 0
    hook_cuts, t = [], 0.0
    for i in range(len(items)):
        hook_cuts.append(round(t, 4))
        t += item_frames / fps + (flash_frames / fps if i < len(items) - 1 else 0)
    items_end = t
    cc = hook.get("closing_curtain")
    if cc and not isinstance(cc, dict):
        cc = {}
    cc_hold = round(float(cc.get("hold", 0.4)) * fps) / fps if (cc is not None and items) else 0.0
    L0 = t + cc_hold

    trans = [transition_of(s.get("transition")) for s in scenes]
    if not items:  # no hook: first scene has nothing to transition from
        trans[0] = ("cut", 0.0, None)
    d1 = trans[0][1] if scenes else 0.0
    hook_end = L0 - d1 / 2  # visual moment the story takes over

    # ---------- song + beats
    song = ctx.path(audio.get("song"))
    song_start = float(audio.get("song_start", 0))
    enters = str(audio.get("song_enters", "after_hook" if items else "start"))
    entry = hook_end if (enters == "after_hook" and items) else 0.0
    late_entry = enters.startswith("scene:")   # song starts at a later scene; a beat bed / silence before it
    reel_beats, period = [], None
    if song:
        if not os.path.exists(song):
            die(f"song not found: {song}")
        info = beatlib.detect(song, song_start, 120)
        period = info["period"]
        bed_cfg = audio.get("beat_bed")
        if late_entry and bed_cfg and bed_cfg != "synth":
            # the beat bed sets the grid before the song (its own tempo and phase)
            binfo = beatlib.detect(ctx.path(bed_cfg), 0, 30)
            period = binfo["period"]
            b0 = binfo["beats"][0] if binfo["beats"] else 0.0
            reel_beats = [b0 + k * period for k in range(int(600 / period))]
            print(f"beat bed: {os.path.basename(bed_cfg)}  ~{binfo['bpm']} bpm sets the grid before the song")
        elif late_entry:   # a steady grid at the song's tempo keeps everything before the song on the beat
            reel_beats = [k * period for k in range(int(600 / period))]
        else:
            reel_beats = [entry + b for b in info["beats"]]
        print(f"song: {os.path.basename(song)}  ~{info['bpm']} bpm  (beat every {period:.2f}s)"
              + (f"  enters at {enters}" if late_entry else ""))
    sync = bool(audio.get("sync_to_beats", True)) and bool(reel_beats)

    # ---------- scene timing, optionally snapped to beats
    plan, start = [], (L0 - d1 if items else 0.0)
    for i, sc in enumerate(scenes):
        d_in = trans[i][1]
        d_out = trans[i + 1][1] if i + 1 < len(scenes) else 0.0
        if sc.get("beats") and period:
            L = float(sc["beats"]) * period
        else:
            L = float(sc.get("duration", 2.5))
        cut = start + L - d_out / 2
        if sync and sc.get("snap", True):
            vis_start = start + d_in / 2
            ok = [b for b in reel_beats if b - vis_start >= 0.6]
            if ok:
                cut = min(ok, key=lambda b: abs(b - cut))
        L = max(cut - start + d_out / 2, d_in + d_out + 0.3)
        L = round(L * fps) / fps
        plan.append({"index": i, "section": sc.get("section", ""), "start": round(start, 3),
                     "length": round(L, 3), "visible_from": round(start + d_in / 2, 3),
                     "visible_to": round(start + L - d_out / 2, 3), "transition_in": (sc.get("transition") or {}).get("type", "cut") if isinstance(sc.get("transition"), dict) else (sc.get("transition") or "cut")})
        start = start + L - d_out
    total = (plan[-1]["start"] + plan[-1]["length"]) if plan else L0
    if late_entry and plan:
        n = min(len(plan) - 1, max(0, int(enters.split(":")[1])))
        entry = plan[n]["visible_from"]
    song_end = total
    until = str(audio.get("song_until", ""))
    if until.startswith("scene:") and plan:   # song stops when scene N begins (e.g. before a keyboard reveal)
        n = min(len(plan) - 1, max(0, int(until.split(":")[1])))
        song_end = plan[n]["visible_from"]

    timeline = {"hook": {"length": round(L0, 3), "items": len(items), "item_duration": item_frames / fps,
                         "cuts": hook_cuts}, "hook_end": round(hook_end, 3), "song_entry": round(entry, 3),
                "scenes": plan, "total": round(total, 3), "beat_sync": sync}
    with open(os.path.join(ctx.build, "timeline.json"), "w") as fh:
        json.dump(timeline, fh, indent=2)
    print_timeline(timeline)
    if dry_run:
        for i, (sc, pl) in enumerate(zip(scenes, plan)):
            if sc.get("texts"):
                local = [b - pl["start"] for b in reel_beats]
                specs = resolve_text_specs(sc["texts"], local, pl["visible_from"] - pl["start"])
                n0 = len(text_events)
                text_layer(ctx, specs, pl["length"], local, period, pl["start"], text_events, f"scene{i}")
                fx = [f"sentence:{s['sentence']}" if s.get("sentence") else f"effect:{s['effect']}" if s.get("effect") else
                      f"{s.get('in', '-')}/{s.get('loop', '-')}/{s.get('out', '-')}" for s in specs]
                print(f"  scene{i} texts: {len(specs)}  effects: {'; '.join(map(str, fx))}  sfx hits: {len(text_events) - n0}")
        return timeline

    # ---------- render hook
    clips = []
    if items:
        parts = []
        white = None
        if flash_frames:
            white = make_card.make_text_card(" ", ctx.tmp("white", "png"), (ctx.W, ctx.H), "#FFFFFF", "#FFFFFF")
        for i, it in enumerate(items):
            src, kind = source_for(ctx, it, i, "hook")
            p = ctx.tmp("hook", "mp4")
            render_clip(ctx, src, p, item_frames / fps, it.get("motion", hook.get("motion", "punch")),
                        float(hook.get("motion_amount", 0.15)), it.get("captions"), kind, it.get("video_start", 0))
            parts.append(p)
            if white and i < len(items) - 1:
                w = ctx.tmp("flash", "mp4")
                render_clip(ctx, white, w, flash_frames / fps)
                parts.append(w)
        lst = ctx.tmp("hooklist", "txt")
        with open(lst, "w") as fh:
            fh.writelines(f"file '{p}'\n" for p in parts)
        hook_mp4 = ctx.tmp("hook_full", "mp4")
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", hook_mp4])
        if hook.get("overlay_text"):
            png = make_card.make_caption(hook["overlay_text"], ctx.tmp("hookcap", "png"), (ctx.W, ctx.H),
                                         hook.get("overlay_style", "box"), hook.get("overlay_position", "top"),
                                         ctx.font)
            o = ctx.tmp("hook_txt", "mp4")
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", hook_mp4, "-i", png, "-filter_complex",
                 "[0:v][1:v]overlay=0:0,format=yuv420p[v]", "-map", "[v]", "-c:v", "libx264", "-preset",
                 "veryfast", "-crf", "17", o])
            hook_mp4 = o
        if hook.get("texts"):
            local = [b for b in reel_beats if b < items_end]
            specs = resolve_text_specs(hook["texts"], local, 0.0)
            mov = text_layer(ctx, specs, items_end, local, period, 0.0, text_events, "hook")
            o = ctx.tmp("hook_fx", "mp4")
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", hook_mp4, "-i", mov, "-filter_complex",
                 "[1:v]format=rgba[t];[0:v][t]overlay=0:0:eof_action=pass,format=yuv420p[v]", "-map", "[v]",
                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", o])
            hook_mp4 = o
        if cc is not None:
            hook_mp4 = closing_curtain(ctx, hook_mp4, hook_cuts, items_end, cc_hold, cc)
        clips.append((hook_mp4, L0))

    # ---------- render scenes
    for i, (sc, pl) in enumerate(zip(scenes, plan)):
        src, kind = source_for(ctx, sc, i, "scene", pl["length"])
        motion = sc.get("motion", "zoom_in" if kind == "image" else "none")
        pulse = None
        if motion == "pulse":
            per = period or 0.5
            local = [b - pl["start"] for b in reel_beats if b >= pl["start"]] or [0.0]
            pulse = (per, local[0] % per)
        mov = bmov = subj = None
        if sc.get("texts"):
            local = [b - pl["start"] for b in reel_beats]
            specs = resolve_asset_paths(ctx, resolve_text_specs(sc["texts"], local, pl["visible_from"] - pl["start"]))
            for sp in specs:  # let sentence styles fill letters with the scene photo, matching its motion
                if kind == "image":
                    sp.setdefault("_scene_image", src)
                    sp.setdefault("_scene_motion", [motion, float(sc.get("motion_amount", 0.10)), pl["length"]])
            front = [sp for sp in specs if not sp.get("behind")]
            back = [sp for sp in specs if sp.get("behind")]
            if front:
                mov = text_layer(ctx, front, pl["length"], local, period, pl["start"], text_events, f"scene{i}")
            if back:
                bmov = text_layer(ctx, back, pl["length"], local, period, pl["start"], text_events, f"scene{i}b")
                if kind == "image" and not dry_run:
                    subj = subject_cutout(ctx, src, sc.get("subject", {}))
        p = ctx.tmp(f"scene{i}", "mp4")
        render_clip(ctx, src, p, pl["length"], motion, float(sc.get("motion_amount", 0.10)), sc.get("captions"),
                    kind, float(sc.get("video_start", 0)), pulse, sc.get("caption_style"), sc.get("caption_position"),
                    mov, resolve_mask(sc.get("mask"), [b - pl["start"] for b in reel_beats], pl), bmov, subj)
        clips.append((p, pl["length"]))

    # ---------- assemble video with transitions
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for p, _ in clips:
        cmd += ["-i", p]
    g = [f"[{k}:v]fps={fps},settb=AVTB,format=yuv420p[n{k}]" for k in range(len(clips))]
    cur, curlen = "[n0]", clips[0][1]
    trans_list = trans if items else trans[1:]
    for k in range(1, len(clips)):
        t_name, d, _ = trans_list[k - 1]
        if t_name == "cut":
            g.append(f"{cur}[n{k}]concat=n=2:v=1:a=0[x{k}]")
            curlen += clips[k][1]
        else:
            tr = (f"transition=custom:expr='{t_name[7:]}'" if t_name.startswith("custom:")
                  else f"transition={t_name}")
            g.append(f"{cur}[n{k}]xfade={tr}:duration={d:.3f}:offset={curlen - d:.3f}[x{k}]")
            curlen += clips[k][1] - d
        cur = f"[x{k}]"
    g.append(f"{cur}format=yuv420p[vout]")

    # ---------- audio
    a_in = len(clips)
    mix = []

    def add_input(args):
        nonlocal a_in
        cmd.extend(args)
        a_in += 1
        return a_in - 1

    fmt = "aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo"
    bed = ctx.path(hook.get("bed_sfx"))
    if items and bed:
        k = add_input(["-stream_loop", "-1", "-i", bed])
        g.append(f"[{k}:a]{fmt},atrim=end={hook_end:.3f},afade=t=out:st={max(0, hook_end - 0.15):.3f}:d=0.15,"
                 f"volume={hook.get('bed_volume', 1.0)}[abed]")
        mix.append("[abed]")
    cut_sfx = ctx.path(hook.get("cut_sfx"))
    if items and cut_sfx:
        k = add_input(["-i", cut_sfx])
        n = len(hook_cuts)
        g.append(f"[{k}:a]{fmt},volume={hook.get('cut_volume', 0.8)},asplit={n}" + "".join(f"[cs{j}]" for j in range(n)))
        for j, ct in enumerate(hook_cuts):
            g.append(f"[cs{j}]adelay={int(ct * 1000)}:all=1[cd{j}]")
            mix.append(f"[cd{j}]")
    # whoosh/boom on transitions: centred slightly before the visual cut
    boundaries = ([hook_end] if items else []) + [p["visible_to"] for p in plan[:-1]]
    for j, (tr, b) in enumerate(zip(trans if items else trans[1:], boundaries)):
        sfx = ctx.path(tr[2])
        if sfx:
            k = add_input(["-i", sfx])
            lead = min(0.35, (probe_duration(sfx) or 0.6) * 0.5)
            g.append(f"[{k}:a]{fmt},volume={audio.get('transition_sfx_volume', 0.9)},"
                     f"adelay={int(max(0, b - lead) * 1000)}:all=1[ts{j}]")
            mix.append(f"[ts{j}]")
    # text-effect sfx (key clicks per typed char, pops per word, boom on slam ...), grouped per file
    by_file = {}
    for t, f, vol, jit in text_events:
        if 0 <= t < total:
            by_file.setdefault(f, []).append((t, vol, jit))
    rnd = __import__("random").Random(7)
    for fi, (f, hits) in enumerate(by_file.items()):
        if not os.path.exists(f):
            die(f"text sfx not found: {f}")
        k = add_input(["-i", f])
        n = len(hits)
        g.append(f"[{k}:a]{fmt},asplit={n}" + "".join(f"[tx{fi}_{j}]" for j in range(n)))
        for j, (t, vol, jit) in enumerate(hits):
            v = vol * (1 - rnd.uniform(0, jit))
            g.append(f"[tx{fi}_{j}]volume={v:.3f},adelay={int(t * 1000)}:all=1[txd{fi}_{j}]")
            mix.append(f"[txd{fi}_{j}]")
    bed = audio.get("beat_bed")
    if bed and period:
        # steady beat under everything before the song (kick on every beat, hat off-beat, clap on 2 & 4)
        until = entry if (late_entry and song) else total
        bu = str(audio.get("beat_bed_until", ""))
        if bu.startswith("scene:") and plan:   # bed stops when scene N begins
            until = plan[min(len(plan) - 1, max(0, int(bu.split(":")[1])))]["visible_from"]
        if bed == "synth":
            P = period
            expr = (f"0.9*sin(2*PI*(48+110*exp(-mod(t,{P})*30))*mod(t,{P}))*exp(-mod(t,{P})*9)"
                    f"+0.16*(random(0)*2-1)*exp(-mod(t+{P / 2},{P})*70)"
                    f"+0.32*(random(1)*2-1)*exp(-mod(t-{P},{2 * P})*28)*gte(t,{P})")
            bed_path = ctx.tmp("beatbed", "wav")
            run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                 f"aevalsrc='{expr}':s=44100:d={until + 1:.3f}", "-ac", "2", bed_path])
        else:
            bed_path = ctx.path(bed)
        k = add_input(["-stream_loop", "-1", "-i", bed_path])
        bf = float(audio.get("beat_bed_fade", 0.06))      # fade-out length
        tail = float(audio.get("beat_bed_tail", 0.0))     # let the fade run on past the stop point
        end_t = min(total, until + tail)
        g.append(f"[{k}:a]{fmt},atrim=end={end_t:.3f},volume={audio.get('beat_bed_volume', 0.45)},"
                 f"afade=t=out:st={max(0, end_t - bf):.3f}:d={bf:.3f}[abed2]")
        mix.append("[abed2]")
    if song:
        k = add_input(["-ss", str(song_start), "-i", song])
        span = max(0.1, song_end - entry)
        fade = min(float(audio.get("fade_out", 1.0)), span)
        vol = audio.get("song_volume", 1.0)
        duck = ""
        if entry == 0 and items:
            duck = f",volume='if(lt(t,{hook_end:.3f}),{audio.get('duck_under_hook', 0.3)},1)':eval=frame"
        g.append(f"[{k}:a]{fmt},atrim=end={span:.3f},asetpts=PTS-STARTPTS,volume={vol}{duck},"
                 f"afade=t=in:d={float(audio.get('song_fade_in', 0.04)):.3f},afade=t=out:st={max(0, span - fade):.3f}:d={fade:.3f},"
                 f"adelay={int(entry * 1000)}:all=1[asong]")
        mix.append("[asong]")
    if not mix:
        k = add_input(["-f", "lavfi", "-t", f"{total:.3f}", "-i", "anullsrc=r=44100:cl=stereo"])
        mix.append(f"[{k}:a]")
    g.append("".join(mix) + f"amix=inputs={len(mix)}:normalize=0:duration=longest:dropout_transition=0,"
             f"apad=whole_dur={total:.3f},atrim=end={total:.3f},alimiter=limit=0.95[aout]")

    os.makedirs(os.path.dirname(ctx.out), exist_ok=True)
    cmd += ["-filter_complex", ";".join(g), "-map", "[vout]", "-map", "[aout]", "-t", f"{total:.3f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-r", str(fps),
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", ctx.out]
    run(cmd)
    contact = contact_sheet(ctx, timeline)
    print(json.dumps({"output": ctx.out, "duration": probe_duration(ctx.out), "contact_sheet": contact,
                      "timeline": os.path.join(ctx.build, "timeline.json")}, indent=2))
    if not cfg.get("keep_build", False):
        for f in os.listdir(ctx.build):
            if f.endswith((".mp4", ".txt", ".mov")):
                os.remove(os.path.join(ctx.build, f))
    return timeline


def print_timeline(tl):
    print(f"hook   0.00 - {tl['hook']['length']:.2f}s  ({tl['hook']['items']} flashes x {tl['hook']['item_duration']:.2f}s)")
    for p in tl["scenes"]:
        print(f"scene{p['index']:<2} {p['visible_from']:5.2f} - {p['visible_to']:5.2f}s  [{p['section']}] in:{p['transition_in']}")
    print(f"total  {tl['total']:.2f}s   song enters at {tl['song_entry']:.2f}s   beat-sync={'on' if tl['beat_sync'] else 'off'}")


def contact_sheet(ctx, tl):
    """One frame per hook flash (first 4) and per scene midpoint, tiled with timestamps — for a quick visual check."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return None
    times = [c + tl["hook"]["item_duration"] / 2 for c in tl["hook"]["cuts"][:4]]
    times += [(p["visible_from"] + p["visible_to"]) / 2 for p in tl["scenes"]]
    thumbs = []
    for t in times:
        f = ctx.tmp("frame", "jpg")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.3f}", "-i", ctx.out, "-frames:v", "1",
                        "-vf", "scale=270:-2", f], capture_output=True)
        if os.path.exists(f):
            im = Image.open(f).convert("RGB")
            ImageDraw.Draw(im).text((8, 8), f"{t:.2f}s", fill=(255, 255, 0))
            thumbs.append(im)
            os.remove(f)
    if not thumbs:
        return None
    cols = min(6, len(thumbs))
    rows = (len(thumbs) + cols - 1) // cols
    tw, th = thumbs[0].size
    sheet = Image.new("RGB", (cols * tw, rows * th), (20, 20, 20))
    for i, im in enumerate(thumbs):
        sheet.paste(im, ((i % cols) * tw, (i // cols) * th))
    out = os.path.splitext(ctx.out)[0] + "_contact.jpg"
    sheet.save(out, quality=85)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("config", nargs="?")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--list-effects", action="store_true")
    a = ap.parse_args()
    if a.list_effects:
        print("transitions (crisp custom):", ", ".join(sorted(CUSTOM)))
        print("transitions (friendly):", ", ".join(sorted(TRANSITIONS)))
        print("transitions (raw ffmpeg xfade):", ", ".join(sorted(XFADE)))
        print("motions:", ", ".join(MOTIONS))
        text_fx.load_plugins()
        for kind in ("in", "loop", "out"):
            print(f"text effects ({kind}):", ", ".join(n for k, n, _, _ in text_fx.describe() if k == kind))
        return
    if not a.config:
        ap.error("config path required")
    if not shutil.which("ffmpeg"):
        die("ffmpeg not found on PATH")
    build(a.config, a.dry_run)


if __name__ == "__main__":
    main()
