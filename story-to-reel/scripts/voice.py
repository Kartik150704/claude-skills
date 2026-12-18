#!/usr/bin/env python3
"""voice.py - voice reels/<slug>/story.json as ONE continuous take and build timeline.json.

Why one take: voicing each segment in its own TTS call restarts the voice every line, so
pitch, energy and pace jump between segments and fixed padding adds dead air. One request
for the whole script keeps the delivery consistent; segments are then cut out of the take
by the word timestamps ElevenLabs returns.

  python3 voice.py reels/<slug> [--voice ID] [--model M] [--stability 0.7] [--style 0]
                   [--speed 1.0] [--max-gap 0.32] [--lead 0.15] [--force]
  python3 voice.py reels/<slug> --per-segment ...   # legacy: one call per segment (not recommended)

Writes audio/voice.wav (24 kHz mono, stdlib only), audio/words.json and timeline.json with
"voice_track": "audio/voice.wav". Pauses longer than --max-gap are shortened in the audio
itself (word times shift with them), so the read stays tight without speeding the voice up.
"""
import argparse, base64, json, os, re, sys, urllib.error, urllib.request, wave
from pathlib import Path

SR = 24000                                   # pcm_24000: allowed on every ElevenLabs tier (44.1k needs Pro)
DEFAULT_VOICE = "w2VczpnpJO48HDyBg1xV"       # Amay: the user's chosen voice (2026-12-18); Jessica = cgSgspJ2msm6clMCkdW9, Aarush = zls5CqZjXrhnFftrAPoh
BPS = 2                                      # bytes per sample (16-bit mono)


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
        w.setnchannels(1); w.setsampwidth(BPS); w.setframerate(SR); w.writeframes(pcm)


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


def tts(text, voice, model, key, settings, prev=None, nxt=None):
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps?output_format=pcm_24000"
    body = {"text": text, "model_id": model, "voice_settings": settings}
    if prev: body["previous_text"] = prev
    if nxt: body["next_text"] = nxt
    req = urllib.request.Request(url, json.dumps(body).encode(), {"xi-api-key": key, "Content-Type": "application/json"})
    try:
        data = json.loads(urllib.request.urlopen(req, timeout=180).read())
    except urllib.error.HTTPError as e:
        sys.exit(f"ElevenLabs {e.code}: {e.read().decode(errors='ignore')[:300]}")
    al = data.get("alignment") or data.get("normalized_alignment")
    return base64.b64decode(data["audio_base64"]), words_from_alignment(al) if al else []


def tighten(pcm, words, max_gap, lead, tail=0.35):
    """Cut every pause longer than max_gap down to max_gap (removing from its middle), trim
    leading silence to `lead`, and shift the word times to match."""
    n = len(pcm) // BPS
    start = max(0, int((words[0]["s"] - lead) * SR))
    keep, pos, cut = [], start, start / SR
    out_words = []
    for i, w in enumerate(words):
        out_words.append({"w": w["w"], "s": round(w["s"] - cut, 3), "e": round(w["e"] - cut, 3)})
        if i + 1 < len(words):
            gap = words[i + 1]["s"] - w["e"]
            if gap > max_gap:
                a = int((w["e"] + max_gap / 2) * SR); b = int((words[i + 1]["s"] - max_gap / 2) * SR)
                keep.append((pos, a)); pos = b; cut += (b - a) / SR
    keep.append((pos, min(n, int((words[-1]["e"] + tail) * SR))))
    return b"".join(pcm[a * BPS:b * BPS] for a, b in keep if b > a), out_words


