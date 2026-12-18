#!/usr/bin/env python3
"""voice.py - voice every segment of reels/<slug>/story.json and build timeline.json.

ElevenLabs (with-timestamps -> real word timings) or macOS `say` fallback.
Writes audio/seg_XX.wav as 44.1 kHz mono 16-bit PCM using only the stdlib, so
ffmpeg isn't needed at this step.

  python3 voice.py reels/<slug> [--voice ID|say:Name] [--model M] [--pad 0.15]
                   [--segment N] [--force]
"""
import argparse, base64, json, os, re, subprocess, sys, tempfile, urllib.request, wave
from pathlib import Path

SR = 44100
DEFAULT_VOICE = "zls5CqZjXrhnFftrAPoh"   # user's usual ElevenLabs voice (Aarush); override with --voice


def load_key():
    for k in ("ELEVENLABS_API_KEY", "ELEVEN_LABS_API_KEY"):
        if os.environ.get(k):
            return os.environ[k]
    for env in (Path.cwd() / ".env",):
        if env.exists():
            for line in env.read_text().splitlines():
                m = re.match(r"\s*(ELEVENLABS_API_KEY|ELEVEN_LABS_API_KEY)\s*=\s*(.+)", line)
                if m:
                    return m.group(2).strip().strip('"').strip("'")
    return None


def write_wav(path, pcm: bytes):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm)


def wav_duration(path):
    with wave.open(str(path)) as w:
        return w.getnframes() / w.getframerate()


def words_from_alignment(al):
    """Group ElevenLabs character alignment into words with start/end."""
    chars = al["characters"]; st = al["character_start_times_seconds"]; en = al["character_end_times_seconds"]
    words, cur, s0, e0 = [], "", None, None
    for c, s, e in zip(chars, st, en):
        if c.isspace():
            if cur:
                words.append({"w": cur, "s": round(s0, 3), "e": round(e0, 3)})
            cur, s0 = "", None
            continue
        if s0 is None:
            s0 = s
        cur += c; e0 = e
    if cur:
        words.append({"w": cur, "s": round(s0, 3), "e": round(e0, 3)})
    return words


def spread_words(text, dur):
    """Fallback: distribute words across the clip by character weight."""
    toks = text.split()
    if not toks:
        return []
    weights = [max(2, len(re.sub(r"\W", "", t))) + 1 for t in toks]
    total = sum(weights); t = 0.05; out = []
    span = max(0.1, dur - 0.1)
    for tok, w in zip(toks, weights):
        d = span * w / total
        out.append({"w": tok, "s": round(t, 3), "e": round(t + d * 0.92, 3)}); t += d
    return out


def eleven(text, voice, model, key):
    base = f"https://api.elevenlabs.io/v1/text-to-speech/{voice}"
    body = json.dumps({"text": text, "model_id": model}).encode()
    hdr = {"xi-api-key": key, "Content-Type": "application/json"}
    try:
        req = urllib.request.Request(f"{base}/with-timestamps?output_format=pcm_44100", body, hdr)
        data = json.loads(urllib.request.urlopen(req, timeout=120).read())
        pcm = base64.b64decode(data["audio_base64"])
        al = data.get("alignment") or data.get("normalized_alignment")
        return pcm, (words_from_alignment(al) if al else None)
    except Exception as e:  # model may not support timestamps: plain endpoint
        print(f"   with-timestamps failed ({e}); using plain TTS + estimated word timing")
        req = urllib.request.Request(f"{base}?output_format=pcm_44100", body, hdr)
        return urllib.request.urlopen(req, timeout=120).read(), None


def say(text, voice, out):
    with tempfile.TemporaryDirectory() as td:
        aiff = Path(td) / "a.aiff"
        cmd = ["say", "-o", str(aiff)] + (["-v", voice] if voice else []) + [text]
        subprocess.run(cmd, check=True)
        subprocess.run(["afconvert", "-f", "WAVE", "-d", f"LEI16@{SR}", "-c", "1", str(aiff), str(out)], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--voice", default=None)
    ap.add_argument("--model", default="eleven_multilingual_v2")
    ap.add_argument("--pad", type=float, default=0.15, help="silence after each segment (s)")
    ap.add_argument("--segment", type=int, default=None, help="1-based segment to (re)voice")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()

    proj = Path(a.project); story = json.loads((proj / "story.json").read_text())
    segs = story["segments"]; adir = proj / "audio"; adir.mkdir(parents=True, exist_ok=True)
    key = load_key()
    voice = a.voice or (DEFAULT_VOICE if key else "say:")
    use_say = voice.startswith("say:")
    if not use_say and not key:
        sys.exit("No ElevenLabs key found. Add ELEVENLABS_API_KEY to .env or pass --voice say:<Name>.")
    words_path = adir / "words.json"
    all_words = json.loads(words_path.read_text()) if words_path.exists() else {}

    for i, seg in enumerate(segs, 1):
        text = (seg.get("voiceover") or "").strip()
        out = adir / f"seg_{i:02d}.wav"
        if not text:
            continue
        if out.exists() and not a.force:
            continue
        if a.segment and a.segment != i:
            continue
        print(f"-> seg {i:02d}: {text[:60]}")
        if use_say:
            say(text, voice[4:], out); words = None
        else:
            pcm, words = eleven(text, voice, a.model, key); write_wav(out, pcm)
        all_words[str(i)] = words or spread_words(text, wav_duration(out))
        all_words[str(i) + "_estimated"] = words is None
    words_path.write_text(json.dumps(all_words, indent=1))

    # build timeline
    t, rows = 0.0, []
    for i, seg in enumerate(segs, 1):
        wav = adir / f"seg_{i:02d}.wav"
        vo = wav_duration(wav) if wav.exists() else 0.0
        dur = round(vo + a.pad if vo > 0 else (seg.get("duration_seconds") or 1.0), 3)
        rows.append({
            "i": i, "id": seg.get("id"), "title": seg.get("title", ""),
            "start": round(t, 3), "dur": dur, "vo_dur": round(vo, 3),
            "vo": f"audio/seg_{i:02d}.wav" if wav.exists() else None,
            "text": seg.get("voiceover", ""),
            "words": [{"w": w["w"], "s": round(t + w["s"], 3), "e": round(t + w["e"], 3)}
                      for w in all_words.get(str(i), [])],
            "on_screen": re.findall(r"ON SCREEN[^:]*:\s*(.+)", seg.get("script", "")),
        })
        t += dur
    tl_path = proj / "timeline.json"
    old = json.loads(tl_path.read_text()) if tl_path.exists() else {}
    tl = {"width": 1080, "height": 1920, "fps": 30, "duration": round(t, 3),
          "voice": voice, "segments": rows,
          "music": old.get("music"), "sfx": old.get("sfx", []), "prompt_suffix": old.get("prompt_suffix", "")}
    tl_path.write_text(json.dumps(tl, indent=1))
    target = sum((s.get("duration_seconds") or 0) for s in segs)
    print(f"timeline: {t:.2f}s across {len(rows)} segments (story estimate {target:.1f}s)")
    if target and abs(t - target) / target > 0.15:
        print("WARNING: more than 15% off the story's estimate. Cut words in the story rather than speeding up.")
    if any(all_words.get(f"{i}_estimated") for i in range(1, len(segs) + 1)):
        print("note: some word timings are estimated, captions may drift slightly")


if __name__ == "__main__":
    main()
