#!/usr/bin/env python3
"""Effects library: list / show / add saved effect presets (effects/*.json) to a reel config.

  effects.py list
  effects.py show <name>
  effects.py add <name> reel.json [--set KEY=VALUE ...] [--sounds] [--env /path/.env]
  effects.py recipes                                   # whole-reel recipes (recipes/*.json)
  effects.py recipe <name> reel.json [--set KEY=VALUE ...]   # write a full reel config from a recipe

`add` fills the {{PARAMS}} in the preset's scene, drops empty optional fields (e.g. no ICON -> generated icon),
appends the scene to reel.json (creating a minimal config if the file doesn't exist) and, with --sounds,
generates any missing audio/<sound>.mp3 next to the config with ElevenLabs (falls back to synthetic sounds).
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(os.path.dirname(HERE), "effects")


def load(name):
    p = os.path.join(LIB, f"{name}.json")
    if not os.path.exists(p):
        sys.exit(f"no effect '{name}'. Run: effects.py list")
    return json.load(open(p))


def fill(obj, params):
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            v2 = fill(v, params)
            if v2 in ("", None):      # empty optional param -> drop the field (effect uses its default)
                continue
            out[k] = v2
        return out
    if isinstance(obj, list):
        return [fill(v, params) for v in obj]
    if isinstance(obj, str) and obj.startswith("{{") and obj.endswith("}}") and obj.count("{{") == 1:
        return params.get(obj[2:-2], "")
    if isinstance(obj, str):
        for k, v in params.items():
            obj = obj.replace("{{" + k + "}}", str(v))
        return obj
    return obj


def parse_val(v):
    try:
        return json.loads(v)
    except Exception:
        return v


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    sub.add_parser("recipes")
    rc = sub.add_parser("recipe")
    rc.add_argument("name")
    rc.add_argument("config")
    rc.add_argument("--set", action="append", default=[])
    sh = sub.add_parser("show")
    sh.add_argument("name")
    ad = sub.add_parser("add")
    ad.add_argument("name")
    ad.add_argument("config")
    ad.add_argument("--set", action="append", default=[])
    ad.add_argument("--sounds", action="store_true")
    ad.add_argument("--env")
    a = ap.parse_args()
    if a.cmd == "list":
        for f in sorted(os.listdir(LIB)):
            if f.endswith(".json"):
                p = json.load(open(os.path.join(LIB, f)))
                print(f"{p['name']:<22} {p['title']}")
        return
    if a.cmd == "recipes":
        rd = os.path.join(os.path.dirname(LIB), "recipes")
        for f in sorted(os.listdir(rd)):
            if f.endswith(".json"):
                r = json.load(open(os.path.join(rd, f)))
                print(f"{r['name']:<16} {r['title']}")
        return
    if a.cmd == "recipe":
        r = json.load(open(os.path.join(os.path.dirname(LIB), "recipes", f"{a.name}.json")))
        params = dict(r.get("params", {}))
        for kv in a.set:
            k, v = kv.split("=", 1)
            params[k] = parse_val(v)
        cfg = fill(r["reel"], params)
        out = os.path.abspath(a.config)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        json.dump(cfg, open(out, "w"), indent=2, ensure_ascii=False)
        print(f"wrote {out} from recipe '{r['name']}'. Steps:")
        for st in r.get("steps", []):
            print("  -", st)
        return
    p = load(a.name)
    if a.cmd == "show":
        print(json.dumps(p, indent=2, ensure_ascii=False))
        return
    params = dict(p.get("params", {}))
    for kv in a.set:
        k, v = kv.split("=", 1)
        params[k] = parse_val(v)
    scene = fill(p["scene"], params)
    scene.setdefault("section", p["name"])
    cfg_path = os.path.abspath(a.config)
    cfg = json.load(open(cfg_path)) if os.path.exists(cfg_path) else {"output": "out/reel.mp4", "scenes": []}
    cfg.setdefault("scenes", []).append(scene)
    os.makedirs(os.path.dirname(cfg_path), exist_ok=True)
    json.dump(cfg, open(cfg_path, "w"), indent=2, ensure_ascii=False)
    print(f"added '{p['name']}' as scene {len(cfg['scenes']) - 1} to {cfg_path}")
    if a.sounds:
        base = os.path.dirname(cfg_path)
        for snd, spec in p.get("sounds", {}).items():
            out = os.path.join(base, "audio", f"{snd}.mp3")
            if os.path.exists(out):
                continue
            os.makedirs(os.path.dirname(out), exist_ok=True)
            cmd = [sys.executable, os.path.join(HERE, "elevenlabs_audio.py"), "sfx", "--prompt", spec["prompt"],
                   "--duration", str(max(0.5, spec.get("trim", 1.0))), "--out", out, "--fallback", "tick",
                   "--trim", str(spec.get("trim", 1.0))]
            if a.env:
                cmd += ["--env", a.env]
            r = subprocess.run(cmd, capture_output=True, text=True)
            print(snd, (r.stdout.strip().splitlines() or ["?"])[-1])


if __name__ == "__main__":
    main()