def split_segments(words, segs):
    """Assign the take's words to segments by token count (texts were joined in order)."""
    out, k = [], 0
    for seg in segs:
        n = len((seg.get("voiceover") or "").split())
        out.append(words[k:k + n]); k += n
    if k != len(words):
        print(f"note: take has {len(words)} words, script has {k}; last segment absorbs the difference")
        if out: out[-1] = out[-1] + words[k:]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--voice", default=None)
    ap.add_argument("--model", default="eleven_multilingual_v2")
    ap.add_argument("--stability", type=float, default=0.7, help="higher = steadier pitch/energy (0-1)")
    ap.add_argument("--similarity", type=float, default=0.8)
    ap.add_argument("--style", type=float, default=0.0, help="0 = no exaggeration (steady)")
    ap.add_argument("--speed", type=float, default=1.0, help="0.7-1.2; leave at 1.0 unless asked")
    ap.add_argument("--max-gap", type=float, default=0.32, help="longest pause kept between words (s)")
    ap.add_argument("--lead", type=float, default=0.15, help="silence before the first word (s)")
    ap.add_argument("--per-segment", action="store_true", help="legacy: one TTS call per segment")
    ap.add_argument("--force", action="store_true", help="re-record the take (otherwise only re-tighten)")
    a = ap.parse_args()

    proj = Path(a.project); story = json.loads((proj / "story.json").read_text())
    segs = story["segments"]; adir = proj / "audio"; adir.mkdir(parents=True, exist_ok=True)
    key = load_key()
    if not key:
        sys.exit("No ElevenLabs key found. Add ELEVENLABS_API_KEY to .env.")
    voice = a.voice or DEFAULT_VOICE
    settings = {"stability": a.stability, "similarity_boost": a.similarity, "style": a.style,
                "use_speaker_boost": True, "speed": a.speed}
    texts = [(s.get("voiceover") or "").strip() for s in segs]
    raw_pcm, raw_words = adir / "voice_raw.pcm", adir / "voice_raw.json"

    if a.force or not raw_pcm.exists():
        if a.per_segment:
            pcm, words, t = b"", [], 0.0
            for i, txt in enumerate(texts):
                if not txt: continue
                print(f"-> seg {i+1:02d}: {txt[:60]}")
                p, w = tts(txt, voice, a.model, key, settings,
                           prev=" ".join(texts[:i])[-300:] or None, nxt=" ".join(texts[i+1:])[:300] or None)
                words += [{"w": x["w"], "s": x["s"] + t, "e": x["e"] + t} for x in w]
                pcm += p; t += len(p) / BPS / SR
        else:
            script = " ".join(t for t in texts if t)
            print(f"-> one take, {len(script.split())} words, voice {voice}, stability {a.stability}, style {a.style}")
            pcm, words = tts(script, voice, a.model, key, settings)
        raw_pcm.write_bytes(pcm); raw_words.write_text(json.dumps({"words": words}))
    pcm, words = raw_pcm.read_bytes(), json.loads(raw_words.read_text())["words"]
    if not words:
        sys.exit("no word timestamps returned; cannot split segments")
    pcm, words = tighten(pcm, words, a.max_gap, a.lead)
    write_wav(adir / "voice.wav", pcm)
    total = len(pcm) / BPS / SR

    rows = []
    for i, (seg, ws) in enumerate(zip(segs, split_segments(words, segs)), 1):
        start = 0.0 if i == 1 else (ws[0]["s"] - 0.04 if ws else rows[-1]["start"])
        rows.append({"i": i, "id": seg.get("id"), "title": seg.get("title", ""), "start": round(max(0, start), 3),
                     "text": seg.get("voiceover", ""), "words": ws,
                     "on_screen": re.findall(r"ON SCREEN[^:]*:\s*(.+)", seg.get("script", ""))})
    for j, r in enumerate(rows):
        end = rows[j + 1]["start"] if j + 1 < len(rows) else total
        r["dur"] = round(end - r["start"], 3)
        r["vo_dur"] = round((r["words"][-1]["e"] - r["words"][0]["s"]) if r["words"] else 0, 3)
    (adir / "words.json").write_text(json.dumps({str(r["i"]): r["words"] for r in rows}, indent=1))

    tl_path = proj / "timeline.json"
    old = json.loads(tl_path.read_text()) if tl_path.exists() else {}
    tl = {"width": 1080, "height": 1920, "fps": 30, "duration": round(total, 3),
          "voice": voice, "voice_settings": settings, "voice_track": "audio/voice.wav", "segments": rows,
          "music": old.get("music"), "sfx": old.get("sfx", []), "prompt_suffix": old.get("prompt_suffix", "")}
    tl_path.write_text(json.dumps(tl, indent=1))
    gaps = [words[i + 1]["s"] - words[i]["e"] for i in range(len(words) - 1)]
    target = sum((s.get("duration_seconds") or 0) for s in segs)
    print(f"voice.wav: {total:.2f}s (story estimate {target:.1f}s), longest pause {max(gaps or [0]):.2f}s")
    if target and abs(total - target) / target > 0.15:
        print("WARNING: more than 15% off the story's estimate. Cut words in the story rather than speeding up.")


if __name__ == "__main__":
    main()
