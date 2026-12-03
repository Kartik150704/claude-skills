#!/usr/bin/env python3
"""video-generator pipeline v2

Commands: characters | make-character | voices | voice | music | images | assemble | status

Run from the project root (the folder that contains characters/ and .env).
"""
import argparse
import concurrent.futures as cf
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

IMG_EXT = {".png", ".jpg", ".jpeg", ".webp"}
ASPECT_SIZE = {"16:9": (1920, 1080), "9:16": (1080, 1920), "1:1": (1080, 1080), "4:3": (1440, 1080), "4:5": (1080, 1350)}
DEFAULT_VOICE = {"provider": "elevenlabs", "voice_id": "zls5CqZjXrhnFftrAPoh",
                 "name": "Aarush - Intense Horror Storyteller", "model": "eleven_v3"}
FFMPEG_FULL = "/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg"
EL_API = "https://api.elevenlabs.io"

QUALITY_RULES = (
    "Make it look like a frame from a high-budget animated film, NOT generic stock art: "
    "a specific, story-driven composition; characters ACTING with clear, exaggerated-but-believable "
    "facial expressions and body language that sell the emotion of the moment; rich, specific "
    "environment details (props, clutter, signage shapes without readable text, time of day, weather); "
    "motivated cinematic lighting with depth (foreground / midground / background); "
    "strong focal point, purposeful negative space."
)


# ---------------------------------------------------------------- helpers
def die(msg):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def load_script(proj: Path):
    p = proj / "script.json"
    if not p.exists():
        die(f"{p} not found")
    return json.loads(p.read_text())


def save_script(proj: Path, data):
    (proj / "script.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def tag(scene):
    return f"scene_{int(scene['id']):02d}"


def shots_of(scene):
    """v2 scenes have `shots`; v1 scenes have a single `visual`."""
    if scene.get("shots"):
        return scene["shots"]
    return [{"visual": scene.get("visual", ""), "shot": scene.get("shot", "medium shot"),
             "characters": scene.get("characters", [])}]


def shot_tag(scene, i):
    return f"{tag(scene)}_{i + 1}"


def pick_scenes(data, only):
    scenes = data.get("scenes", [])
    if only:
        scenes = [s for s in scenes if int(s["id"]) in only]
        if not scenes:
            die(f"no scene with id {only}")
    return scenes


def media_duration(path: Path) -> float:
    out = subprocess.run(["afinfo", str(path)], capture_output=True, text=True).stdout
    m = re.search(r"estimated duration:\s*([\d.]+)", out)
    if m:
        return float(m.group(1))
    if shutil.which("ffprobe"):
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                              "-of", "default=nw=1:nk=1", str(path)], capture_output=True, text=True).stdout
        return float(out.strip())
    die(f"could not read duration of {path}")


def load_env():
    env = dict(os.environ)
    for p in (Path.cwd() / ".env", Path.cwd().parent / ".env"):
        if p.exists():
            for line in p.read_text().splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    env.setdefault(k.strip().removeprefix("export ").strip(), v.strip().strip('"').strip("'"))
    return env


def el_key():
    env = load_env()
    for k in ("ELEVEN_LABS_API_KEY", "ELEVENLABS_API_KEY", "XI_API_KEY"):
        if env.get(k):
            return env[k]
    die("ElevenLabs API key not found. Put ELEVEN_LABS_API_KEY=... in .env (project root).")


def el_request(path, body=None, method=None, accept="application/json"):
    req = urllib.request.Request(EL_API + path, method=method or ("POST" if body is not None else "GET"),
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"xi-api-key": el_key(), "Content-Type": "application/json",
                                          "Accept": accept})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        die(f"ElevenLabs {path}: HTTP {e.code} {e.read().decode(errors='replace')[:500]}")


def to_wav(src: Path, dst: Path):
    subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16@48000", "-c", "2", str(src), str(dst)], check=True)


