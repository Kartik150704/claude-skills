#!/usr/bin/env python3
"""Generate sound effects (and optionally music) with ElevenLabs, with an offline fallback.

The API key is read from the environment or the nearest .env file
(ELEVENLABS_API_KEY, also accepts ELEVEN_API_KEY / XI_API_KEY). Searched: --env path,
then the current directory and its parents, then the directory of the reel config.

CLI:
  elevenlabs_audio.py sfx   --prompt "rapid camera shutter clicks" --duration 3 --out audio/hook_bed.mp3 [--loop] [--fallback bed]
  elevenlabs_audio.py music --prompt "dark lo-fi piano, 90 bpm, emotional" --seconds 30 --out audio/song.mp3 [--fallback beat]

If the key is missing or the request fails, and --fallback is given, a simple synthetic
sound is made with ffmpeg so the render can still proceed. The script prints a clear
WARNING line in that case; tell the user, because the fallback sounds basic.

Fallback kinds: tick, whoosh, riser, boom, shutter, bed (fast ticking bed for the hook), beat (simple drum loop),
and for text effects: keyclick (typewriter key), pop (word pop), glitch, ding (bell), scan (data beeps).

--trim removes leading silence and caps the length (use it for anything played per character / per word,
so the hit lands exactly on the frame).
"""
import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

API = "https://api.elevenlabs.io/v1"
KEY_NAMES = ("ELEVENLABS_API_KEY", "ELEVEN_API_KEY", "XI_API_KEY")


def _parse_env(path):
    out = {}
    try:
        with open(path) as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                if k.startswith("export "):
                    k = k[7:].strip()
                out[k] = v.strip().strip('"').strip("'")
    except OSError:
        pass
    return out


def find_key(env_path=None, extra_dirs=()):
    for k in KEY_NAMES:
        if os.environ.get(k):
            return os.environ[k]
    candidates = []
    if env_path:
        candidates.append(env_path)
    d = os.getcwd()
    while True:
        candidates.append(os.path.join(d, ".env"))
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    for e in extra_dirs:
        candidates.append(os.path.join(e, ".env"))
    for c in candidates:
        if os.path.isfile(c):
            vals = _parse_env(c)
            for k in KEY_NAMES:
                if vals.get(k):
                    return vals[k]
    return None


def _post(path, payload, key, out, timeout=180):
    req = urllib.request.Request(
        API + path,
        data=json.dumps(payload).encode(),
        headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "wb") as fh:
        fh.write(data)
    return out


def elevenlabs_sfx(prompt, out, duration=None, loop=False, influence=0.4, key=None):
    payload = {"text": prompt, "prompt_influence": influence, "model_id": "eleven_text_to_sound_v2"}
    if duration:
        payload["duration_seconds"] = max(0.5, min(30.0, float(duration)))
    if loop:
        payload["loop"] = True
    return _post("/sound-generation", payload, key, out)


def elevenlabs_music(prompt, out, seconds=30, key=None):
    payload = {"prompt": prompt, "music_length_ms": int(max(10, min(300, seconds)) * 1000), "model_id": "music_v1"}
    return _post("/music", payload, key, out, timeout=600)


