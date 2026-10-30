"""G0.c foil pack (GATES A1): the 12 developed game frames of Knox's chosen setting, mixed with 12 of Knox's own
photographs, shuffled, for the blind grader.

    C:/Python313/python.exe tools/g0_foil.py <shots_dir> <dev|dev_hard|dev_soft> <foil_dir> --process film|plain
        [--count 12] [--set DIAL=VALUE ...]

    foil_dir    exactly --count images (jpg/png/tif) that Knox picked; nothing else in it. GATES A6: the desk passes 19
    --process   film:  each photo goes through the same develop as the game frames (sRGB -> linear, then the
                       develop.py look at the matching shot's ISO and the setting's dials), so the grader compares
                       the world under one film look, not grain against no grain
                plain: luminance B&W only, centre-cropped to 3:2
    --set       the setting's develop dials (g0_pack.ps1 knows them); must match the chosen setting under film

Writes <shots_dir>/print[_<sub>]/grader_foil/img_NN.png (frames + foils) and grader_foil_key.json (process, dials, answers).
The grader gets only the image folder. Exit code is non-zero unless every image and the key are written.
"""
import argparse
import importlib.util
import json
import random
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

Image.init()
HERE = Path(__file__).resolve().parent
EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}


def load_develop():
    spec = importlib.util.spec_from_file_location("stringer_develop", HERE / "develop.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def crop_32(im: Image.Image) -> Image.Image:
    w, h = im.size
    if w / h > 1.5:
        nw = int(h * 1.5)
        im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
    else:
        nh = int(w / 1.5)
        im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
    return im.resize((1800, 1200), Image.LANCZOS)


def srgb_to_linear(a: np.ndarray) -> np.ndarray:
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4).astype(np.float32)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("shots", type=Path)
    ap.add_argument("sub")
    ap.add_argument("foils", type=Path)
    ap.add_argument("--process", choices=["film", "plain"], required=True)
    ap.add_argument("--count", type=int, default=12)
    ap.add_argument("--set", action="append", default=[], metavar="DIAL=VALUE")
    a = ap.parse_args()
    meta = json.loads((a.shots / "meta.json").read_text())
    shots = meta["shots"]
    dev = a.shots / a.sub
    game = [dev / f"{s['name']}.png" for s in shots]
    foils = sorted(p for p in a.foils.iterdir() if p.suffix.lower() in EXTS)
    if len(foils) != a.count:
        print(f"g0_foil: need exactly {a.count} photos in {a.foils}, found {len(foils)}")
        return 1
    missing = [p for p in game if not p.exists()]
    if missing:
        print(f"g0_foil: missing developed frames {missing}")
        return 1
    dv = load_develop() if a.process == "film" else None
    if dv:
        for kv in a.set:
            k, v = kv.split("=", 1)
            if not hasattr(dv, k) or not k.isupper():
                print(f"g0_foil: unknown dial {k}")
                return 1
            setattr(dv, k, float(v))
    out = a.shots / ("print" if a.sub == "dev" else f"print_{a.sub}")
    pack = out / "grader_foil"
    if pack.exists():
        shutil.rmtree(pack)
    pack.mkdir(parents=True)
    tmp = out / "_foil_tmp"
    tmp.mkdir(exist_ok=True)
    prepared = []
    for i, src in enumerate(foils):
        im = crop_32(ImageOps.exif_transpose(Image.open(src)).convert("RGB"))    # Phones store rotation as a tag.
        if dv:
            lin = srgb_to_linear(np.asarray(im, dtype=np.float32) / 255.0)
            img = Image.fromarray(dv.develop(lin, int(shots[i % len(shots)]["iso"]), f"foil_{i:02d}"))
        else:
            img = im.convert("L")
        dst = tmp / f"foil_{i:02d}.png"
        img.save(dst)
        prepared.append((src.name, dst))
    pool = [(s["name"], "game", p) for s, p in zip(shots, game)] + [(n, "real", p) for n, p in prepared]
    random.SystemRandom().shuffle(pool)
    key = {"process": a.process, "dials": a.set, "setting": a.sub, "items": {}}
    for i, (name, kind, path) in enumerate(pool):
        tag = f"img_{i + 1:02d}.png"
        im = Image.open(path).convert("L")
        if im.size != (1800, 1200):
            im = im.resize((1800, 1200), Image.LANCZOS)
        im.save(pack / tag)
        key["items"][tag] = {"source": name, "kind": kind}
    shutil.rmtree(tmp)
    (out / "grader_foil_key.json").write_text(json.dumps(key, indent=1))
    n = len(list(pack.glob("*.png")))
    if n != len(game) + a.count:
        print(f"g0_foil: INCOMPLETE pack, {n} images")
        return 1
    print(f"g0_foil: {n}-image pack ({a.process}) -> {pack}; key -> {out / 'grader_foil_key.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