def ffmpeg_bin(need_subs=False):
    cands = [FFMPEG_FULL, shutil.which("ffmpeg")]
    cands = [c for c in cands if c and Path(c).exists()]
    if not cands:
        die("ffmpeg not found. Install it: brew install ffmpeg-full  (includes libass for captions)")
    if not need_subs:
        return cands[0]
    for c in cands:
        out = subprocess.run([c, "-hide_banner", "-filters"], capture_output=True, text=True).stdout
        if re.search(r"\ssubtitles\s", out):
            return c
    return None


# ---------------------------------------------------------------- characters
def find_characters(root: Path):
    chars = {}
    cdir = root / "characters"
    if not cdir.is_dir():
        return chars
    for entry in sorted(cdir.iterdir()):
        if entry.name.startswith("."):
            continue
        if entry.is_dir():
            imgs = sorted(p for p in entry.iterdir() if p.suffix.lower() in IMG_EXT)
            descs = [p for p in entry.iterdir() if p.suffix.lower() in {".md", ".txt"}]
            chars[entry.name] = {
                "refs": [str(p.relative_to(root)) for p in imgs],
                "notes": "\n".join(p.read_text().strip() for p in descs),
            }
        elif entry.suffix.lower() in IMG_EXT:
            c = chars.setdefault(entry.stem, {"refs": [], "notes": ""})
            c["refs"].append(str(entry.relative_to(root)))
    for entry in cdir.iterdir():
        if entry.is_file() and entry.suffix.lower() in {".md", ".txt"} and entry.stem in chars:
            chars[entry.stem]["notes"] = entry.read_text().strip()
    return chars


def cmd_characters(args):
    chars = find_characters(Path.cwd())
    if not chars:
        print("No characters found. Create some with: pipeline.py make-character <Name> --desc '...'\n"
              "or add characters/<Name>/ folders with reference images (+ optional description.md).")
        return
    print(json.dumps(chars, indent=2, ensure_ascii=False))


def run_codex_image(prompt, out: Path, refs, log_path: Path):
    """Ask Codex to generate one image and save it to `out`. Returns (ok, info)."""
    cmd = ["codex", "exec", "--skip-git-repo-check", "--ephemeral", "-s", "workspace-write",
           "-C", str(out.parent), "--enable", "image_generation"]
    for r in refs:
        cmd += ["-i", r]
    cmd += ["--", prompt]
    t0 = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    log = r.stdout + "\n--- stderr ---\n" + r.stderr
    log_path.write_text(log)
    if not out.exists():
        found = re.findall(r"(/[^\s'\"]*generated_images/[^\s'\"]+\.png)", log)
        cands = [Path(p) for p in found if Path(p).exists() and Path(p).stat().st_mtime >= t0 - 5]
        if cands:
            shutil.copy(cands[-1], out)
    if out.exists():
        return True, f"{out} ({time.time() - t0:.0f}s)"
    return False, f"no image produced (exit {r.returncode}); see {log_path.name}"


def cmd_make_character(args):
    if not shutil.which("codex"):
        die("codex CLI not found on PATH")
    cdir = (Path.cwd() / "characters" / args.name).resolve()
    cdir.mkdir(parents=True, exist_ok=True)
    out = cdir / f"{args.name.lower()}_sheet.png"
    if out.exists() and not args.force:
        die(f"{out} exists (use --force to regenerate)")
    if out.exists():
        out.unlink()
    refs = [str(Path(r).resolve()) for r in (args.ref or [])]
    prompt = "\n".join([
        "Use your built-in image generation tool to create ONE character design reference sheet.",
        f"Art style: {args.style}",
        "Landscape 16:9 sheet on a plain warm-neutral background, professional animation model sheet.",
        f"Character: {args.name}. {args.desc}",
        "Make the design MEMORABLE and specific: a distinctive silhouette, a signature outfit with a clear "
        "color palette, 1-2 unique features (hairstyle, accessory, posture, facial trait) that read instantly "
        "at thumbnail size, and personality visible in the pose.",
        "Layout: left half = full-body turnaround (front, three-quarter, side, back) in the SAME outfit; "
        "right half = a large front-facing head-and-shoulders portrait on top, and below it a row of 6 "
        "facial-expression close-ups (neutral, happy/laughing, angry, sad, shocked, smug/confident).",
        "Identical face, hair, skin tone, body type and outfit in every view.",
        "No text, labels, names, captions or watermarks anywhere.",
        "" if not refs else "Base the character's face and look on the attached reference image(s).",
        f"After the image is generated, copy the PNG to exactly this path: {out}",
        "Do not create any other files. Reply with only the final path.",
    ])
    (cdir / "sheet.prompt.txt").write_text(prompt)
    (cdir / "description.md").write_text(f"# {args.name}\n\n{args.desc}\n\nStyle: {args.style}\n")
    ok, info = run_codex_image(prompt, out, refs, cdir / "sheet.codex.log")
    print(("ok    " if ok else "error ") + info)
    if not ok:
        sys.exit(2)


