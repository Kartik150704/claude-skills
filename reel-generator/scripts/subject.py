#!/usr/bin/env python3
"""Subject matte for 'text behind the subject' (mask effect), using Apple Vision through tools/subject_mask.

auto mode = (Vision foreground instances minus glowing screens/very bright areas) UNION (Vision person segmentation)
so people, hands and held objects count as the subject but a bright monitor behind them does not.

CLI: subject.py image.jpg out_mask.png [--mode auto|salient|person] [--bright 150]
"""
import argparse
import hashlib
import os
import subprocess
import sys

from PIL import Image, ImageChops, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL_SRC = os.path.join(HERE, "tools", "subject_mask.swift")
TOOL = os.path.join(HERE, "tools", "bin", "subject_mask")


def ensure_tool():
    if not os.path.exists(TOOL) or os.path.getmtime(TOOL) < os.path.getmtime(TOOL_SRC):
        os.makedirs(os.path.dirname(TOOL), exist_ok=True)
        subprocess.run(["swiftc", "-O", TOOL_SRC, "-o", TOOL], check=True, capture_output=True)
    return TOOL


def _vision(img, out, person=False):
    args = [ensure_tool(), img, out] + (["--person"] if person else [])
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(out):
        return None
    return Image.open(out).convert("L")


def subject_matte(img_path, out_path, mode="auto", bright=150, cache_dir=None):
    """Write a feathered L-mode PNG matte (white = subject) and return its path."""
    cache_dir = cache_dir or os.path.dirname(out_path)
    h = hashlib.md5(open(img_path, "rb").read()).hexdigest()[:10]
    sal_p = os.path.join(cache_dir, f"vision_{h}_salient.png")
    per_p = os.path.join(cache_dir, f"vision_{h}_person.png")
    im = Image.open(img_path).convert("RGB")
    sal = Image.open(sal_p).convert("L") if os.path.exists(sal_p) else _vision(img_path, sal_p)
    per = None
    if mode in ("auto", "person"):
        per = Image.open(per_p).convert("L") if os.path.exists(per_p) else _vision(img_path, per_p, person=True)
    blank = Image.new("L", im.size, 0)
    sal = sal.resize(im.size) if sal else blank
    per = per.resize(im.size) if per else blank
    if mode == "salient":
        m = sal
    elif mode == "person":
        m = per
    else:
        lum = im.convert("L").filter(ImageFilter.GaussianBlur(3))
        glow = lum.point(lambda v: 255 if v > bright else 0).filter(ImageFilter.MaxFilter(7))
        m = ImageChops.lighter(ImageChops.subtract(sal, glow), per)
    k = max(3, (min(im.size) // 200) | 1)
    m = m.filter(ImageFilter.MinFilter(k)).filter(ImageFilter.MaxFilter(k)).filter(ImageFilter.GaussianBlur(1.2))
    m.save(out_path)
    return out_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("out")
    ap.add_argument("--mode", default="auto", choices=["auto", "salient", "person"])
    ap.add_argument("--bright", type=int, default=150)
    a = ap.parse_args()
    print(subject_matte(a.image, a.out, a.mode, a.bright))


if __name__ == "__main__":
    main()
