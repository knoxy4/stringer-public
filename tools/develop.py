"""Develop raw linear captures (.pfm) from the look runner into prints.

Stills:  C:/Python313/python.exe tools/develop.py <shots_dir>          -> <dir>/dev/<name>.png, <name>_raw.png
Clip:    C:/Python313/python.exe tools/develop.py <clip_dir> --clip    -> <dir>/dev/clip_####.png + <dir>/clip.mp4
Play:    C:/Python313/python.exe tools/develop.py <run_dir> --play    -> <dir>/dev/shot_NN.png + shot_NN_t.png (thumb)
         (the darkroom calls this out of process; frames whose final ShotResult has the LOST flag are not developed)
Proofs:  ... --play --plain --out proof    -> the same files as the plain game render, with no film look. The desk's marks
         screen shows these while the darkroom is locked: they show what the viewfinder showed, nothing more (D45).

The develop is the photograph: meter, B&W (Tri-X-ish spectral mix), halation, film curve with crushed blacks,
vignette, ISO-scaled grain. Deterministic: grain is seeded from the frame name. Tunable without recompiling or
a GPU lease. The *_raw.png companion is the unlensed world (colour, no film), for the G0.c blind test.
"""
import argparse
import json
import subprocess
import sys
import zlib
from pathlib import Path

import numpy as np
from PIL import Image

# ---- dials (L1 owns the plumbing; Knox owns the taste) ----
KEY = 0.18              # meter target (scene grey after exposure)
METER_CENTER = 0.6      # centre-weighted metering share
EXPOSURE_STOPS = 0.0    # push/pull after metering
HALATION_THRESHOLD = 1.4
HALATION_RADIUS = 0.010  # of image width
HALATION_GAIN = 0.18
SPREAD = 1.9            # film latitude in stops per tanh unit: lower = harder contrast
BLACK_POINT = 0.04     # print paper black (crush below this)
VIGNETTE = 0.34
GRAIN_BASE = 0.022      # at ISO 100
GRAIN_SIZE_BASE = 1.0   # px at ISO 100
GRAIN_ISO_EXP = 0.33     # film grain grows slower than sensor noise


def read_pfm(path: Path) -> np.ndarray:
    with open(path, "rb") as f:
        kind = f.readline().strip()
        w, h = map(int, f.readline().split())
        scale = float(f.readline())
        ch = 3 if kind == b"PF" else 1
        data = np.frombuffer(f.read(), dtype="<f4" if scale < 0 else ">f4")
    img = data.reshape(h, w, ch)[::-1]  # PFM rows are bottom-to-top
    return np.nan_to_num(img.astype(np.float32), nan=0.0, posinf=0.0, neginf=0.0)


def meter(lum: np.ndarray) -> float:
    h, w = lum.shape
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.hypot((xx - w / 2) / (w / 2), (yy - h / 2) / (h / 2))
    weight = (1 - METER_CENTER) + METER_CENTER * np.clip(1 - r, 0, 1)
    log_avg = np.exp(np.sum(weight * np.log(lum + 1e-4)) / np.sum(weight))
    return KEY / max(log_avg, 1e-6)


def _box(a: np.ndarray, r: int, axis: int) -> np.ndarray:
    pad = [(0, 0), (0, 0)]
    pad[axis] = (r + 1, r)
    c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis, dtype=np.float64)
    n = a.shape[axis]
    hi = np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=axis)
    lo = np.take(c, np.arange(0, n), axis=axis)
    return ((hi - lo) / (2 * r + 1)).astype(np.float32)


def blur(a: np.ndarray, radius_px: float) -> np.ndarray:
    # Three box passes per axis approximate a Gaussian of the given sigma.
    r = max(1, int(round(radius_px * 0.87)))
    for _ in range(3):
        a = _box(_box(a, r, 0), r, 1)
    return a


def film_curve(x: np.ndarray) -> np.ndarray:
    # Log-exposure S-curve: midtones around scene grey, highlights and shadows roll off over several stops
    # the way negative film + a grade-3 print do, instead of clipping.
    stops = np.log2(np.maximum(x, 1e-6) / KEY) + EXPOSURE_STOPS
    y = 0.5 + 0.5 * np.tanh(stops / SPREAD)
    return np.clip((y - BLACK_POINT) / (1 - BLACK_POINT), 0, 1)


def vignette(h: int, w: int) -> np.ndarray:
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.hypot((xx - w / 2) / (w / 2), (yy - h / 2) / (h / 2)) / np.sqrt(2)
    return (1 - VIGNETTE * r ** 2.2).astype(np.float32)