# ---------------------------------------------------------------- voices
def cmd_voices(args):
    q = {"page_size": str(args.limit), "sort": "usage_character_count_1y"}
    if args.search:
        q["search"] = args.search
    if args.language:
        q["language"] = args.language
    data = json.loads(el_request("/v1/shared-voices?" + urllib.parse.urlencode(q)))
    for v in data.get("voices", []):
        print(f"{v['voice_id']} | {v['name']} | {v.get('gender')} {v.get('age')} | {v.get('use_case')} | "
              f"{(v.get('description') or '')[:90]}")


# ---------------------------------------------------------------- voice
def voice_cfg(data):
    v = data.get("voice")
    if isinstance(v, dict):
        return {**DEFAULT_VOICE, **v}
    if isinstance(v, str) and v and not v.startswith("elevenlabs"):
        return {"provider": "say", "name": v}
    return dict(DEFAULT_VOICE)


def cmd_voice(args):
    proj = Path(args.project)
    data = load_script(proj)
    vc = voice_cfg(data)
    adir = proj / "audio"
    adir.mkdir(parents=True, exist_ok=True)
    for s in pick_scenes(data, args.scene):
        wav = adir / f"{tag(s)}.wav"
        if wav.exists() and not args.force:
            s["duration"] = round(media_duration(wav), 2)
            print(f"skip  {wav.name} ({s['duration']}s)")
            continue
        text = (s.get("tts") or s["narration"]).strip()
        if vc["provider"] == "elevenlabs":
            body = {"text": text, "model_id": vc.get("model", "eleven_v3")}
            settings = vc.get("settings") or ({"stability": 0.5, "similarity_boost": 0.8}
                                              if body["model_id"] == "eleven_v3" else
                                              {"stability": 0.45, "similarity_boost": 0.8, "style": 0.35,
                                               "use_speaker_boost": True})
            body["voice_settings"] = settings
            raw = adir / f"{tag(s)}.mp3"
            raw.write_bytes(el_request(f"/v1/text-to-speech/{vc['voice_id']}?output_format=mp3_44100_128",
                                       body, accept="audio/mpeg"))
        else:
            raw = adir / f"{tag(s)}.aiff"
            r = subprocess.run(["say", "-v", vc["name"], "-r", str(data.get("rate", 170)), "-o", str(raw),
                                re.sub(r"\[[^\]]+\]\s*", "", text)], capture_output=True, text=True)
            if r.returncode != 0:
                die(f"say failed for scene {s['id']}: {r.stderr.strip()}")
        to_wav(raw, wav)
        s["duration"] = round(media_duration(wav), 2)
        print(f"voice {wav.name} ({s['duration']}s)")
    save_script(proj, data)
    print(f"total narration: {sum(s.get('duration', 0) for s in data['scenes']):.1f}s")


# ---------------------------------------------------------------- music
def cmd_music(args):
    proj = Path(args.project)
    data = load_script(proj)
    m = data.get("music") or {}
    prompt = args.prompt or m.get("prompt")
    if not prompt:
        die('add "music": {"prompt": "..."} to script.json or pass --prompt')
    out = proj / "audio" / "music.mp3"
    if out.exists() and not args.force:
        print(f"skip  {out}")
        return
    total = sum(s.get("duration", 10) + 0.5 for s in data["scenes"]) + 3
    length = int(min(max(total, 15), 300) * 1000)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(el_request("/v1/music", {"prompt": prompt, "music_length_ms": length,
                                             "force_instrumental": True}, accept="audio/mpeg"))
    print(f"music {out} ({length / 1000:.0f}s)")