# ---------------------------------------------------------------- offline fallback
def synth(kind, out, duration=1.0):
    d = float(duration)
    expr = {
        "tick": "0.8*sin(2*PI*2200*t)*exp(-t*70)",
        "shutter": "0.9*(random(0)*2-1)*exp(-t*55)+0.4*(random(1)*2-1)*exp(-(t-0.045)*90)*gte(t,0.045)",
        "boom": "0.95*sin(2*PI*(42+60*exp(-t*9))*t)*exp(-t*3.2)",
        "keyclick": "0.9*(random(0)*2-1)*exp(-t*160)+0.5*sin(2*PI*180*t)*exp(-t*60)",
        "pop": "0.85*sin(2*PI*(380+1400*t*8)*t)*exp(-t*38)",
        "glitch": "0.7*(random(0)*2-1)*gt(sin(2*PI*31*t),0)*exp(-t*9)+0.3*sin(2*PI*90*floor(t*40))",
        "ding": "0.6*sin(2*PI*2093*t)*exp(-t*4)+0.3*sin(2*PI*4186*t)*exp(-t*6)",
        "scan": "0.4*sin(2*PI*(900+800*mod(floor(t*24),3))*t)*gt(mod(t,0.0416),0.012)",
        "riser": "0.6*sin(2*PI*(180+900*t*t/({d}*{d}))*t)*(t/{d})",
        # fast ticking clock: 8 ticks/s, alternating pitch — energetic but sits under the cuts
        "bed": "0.55*sin(2*PI*(1700+500*mod(floor(t*8),2))*t)*exp(-mod(t,0.125)*90)",
        # 120 bpm kick + offbeat hat
        "beat": "0.9*sin(2*PI*(55+90*exp(-mod(t,0.5)*25))*t)*exp(-mod(t,0.5)*7)"
                "+0.22*(random(0)*2-1)*exp(-mod(t+0.25,0.5)*45)",
    }
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    if kind == "whoosh":
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"anoisesrc=d={d}:c=pink:a=0.6",
               "-af", f"highpass=f=400,lowpass=f=6000,afade=t=in:d={d * 0.6},afade=t=out:st={d * 0.6}:d={d * 0.4}", out]
    else:
        e = expr.get(kind, expr["tick"]).format(d=d)
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
               f"aevalsrc='{e}':s=44100:d={d}", "-ac", "2", out]
    subprocess.run(cmd, check=True)
    return out


def trim(path, keep):
    """Remove leading silence, keep `keep` seconds, short fade-out (in place)."""
    tmp = path + ".trim" + os.path.splitext(path)[1]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-af",
                    f"silenceremove=start_periods=1:start_threshold=-45dB,atrim=end={keep},"
                    f"afade=t=out:st={max(0, keep - 0.08)}:d=0.08", tmp], check=True)
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["sfx", "music", "synth"])
    ap.add_argument("--prompt", default="")
    ap.add_argument("--out", required=True)
    ap.add_argument("--duration", type=float, help="sfx length in seconds (0.5-30)")
    ap.add_argument("--seconds", type=float, default=30, help="music length")
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--influence", type=float, default=0.4)
    ap.add_argument("--fallback", help="synthetic sound kind to use if ElevenLabs is unavailable")
    ap.add_argument("--env", help="explicit path to a .env file")
    ap.add_argument("--trim", type=float, nargs="?", const=0.6, default=None,
                    help="strip leading silence and keep at most N seconds (default 0.6)")
    a = ap.parse_args()

    if a.kind == "synth":
        print(synth(a.fallback or a.prompt or "tick", a.out, a.duration or 1.0))
        return

    def finish(res):
        if a.trim:
            trim(a.out, a.trim)
        print(json.dumps(res))

    key = find_key(a.env)
    err = None
    if key:
        try:
            if a.kind == "sfx":
                elevenlabs_sfx(a.prompt, a.out, a.duration, a.loop, a.influence, key)
            else:
                elevenlabs_music(a.prompt, a.out, a.seconds, key)
            finish({"source": "elevenlabs", "out": a.out})
            return
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")[:300]
            err = f"HTTP {e.code}: {body}"
        except Exception as e:  # network etc.
            err = str(e)
    else:
        err = "no ELEVENLABS_API_KEY found in environment or .env"

    if a.fallback:
        length = a.duration or (a.seconds if a.kind == "music" else 1.0)
        synth(a.fallback, a.out, length)
        print(f"WARNING: ElevenLabs unavailable ({err}); used synthetic '{a.fallback}' fallback.", file=sys.stderr)
        finish({"source": "fallback", "kind": a.fallback, "out": a.out, "reason": err})
    else:
        sys.exit(f"ERROR: ElevenLabs request failed: {err}")


if __name__ == "__main__":
    main()
