#!/usr/bin/env python3
"""mix.py - build the soundtrack and mux it onto out/video.mp4 -> out/final.mp4.

  voice   : timeline "voice_track" (one continuous take from voice.py) at 0s,
            or legacy per-segment audio/seg_XX.wav at their start times
  music   : --music file (or timeline.json "music": {"file","volume","offset"}, from music.py),
            trimmed to length, 1.0s fade in, 2.0s fade out, held LOW and steady under the voice
            (gentle sidechain: no pumping), default volume 0.14
  sfx     : timeline.json "sfx": [{"file": path, "at": sec, "volume": 0.5}, ...]
  master  : loudnorm to -14 LUFS / -1.5 dBTP (Instagram target), AAC 192k

  python3 mix.py reels/<slug> [--music FILE|none] [--music-volume 0.25] [--music-offset 0] [--no-sfx]
"""
import argparse, json, subprocess, sys
from pathlib import Path

BRAG = Path.home() / ".claude/plugins/marketplaces/brag/skills/brag/assets"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--music")
    ap.add_argument("--music-volume", type=float)
    ap.add_argument("--music-offset", type=float, help="start this many seconds into the track")
    ap.add_argument("--no-sfx", action="store_true")
    ap.add_argument("--video", default="out/video.mp4")
    a = ap.parse_args()

    proj = Path(a.project).resolve(); tl = json.loads((proj / "timeline.json").read_text())
    D = tl["duration"]; video = proj / a.video
    if not video.exists():
        sys.exit(f"{video} not found; run render.mjs first")

    m = tl.get("music") or {}
    music = a.music if a.music is not None else m.get("file")
    if music in (None, "", "none"):
        music = None
    mvol = a.music_volume if a.music_volume is not None else m.get("volume", 0.14)
    moff = a.music_offset if a.music_offset is not None else m.get("offset", 0)

    inputs, filters, vo_labels, fx_labels = ["-i", str(video)], [], [], []
    idx = 1
    if tl.get("voice_track"):
        inputs += ["-i", str(proj / tl["voice_track"])]
        filters.append(f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo[v{idx}]")
        vo_labels.append(f"[v{idx}]"); idx += 1
    for s in ([] if tl.get("voice_track") else tl["segments"]):
        if not s.get("vo"):
            continue
        inputs += ["-i", str(proj / s["vo"])]
        ms = int(round(s["start"] * 1000))
        filters.append(f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={ms}|{ms}[v{idx}]")
        vo_labels.append(f"[v{idx}]"); idx += 1

    if not a.no_sfx:
        for k, fx in enumerate(tl.get("sfx") or []):
            f = Path(fx["file"]).expanduser()
            if not f.is_absolute():
                f = (proj / f) if (proj / f).exists() else (BRAG / "sfx" / f)
            if not f.exists():
                print(f"  sfx missing, skipped: {fx['file']}"); continue
            inputs += ["-i", str(f)]
            ms = int(round(fx["at"] * 1000))
            filters.append(f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
                           f"volume={fx.get('volume', 0.45)},adelay={ms}|{ms}[x{idx}]")
            fx_labels.append(f"[x{idx}]"); idx += 1

    if not vo_labels:
        sys.exit("no voice segments in timeline.json")
    nvo = len(vo_labels)
    filters.append(f"{''.join(vo_labels)}amix=inputs={nvo}:normalize=0:duration=longest,apad,atrim=0:{D}[vo]")
    final_parts = []
    if music:
        mp = Path(music).expanduser()
        if not mp.is_absolute() and not mp.exists():
            mp = BRAG / "music" / music
        if not mp.exists():
            sys.exit(f"music not found: {music}")
        inputs += ["-ss", str(moff), "-i", str(mp)]
        filters.append(f"[vo]asplit=2[vomain][vokey]")
        filters.append(f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{D},asetpts=PTS-STARTPTS,"
                       f"volume={mvol},afade=t=in:st=0:d=1.0,afade=t=out:st={max(0, D-2.0):.2f}:d=2.0[mus]")
        filters.append("[mus][vokey]sidechaincompress=threshold=0.05:ratio=2.5:attack=80:release=900:makeup=1[duck]")
        final_parts = ["[vomain]", "[duck]"]
        idx += 1
        if "ende-dot-app" in mp.name:
            (proj / "out" / "credits.txt").write_text("Music: Sascha Ende, ende.app (CC BY 4.0)\n")
    else:
        final_parts = ["[vo]"]
    final_parts += fx_labels
    filters.append(f"{''.join(final_parts)}amix=inputs={len(final_parts)}:normalize=0:duration=first,"
                   f"atrim=0:{D},loudnorm=I=-14:TP=-1.5:LRA=7,aresample=48000[aout]")

    out = proj / "out" / "final.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(filters),
           "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
           "-t", str(D), "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)
    dur = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)],
                         capture_output=True, text=True).stdout.strip()
    print(f"-> {out}  ({dur}s, timeline {D}s, music: {Path(music).name if music else 'none'}, sfx: {len(fx_labels)})")


if __name__ == "__main__":
    main()