# ---------------------------------------------------------------- images
def build_prompt(data, s, shot, idx, n_shots, out_path: Path, ref_map):
    aspect = data.get("aspect", "16:9")
    orient = {"16:9": "landscape", "9:16": "vertical/portrait", "1:1": "square"}.get(aspect, "")
    lines = [
        "Use your built-in image generation tool to create ONE image: a single shot from an illustrated "
        "story video.",
        "",
        f"Art style (keep identical across every shot of the video): {data.get('style', 'cinematic digital illustration')}",
        f"Aspect ratio: {aspect} {orient}".strip(),
        f"Quality bar: {QUALITY_RULES}",
        "",
    ]
    if data.get("world"):
        lines += [f"World / setting continuity: {data['world']}", ""]
    names = shot.get("characters", [])
    if names:
        lines.append("Characters in this shot. Each MUST match their attached reference image(s) exactly: "
                     "same face, hair, skin tone, body type, outfit and colors. Ignore any text or layout "
                     "in the reference sheets; use them only for the character's look.")
        for n in names:
            c = data.get("characters", {}).get(n, {})
            refs = ref_map.get(n, [])
            ref_txt = f" [reference image(s): {', '.join(Path(r).name for r in refs)}]" if refs else ""
            pers = f" Personality: {c['personality']}." if c.get("personality") else ""
            lines.append(f"- {n}: {c.get('description', '')}.{pers}{ref_txt}")
        lines.append("")
    else:
        lines.append("No recurring characters in this shot (environment, objects, extras or symbolic imagery only).\n")
    lines += [
        f"Shot {idx + 1} of {n_shots} in this scene.",
        f"Visual: {shot['visual']}",
        f"Camera: {shot.get('shot', 'medium shot')}",
    ]
    if shot.get("mood"):
        lines.append(f"Mood / lighting: {shot['mood']}")
    lines += [
        f"Narration over this scene (context only, do NOT render as text): {s['narration']}",
        "",
        "Hard rules: no readable text, letters, captions, subtitles, speech bubbles, logos or watermarks. "
        "Natural anatomy, correct number of fingers and limbs. Full-bleed, no borders, no panels/collage "
        "unless the visual explicitly asks for a split frame.",
        "",
        f"After the image is generated, copy the generated PNG file to exactly this path: {out_path}",
        "Do not create any other files. Reply with only the final path.",
    ]
    return "\n".join(lines)


def gen_shot(proj: Path, data, s, idx, force):
    root = Path.cwd()
    img_dir = (proj / "images").resolve()
    shots = shots_of(s)
    shot = shots[idx]
    st = shot_tag(s, idx)
    out = img_dir / f"{st}.png"
    if out.exists() and not force:
        return st, "skip", str(out)
    if out.exists():
        out.unlink()
    ref_map, refs = {}, []
    for n in shot.get("characters", []):
        c = data.get("characters", {}).get(n)
        if c is None:
            return st, "error", f"character '{n}' not in script.json characters"
        rs = [str((root / r).resolve()) for r in c.get("refs", [])][:2]
        missing = [r for r in rs if not Path(r).exists()]
        if missing:
            return st, "error", f"missing reference image(s): {missing}"
        ref_map[n] = rs
        refs += rs
    prompt = build_prompt(data, s, shot, idx, len(shots), out, ref_map)
    (img_dir / f"{st}.prompt.txt").write_text(prompt)
    ok, info = run_codex_image(prompt, out, refs, img_dir / f"{st}.codex.log")
    return st, "ok" if ok else "error", info