def grain(h: int, w: int, iso: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    size = GRAIN_SIZE_BASE * (1 + np.log2(max(iso, 100) / 100) * 0.7)
    gh, gw = max(1, int(h / size)), max(1, int(w / size))
    n = rng.standard_normal((gh, gw)).astype(np.float32)
    n = np.asarray(Image.fromarray(n).resize((w, h), Image.BICUBIC), dtype=np.float32)
    n = n / max(float(n.std()), 1e-6)                                   # upsampling smooths; renormalise
    return n * GRAIN_BASE * (max(iso, 100) / 100) ** GRAIN_ISO_EXP


def develop(rgb: np.ndarray, iso: int, name: str) -> np.ndarray:
    lum = 0.30 * rgb[..., 0] + 0.59 * rgb[..., 1] + 0.11 * rgb[..., 2]   # orthochromatic-leaning B&W mix
    h, w = lum.shape
    x = lum * meter(lum)
    hi = np.maximum(x - HALATION_THRESHOLD, 0)
    x = x + HALATION_GAIN * blur(hi, HALATION_RADIUS * w)
    x = x * vignette(h, w)
    y = film_curve(x)
    g = grain(h, w, iso, zlib.crc32(name.encode()))
    y = np.clip(y + g * (0.35 + 0.65 * 4 * y * (1 - y)), 0, 1)        # grain lives in the midtones
    return (y * 255 + 0.5).astype(np.uint8)


def raw_view(rgb: np.ndarray) -> np.ndarray:
    lum = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
    x = rgb * meter(lum)
    x = x / (1 + x)                                                     # Reinhard: the plain game render
    x = np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(np.maximum(x, 0), 1 / 2.4) - 0.055)
    return (np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8)


SHOT_LOST = 1      # stringer_abi.h STRINGER_SHOT_LOST
THUMB_DIV = 6


def _save_png(img: Image.Image, path: Path) -> None:
    # Write then rename: the darkroom counts finished thumbnails while this runs.
    tmp = path.with_suffix(".part")
    img.save(tmp, format="PNG")
    tmp.replace(path)


def develop_play(src: Path, dev: Path, plain: bool = False) -> int:
    shots = json.loads((src / "shots.json").read_text())
    keep = [s for s in shots if not (s["flags"] & SHOT_LOST)]
    lost = [s["shot_id"] for s in shots if s["flags"] & SHOT_LOST]
    done, missing = [], []
    with open(dev / "develop.log", "w") as log:
        for i, s in enumerate(keep):
            name = f"shot_{s['shot_id']:02d}"
            pfm = src / f"{name}.pfm"
            if not pfm.exists():
                missing.append(s["shot_id"])
                print(f"missing {name}.pfm", file=log, flush=True)
                continue
            rgb = read_pfm(pfm)
            img = Image.fromarray(raw_view(rgb) if plain else develop(rgb, s["iso"], name)).convert("RGB")   # RGB: UE imports grey as R8
            _save_png(img, dev / f"{name}.png")
            _save_png(img.resize((img.width // THUMB_DIV, img.height // THUMB_DIV), Image.LANCZOS), dev / f"{name}_t.png")
            done.append(s["shot_id"])
            print(f"developed {i + 1}/{len(keep)} {name}", file=log, flush=True)
    (dev / "done.json").write_text(json.dumps({"developed": done, "lost": lost, "missing": missing}) + "\n")
    return 0 if not missing else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dir", type=Path)
    ap.add_argument("--clip", action="store_true")
    ap.add_argument("--iso", type=int, default=800, help="clip ISO")
    ap.add_argument("--set", action="append", default=[], metavar="DIAL=VALUE", help="override a dial, e.g. SPREAD=2.2")
    ap.add_argument("--out", default="dev", help="output subdir (sweeps write side by side)")
    ap.add_argument("--play", action="store_true", help="a play/playbot run dir: shots.json + shot_NN.pfm")
    ap.add_argument("--plain", action="store_true", help="with --play: proofs, the plain game render with no film look")
    args = ap.parse_args()
    for kv in args.set:
        k, v = kv.split("=", 1)
        if k not in globals() or not k.isupper():
            ap.error(f"unknown dial {k}")
        globals()[k] = float(v)
    src: Path = args.dir
    dev = src / args.out
    dev.mkdir(exist_ok=True)

    if args.play:
        return develop_play(src, dev, args.plain)

    if args.clip:
        frames = sorted(src.glob("clip_*.pfm"))
        for f in frames:
            Image.fromarray(develop(read_pfm(f), args.iso, f.stem)).save(dev / f"{f.stem}.png")
        mp4 = src / ("clip.mp4" if args.out == "dev" else f"clip_{args.out}.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "24", "-i", str(dev / "clip_%04d.png"),
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", str(mp4)], check=True)
        print(f"developed {len(frames)} frames -> {mp4}")
        return 0

    meta = json.loads((src / "meta.json").read_text())
    for shot in meta["shots"]:
        name = shot["name"]
        rgb = read_pfm(src / f"{name}.pfm")
        Image.fromarray(develop(rgb, shot["iso"], name)).save(dev / f"{name}.png")
        raw = src / f"{name}_raw.pfm"
        if raw.exists():
            Image.fromarray(raw_view(read_pfm(raw))).save(dev / f"{name}_raw.png")
        print(f"{name}: iso {shot['iso']} 1/{shot['shutter_den']} f/{shot['fstop']} {shot['focal_mm']}mm")
    return 0


if __name__ == "__main__":
    sys.exit(main())
