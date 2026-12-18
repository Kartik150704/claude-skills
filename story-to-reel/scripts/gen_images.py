#!/usr/bin/env python3
"""gen_images.py - generate segment images with the agy (Antigravity) CLI.

Reads reels/<slug>/story.json for image prompts and plan.md's table for which
segments need images (`treatment` photo/mixed) and how many (`shots`).
Writes images/seg_XX_K.png plus .prompt.txt and .agy.log.

  python3 gen_images.py reels/<slug> [--parallel 3] [--segment N] [--force]
                        [--agy-args "..."] [--style "..."] [--timeout 400]

agy is an agent: we ask it to save to an exact path, then verify. If it saved
elsewhere in the working folder, we take the newest image it created.
Permission flags are the user's call: pass them with --agy-args.
"""
import argparse, json, re, shlex, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RULES = ("Vertical 9:16 portrait, at least 1080x1920. Photorealistic unless the style says otherwise. "
         "Absolutely no text, letters, captions, logos, brand marks or watermarks anywhere in the image. "
         "Leave calm negative space in the upper-middle third for an on-screen title.")
IMG_EXT = {".png", ".jpg", ".jpeg", ".webp"}


def read_plan(proj):
    """Return {seg_index: (treatment, shots)} from the first markdown table with a treatment column."""
    p = proj / "plan.md"
    if not p.exists():
        return {}
    lines = [l for l in p.read_text().splitlines() if l.strip().startswith("|")]
    out, header = {}, None
    for l in lines:
        cells = [c.strip().lower() for c in l.strip().strip("|").split("|")]
        if header is None:
            if "treatment" in cells:
                header = cells
            continue
        if set("".join(cells)) <= set("-: "):
            continue
        row = dict(zip(header, cells))
        m = re.search(r"\d+", row.get("seg", row.get(header[0], "")))
        if not m:
            continue
        shots = re.search(r"\d+", row.get("shots", "") or "")
        out[int(m.group())] = (row.get("treatment", "photo"), int(shots.group()) if shots else 1)
    return out


def look_line(proj):
    p = proj / "plan.md"
    if p.exists():
        m = re.search(r"LOOK:\s*(.+)", p.read_text())
        if m:
            return m.group(1).strip()
    return ""


def is_image(path: Path):
    if not path.exists() or path.stat().st_size < 10_000:
        return False
    head = path.read_bytes()[:12]
    return head.startswith(b"\x89PNG") or head[:3] == b"\xff\xd8\xff" or head[8:12] == b"WEBP"


def run_one(job, agy_args, timeout):
    out, prompt, workdir = job["out"], job["prompt"], job["out"].parent
    log = out.with_suffix(".agy.log")
    out.with_suffix(".prompt.txt").write_text(prompt)
    instruction = (f"Generate one image with your image generation tool. Prompt:\n\n{prompt}\n\n"
                   f"Save the image as PNG to exactly this path: {out}\n"
                   f"Do not create any other files. When done, reply with only the saved path.")
    before = {p: p.stat().st_mtime for p in workdir.rglob("*") if p.suffix.lower() in IMG_EXT}
    t0 = time.time()
    cmd = ["agy", "-p", instruction, "--print-timeout", f"{timeout}s"] + shlex.split(agy_args or "")
    try:
        r = subprocess.run(cmd, cwd=workdir, capture_output=True, text=True, timeout=timeout + 30)
        log.write_text(f"$ {' '.join(shlex.quote(c) for c in cmd[:1])} -p <prompt> {' '.join(cmd[3:])}\n\n"
                       f"--- stdout ---\n{r.stdout}\n--- stderr ---\n{r.stderr}")
    except subprocess.TimeoutExpired:
        log.write_text("timed out"); return out, False, "timeout"
    if is_image(out):
        return out, True, f"{time.time()-t0:.0f}s"
    # fallback: newest new image in the folder, or a path mentioned in stdout
    cands = [p for p in workdir.rglob("*") if p.suffix.lower() in IMG_EXT and p != out
             and (p not in before or p.stat().st_mtime > before[p]) and not p.name.startswith("seg_")]
    for m in re.findall(r"(/[^\s'\"]+\.(?:png|jpe?g|webp))", r.stdout or ""):
        cands.append(Path(m))
    cands = [c for c in cands if is_image(c)]
    if cands:
        src = max(cands, key=lambda p: p.stat().st_mtime)
        if src.suffix.lower() == ".png":
            src.replace(out)
        else:
            subprocess.run(["sips", "-s", "format", "png", str(src), "--out", str(out)], capture_output=True)
        return out, is_image(out), f"recovered from {src.name}"
    return out, False, "no image produced, see " + log.name


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--parallel", type=int, default=3)
    ap.add_argument("--segment", type=int)
    ap.add_argument("--shot", type=int)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--agy-args", default="")
    ap.add_argument("--style", default="")
    ap.add_argument("--timeout", type=int, default=400)
    ap.add_argument("--all", action="store_true", help="ignore plan.md, image every segment with a prompt")
    a = ap.parse_args()

    proj = Path(a.project); story = json.loads((proj / "story.json").read_text())
    plan = {} if a.all else read_plan(proj)
    style = " ".join(x for x in [a.style, look_line(proj)] if x)
    idir = proj / "images"; idir.mkdir(parents=True, exist_ok=True)

    jobs = []
    for i, seg in enumerate(story["segments"], 1):
        if a.segment and a.segment != i:
            continue
        treatment, shots = plan.get(i, ("photo", 1))
        if treatment not in ("photo", "mixed") or not seg.get("image_prompt"):
            continue
        for k in range(1, shots + 1):
            if a.shot and a.shot != k:
                continue
            out = idir / f"seg_{i:02d}_{k}.png"
            if is_image(out) and not a.force:
                continue
            variant = "" if k == 1 else f" Alternate angle #{k}: different framing and camera distance, same subject and scene."
            prompt = f"{seg['image_prompt']}.{variant} Style: {style}. {RULES}".replace("..", ".")
            jobs.append({"out": out, "prompt": prompt})

    if not jobs:
        print("nothing to generate"); return
    print(f"generating {len(jobs)} image(s), {a.parallel} at a time")
    fails = 0
    with ThreadPoolExecutor(a.parallel) as ex:
        for out, ok, info in ex.map(lambda j: run_one(j, a.agy_args, a.timeout), jobs):
            print(f"  {'ok ' if ok else 'FAIL'} {out.name}  {info}"); fails += (not ok)
    if fails:
        sys.exit(f"{fails} image(s) failed. Read the .agy.log files; agy may need permission flags via --agy-args.")


if __name__ == "__main__":
    main()