def cmd_images(args):
    if not shutil.which("codex"):
        die("codex CLI not found on PATH")
    proj = Path(args.project)
    data = load_script(proj)
    (proj / "images").mkdir(parents=True, exist_ok=True)
    jobs = []
    for s in pick_scenes(data, args.scene):
        for i in range(len(shots_of(s))):
            if args.shot and (i + 1) not in args.shot:
                continue
            jobs.append((s, i))
    print(f"{len(jobs)} shot(s) to render")
    failed = []
    with cf.ThreadPoolExecutor(max_workers=max(1, args.parallel)) as ex:
        futs = [ex.submit(gen_shot, proj, data, s, i, args.force) for s, i in jobs]
        for f in cf.as_completed(futs):
            st, status, info = f.result()
            print(f"{st}: {status:5} {info}", flush=True)
            if status == "error":
                failed.append(st)
    if failed:
        print(f"FAILED: {sorted(failed)}  (retry with --scene N --shot K --force)")
        sys.exit(2)


# ---------------------------------------------------------------- assemble
def srt_time(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def ass_time(t):
    h, r = divmod(t, 3600)
    m, s = divmod(r, 60)
    return f"{int(h)}:{int(m):02}:{s:05.2f}"


def caption_chunks(text, n):
    out, cur = [], []
    for w in text.split():
        cur.append(w)
        if len(cur) >= n or re.search(r"[.!?,;:]$|\.\.\.$|।$", w):
            out.append(" ".join(cur))
            cur = []
    if cur:
        out.append(" ".join(cur))
    return out


def motion_filter(kind, frames, W, H, fps):
    base = f"scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2}"
    p = f"(on/{max(frames - 1, 1)})"
    cx, cy = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    z, x, y = {
        "in": (f"1+0.15*{p}", cx, cy),
        "out": (f"1.15-0.15*{p}", cx, cy),
        "right": ("1.15", f"(iw-iw/zoom)*{p}", cy),
        "left": ("1.15", f"(iw-iw/zoom)*(1-{p})", cy),
        "up": ("1.15", cx, f"(ih-ih/zoom)*(1-{p})"),
        "punch": (f"1.05+0.25*{p}", cx, cy),
    }.get(kind, (f"1+0.15*{p}", cx, cy))
    return f"{base},zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s={W}x{H}:fps={fps}"


def cmd_assemble(args):
    ff = ffmpeg_bin()
    proj = Path(args.project)
    data = load_script(proj)
    W, H = ASPECT_SIZE.get(data.get("aspect", "16:9"), (1920, 1080))
    fps, pad = args.fps, args.pad
    vdir = proj / "video"
    shot_dir = vdir / "shots"
    shot_dir.mkdir(parents=True, exist_ok=True)
    cycle = ["in", "right", "out", "left", "in", "up"]
    clips, scene_lens, srt, ass_events = [], [], [], []
    t, k = 0.0, 0
    cap = data.get("captions", {}) if isinstance(data.get("captions"), dict) else {}
    words_per = cap.get("words", 4)
    highlight = [w.upper() for w in cap.get("highlight", list(data.get("characters", {}).keys()))]

    for s in data["scenes"]:
        wav = proj / "audio" / f"{tag(s)}.wav"
        if not wav.exists():
            die(f"missing {wav}; run the voice step")
        dur = media_duration(wav)
        scene_frames = math.ceil((dur + pad) * fps)
        shots = shots_of(s)
        weights = [float(sh.get("weight", 1)) for sh in shots]
        bounds, acc = [0], 0.0
        for w in weights:
            acc += w
            bounds.append(round(scene_frames * acc / sum(weights)))
        for i, sh in enumerate(shots):
            img = proj / "images" / f"{shot_tag(s, i)}.png"
            if not img.exists() and len(shots) == 1:
                img = proj / "images" / f"{tag(s)}.png"  # v1 naming
            if not img.exists():
                die(f"missing {img}; run the images step")
            frames = bounds[i + 1] - bounds[i]
            kind = sh.get("motion") or cycle[k % len(cycle)]
            k += 1
            clip = shot_dir / f"{shot_tag(s, i)}.mp4"
            if args.no_motion:
                vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={fps}"
                vin = ["-loop", "1", "-framerate", str(fps), "-i", str(img)]
            else:
                vf = motion_filter(kind, frames, W, H, fps)
                vin = ["-i", str(img)]
            r = subprocess.run([ff, "-y", "-loglevel", "error", *vin, "-vf", vf + ",format=yuv420p",
                                "-frames:v", str(frames), "-an", "-c:v", "libx264", "-preset", "medium",
                                "-crf", "18", "-r", str(fps), str(clip)], capture_output=True, text=True)
            if r.returncode != 0:
                die(f"ffmpeg failed on {clip.name}:\n{r.stderr}")
            clips.append(clip)
        scene_len = scene_frames / fps
        scene_lens.append((wav, scene_len))
        print(f"scene {s['id']:>2}: {len(shots)} shot(s), {scene_len:.1f}s")

        srt.append(f"{len(srt) + 1}\n{srt_time(t)} --> {srt_time(t + dur)}\n{s['narration'].strip()}\n")
        parts = caption_chunks(s["narration"].strip(), words_per)
        wts = [len(p) + 6 for p in parts]
        start, span = t + 0.15, max(dur - 0.3, 0.5)
        for p_txt, w in zip(parts, wts):
            seg = span * w / sum(wts)
            txt = p_txt.upper() if cap.get("uppercase", True) else p_txt
            if highlight:
                txt = re.sub("(" + "|".join(map(re.escape, highlight)) + ")",
                             r"{\\c&H00D7FF&}\1{\\c&HFFFFFF&}", txt, flags=re.I)
            ass_events.append(f"Dialogue: 0,{ass_time(start)},{ass_time(start + seg)},Cap,,0,0,0,,"
                              f"{{\\fad(60,40)}}{txt}")
            start += seg
        t += scene_len

    (vdir / "final.srt").write_text("\n".join(srt))
    lst = vdir / "concat.txt"
    lst.write_text("".join(f"file '{c.resolve()}'\n" for c in clips))
    silent = vdir / "_video.mp4"
    subprocess.run([ff, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-c", "copy", str(silent)], check=True)

    use_caps = not args.no_captions and data.get("captions", True) is not False
    ff_subs = ffmpeg_bin(need_subs=True) if use_caps else None
    if use_caps and not ff_subs:
        print("WARN: this ffmpeg has no libass -> captions skipped. Fix: brew install ffmpeg-full")
        use_caps = False
    if use_caps:
        fs = cap.get("size", 78 if W >= H else 72)
        font = cap.get("font", "Arial Black")
        mv = cap.get("margin", 90 if W >= H else 380)
        (vdir / "captions.ass").write_text(
            "[Script Info]\nScriptType: v4.00+\n"
            f"PlayResX: {W}\nPlayResY: {H}\n\n[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
            "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
            "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            f"Style: Cap,{font},{fs},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,1,0,1,6,3,2,"
            f"100,100,{mv},1\n\n[Events]\n"
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
            + "\n".join(ass_events) + "\n")

    # audio: scene narrations padded to exact scene length, concatenated, + optional ducked music
    inputs = ["-i", silent.name]
    fc = []
    for i, (wav, ln) in enumerate(scene_lens):
        inputs += ["-i", str(wav.resolve())]
        fc.append(f"[{i + 1}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                  f"apad,atrim=0:{ln:.3f},asetpts=N/SR/TB[a{i}]")
    fc.append("".join(f"[a{i}]" for i in range(len(scene_lens))) + f"concat=n={len(scene_lens)}:v=0:a=1[vo]")
    music = proj / "audio" / "music.mp3"
    with_music = music.exists() and not args.no_music
    if with_music:
        mi = len(scene_lens) + 1
        inputs += ["-stream_loop", "-1", "-i", str(music.resolve())]
        vol = (data.get("music") or {}).get("volume", 0.3)
        fc += [f"[{mi}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,volume={vol},"
               f"afade=t=in:d=1,afade=t=out:st={max(t - 3, 0):.2f}:d=3,atrim=0:{t:.3f}[bgm]",
               "[vo]asplit=2[v1][sc]",
               "[bgm][sc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[duck]",
               "[v1][duck]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[aout]"]
    else:
        fc.append("[vo]loudnorm=I=-14:TP=-1.5:LRA=11[aout]")
    if use_caps:
        fc.append("[0:v]subtitles=captions.ass[vout]")
        vmap = "[vout]"
    else:
        vmap = "0:v"
    cmd = [ff_subs or ff, "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(fc),
           "-map", vmap, "-map", "[aout]", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", "-t", f"{t:.3f}",
           "final.mp4"]
    r = subprocess.run(cmd, cwd=vdir, capture_output=True, text=True)
    if r.returncode != 0:
        die(f"final render failed:\n{r.stderr}")
    silent.unlink(missing_ok=True)
    print(f"\nDONE  {vdir / 'final.mp4'}  ({t:.1f}s, {len(data['scenes'])} scenes, {len(clips)} shots)"
          f"\nsubs  {vdir / 'final.srt'}  captions={'burned' if use_caps else 'off'}  "
          f"music={'on' if with_music else 'off'}")


# ---------------------------------------------------------------- status
def cmd_status(args):
    proj = Path(args.project)
    data = load_script(proj)
    n_shots = sum(len(shots_of(s)) for s in data["scenes"])
    print(f"{data.get('title', proj.name)}: {len(data['scenes'])} scenes, {n_shots} shots, "
          f"voice={voice_cfg(data).get('name')}")
    for s in data["scenes"]:
        a = "✓" if (proj / "audio" / f"{tag(s)}.wav").exists() else "·"
        shots = shots_of(s)
        ims = "".join("✓" if (proj / "images" / f"{shot_tag(s, i)}.png").exists() else "·"
                      for i in range(len(shots)))
        print(f"  {s['id']:>2}  audio {a}  shots {ims:<5} {s.get('duration', '')}  {s['narration'][:55]}")
    print(f"music: {'✓' if (proj / 'audio' / 'music.mp3').exists() else '·'}")
    f = proj / "video" / "final.mp4"
    print(f"final video: {'✓ ' + str(f) if f.exists() else 'not built'}")


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("characters").set_defaults(fn=cmd_characters)

    p = sub.add_parser("make-character", help="generate a character reference sheet with Codex")
    p.add_argument("name")
    p.add_argument("--desc", required=True, help="look, outfit, personality")
    p.add_argument("--style", default="warm hand-drawn 2D animated illustration, clean ink outlines, soft lighting")
    p.add_argument("--ref", action="append", help="optional photo/reference to base the face on")
    p.add_argument("--force", action="store_true")
    p.set_defaults(fn=cmd_make_character)

    p = sub.add_parser("voices", help="search the ElevenLabs voice library")
    p.add_argument("--search", default="")
    p.add_argument("--language", default="hi")
    p.add_argument("--limit", type=int, default=20)
    p.set_defaults(fn=cmd_voices)

    def int_list(v):
        return [int(x) for x in v.split(",")]

    p = sub.add_parser("voice")
    p.add_argument("project")
    p.add_argument("--scene", type=int_list)
    p.add_argument("--force", action="store_true")
    p.set_defaults(fn=cmd_voice)

    p = sub.add_parser("music")
    p.add_argument("project")
    p.add_argument("--prompt")
    p.add_argument("--force", action="store_true")
    p.set_defaults(fn=cmd_music)

    p = sub.add_parser("images")
    p.add_argument("project")
    p.add_argument("--scene", type=int_list)
    p.add_argument("--shot", type=int_list, help="1-based shot numbers within the selected scene(s)")
    p.add_argument("--force", action="store_true")
    p.add_argument("--parallel", type=int, default=4)
    p.set_defaults(fn=cmd_images)

    p = sub.add_parser("assemble")
    p.add_argument("project")
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--pad", type=float, default=0.5, help="seconds of silence after each scene")
    p.add_argument("--no-captions", action="store_true")
    p.add_argument("--no-music", action="store_true")
    p.add_argument("--no-motion", action="store_true")
    p.set_defaults(fn=cmd_assemble)

    p = sub.add_parser("status")
    p.add_argument("project")
    p.set_defaults(fn=cmd_status)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
