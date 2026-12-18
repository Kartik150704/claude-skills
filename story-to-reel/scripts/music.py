#!/usr/bin/env python3
"""music.py - generate a slow, calm background bed with the ElevenLabs Music API.

  python3 music.py reels/<slug> [--prompt "..."] [--volume 0.14] [--force]

Length = timeline duration + 2s (so the fade-out never hits silence). Writes audio/music.mp3
and sets timeline.json "music" so mix.py picks it up. Default prompt is deliberately slow
and sparse: a reel bed sits UNDER the voice, it must never compete with it.
"""
import argparse, json, sys, urllib.error, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from voice import load_key  # noqa: E402

DEFAULT_PROMPT = ("Slow, calm, minimal instrumental background music, 70 BPM, soft felt piano, warm ambient pads, "
                  "very light brushed percussion, hopeful and reflective, steady dynamics with no drops or build-ups, "
                  "no vocals, suitable under a spoken voiceover")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--prompt", default=DEFAULT_PROMPT)
    ap.add_argument("--volume", type=float, default=0.14, help="bed level under the voice (0.10-0.18)")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()

    proj = Path(a.project); tl_path = proj / "timeline.json"
    tl = json.loads(tl_path.read_text())
    out = proj / "audio" / "music.mp3"
    if a.force or not out.exists():
        key = load_key() or sys.exit("No ElevenLabs key found.")
        ms = int((tl["duration"] + 2) * 1000)
        body = json.dumps({"prompt": a.prompt, "music_length_ms": max(10000, min(ms, 300000))}).encode()
        req = urllib.request.Request("https://api.elevenlabs.io/v1/music?output_format=mp3_44100_128", body,
                                     {"xi-api-key": key, "Content-Type": "application/json"})
        print(f"-> generating {ms/1000:.1f}s of music: {a.prompt[:70]}...")
        try:
            out.write_bytes(urllib.request.urlopen(req, timeout=300).read())
        except urllib.error.HTTPError as e:
            sys.exit(f"ElevenLabs music {e.code}: {e.read().decode(errors='ignore')[:300]}")
    tl["music"] = {"file": str(out.resolve()), "volume": a.volume, "offset": 0, "prompt": a.prompt}
    tl_path.write_text(json.dumps(tl, indent=1))
    print(f"music: {out} (volume {a.volume})")


if __name__ == "__main__":
    main()
