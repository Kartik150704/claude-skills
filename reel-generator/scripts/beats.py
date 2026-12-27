#!/usr/bin/env python3
"""Lightweight beat tracker (stdlib only; ffmpeg decodes the audio).

Good enough to snap reel cuts to the music: energy-flux onset envelope ->
autocorrelation tempo (70-180 BPM) -> best-phase beat grid.

CLI:  beats.py song.mp3 [--start 12.5] [--duration 40]
Prints JSON: {"bpm": 98.4, "period": 0.61, "beats": [0.31, 0.92, ...]}  (times relative to --start)
"""
import argparse
import array
import json
import math
import subprocess

SR = 11025
HOP = 256


def _decode(path, start=0.0, duration=None):
    cmd = ["ffmpeg", "-loglevel", "error", "-ss", str(start), "-i", path]
    if duration:
        cmd += ["-t", str(duration)]
    cmd += ["-ac", "1", "-ar", str(SR), "-f", "s16le", "-"]
    raw = subprocess.run(cmd, check=True, capture_output=True).stdout
    a = array.array("h")
    a.frombytes(raw[: len(raw) - len(raw) % 2])
    return a


def onset_envelope(samples):
    n = len(samples) // HOP
    energy = []
    for i in range(n):
        s = 0
        for v in samples[i * HOP:(i + 1) * HOP]:
            s += v * v
        energy.append(math.log1p(s / HOP))
    flux = [0.0] + [max(0.0, energy[i] - energy[i - 1]) for i in range(1, n)]
    # remove slow trend so quiet/loud passages count equally
    w = 16
    out = []
    for i in range(n):
        lo, hi = max(0, i - w), min(n, i + w)
        mean = sum(flux[lo:hi]) / (hi - lo)
        out.append(max(0.0, flux[i] - mean))
    return out


def detect(path, start=0.0, duration=None):
    env = onset_envelope(_decode(path, start, duration))
    fps = SR / HOP
    n = len(env)
    if n < fps * 2:
        return {"bpm": 120.0, "period": 0.5, "beats": [i * 0.5 for i in range(int(n / fps / 0.5) + 1)]}
    best, best_lag = -1.0, int(fps * 0.5)
    for lag in range(int(fps * 60 / 180), int(fps * 60 / 70) + 1):
        s = sum(env[i] * env[i - lag] for i in range(lag, n))
        bpm = 60 * fps / lag
        s *= math.exp(-0.5 * (math.log2(bpm / 115.0) / 0.9) ** 2)  # mild prior toward ~115 bpm
        if s > best:
            best, best_lag = s, lag
    best_phase, best_score = 0, -1.0
    for ph in range(best_lag):
        sc = sum(env[i] for i in range(ph, n, best_lag))
        if sc > best_score:
            best_phase, best_score = ph, sc
    period = best_lag / fps
    beats = [round(i / fps, 3) for i in range(best_phase, n, best_lag)]
    return {"bpm": round(60 / period, 1), "period": round(period, 4), "beats": beats}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--duration", type=float)
    a = ap.parse_args()
    print(json.dumps(detect(a.audio, a.start, a.duration)))


if __name__ == "__main__":
    main()
