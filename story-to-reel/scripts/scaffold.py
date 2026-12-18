#!/usr/bin/env python3
"""scaffold.py - set up reels/<slug>/composition/ for writing scenes.

Copies reel-runtime.js, template.html (-> index.html, only if absent), three.js,
images, and writes timeline.js (window.TIMELINE = <timeline.json>).
Re-run any time: it refreshes timeline.js, the runtime and images, never index.html.

  python3 scaffold.py reels/<slug> [--fresh]
"""
import argparse, json, shutil
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--fresh", action="store_true", help="overwrite index.html with the template")
    a = ap.parse_args()
    proj = Path(a.project); comp = proj / "composition"
    (comp / "assets" / "images").mkdir(parents=True, exist_ok=True)
    (comp / "assets" / "fonts").mkdir(parents=True, exist_ok=True)

    shutil.copy(SKILL / "assets" / "reel-runtime.js", comp / "reel-runtime.js")
    if a.fresh or not (comp / "index.html").exists():
        shutil.copy(SKILL / "assets" / "template.html", comp / "index.html")

    three = SKILL / "node_modules" / "three" / "build" / "three.module.min.js"
    if three.exists():
        shutil.copy(three, comp / "assets" / "three.module.min.js")
    else:
        print("three.js not installed (npm install --prefix SKILL_DIR); three scenes will not work")

    n = 0
    for img in sorted((proj / "images").glob("seg_*.png")) if (proj / "images").exists() else []:
        shutil.copy(img, comp / "assets" / "images" / img.name); n += 1

    tl = json.loads((proj / "timeline.json").read_text())
    (comp / "timeline.js").write_text("window.TIMELINE = " + json.dumps(tl, indent=1) + ";\n")
    print(f"composition ready: {comp}  ({n} images, {len(tl['segments'])} segments, {tl['duration']}s)")
    print("next: write scenes in index.html (see references/runtime.md), then render.mjs --stills auto")


if __name__ == "__main__":
    main()
