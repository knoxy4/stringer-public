"""Print pack for G0 from a developed shots dir.

    C:/Python313/python.exe tools/contact_sheet.py <shots_dir>

Writes into <shots_dir>/print/:
  contact_sheet.png   the 12 frames on a black sheet, numbered (look at it like film under a loupe)
  prints_4x6.pdf      one frame per 6x4 in page at 300 dpi (1800x1200), for the wall
  grader/             the G0.c blind pack: 24 images (12 developed + 12 raw) under shuffled names
  grader_key.json     the answer key. Keep it away from the grader.

Exit code is non-zero (and a line saying what's missing is printed) unless all four outputs exist.
"""
import json
import random
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# Pillow registers save handlers lazily; the PDF writer needs JPEG's, which opening PNGs never loads.
Image.init()


def main() -> int:
    src = Path(sys.argv[1])
    sub = sys.argv[2] if len(sys.argv) > 2 else "dev"
    dev = src / sub
    out = src / ("print" if sub == "dev" else f"print_{sub}")
    out.mkdir(exist_ok=True)
    meta = json.loads((src / "meta.json").read_text())
    names = [s["name"] for s in meta["shots"]]
    frames = [Image.open(dev / f"{n}.png").convert("L") for n in names]

    cols, tw = 4, 600
    th = int(tw * frames[0].height / frames[0].width)
    pad, label = 28, 26
    rows = (len(frames) + cols - 1) // cols
    sheet = Image.new("L", (cols * (tw + pad) + pad, rows * (th + pad + label) + pad), 12)
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("consola.ttf", 18)
    except OSError:
        font = ImageFont.load_default()
    for i, (n, im) in enumerate(zip(names, frames)):
        x = pad + (i % cols) * (tw + pad)
        y = pad + (i // cols) * (th + pad + label)
        sheet.paste(im.resize((tw, th), Image.LANCZOS), (x, y))
        s = meta["shots"][i]
        draw.text((x, y + th + 4), f"{i + 1:>2}  {n}   1/{s['shutter_den']}  f/{s['fstop']}  ISO {s['iso']}",
                  fill=200, font=font)
    sheet.save(out / "contact_sheet.png")

    pages = [im.resize((1800, 1200), Image.LANCZOS).convert("RGB") for im in frames]
    pages[0].save(out / "prints_4x6.pdf", save_all=True, append_images=pages[1:], resolution=300)

    grader = out / "grader"
    if grader.exists():
        shutil.rmtree(grader)
    grader.mkdir()
    pool = [(n, "developed", dev / f"{n}.png") for n in names] + \
           [(n, "raw", dev / f"{n}_raw.png") for n in names if (dev / f"{n}_raw.png").exists()]
    random.SystemRandom().shuffle(pool)    # fresh order per build: the key exists only in grader_key.json
    key = {}
    for i, (n, kind, path) in enumerate(pool):
        tag = f"img_{i + 1:02d}.png"
        shutil.copyfile(path, grader / tag)
        key[tag] = {"shot": n, "kind": kind}
    (out / "grader_key.json").write_text(json.dumps(key, indent=1))
    missing = [n for n in ("contact_sheet.png", "prints_4x6.pdf", "grader", "grader_key.json") if not (out / n).exists()]
    if missing or len(pool) != 2 * len(names):
        print(f"contact_sheet: INCOMPLETE pack in {out}: missing {missing}, grader images {len(pool)}/{2 * len(names)}")
        return 1
    print(f"contact sheet + {len(pages)} prints + {len(pool)}-image grader pack -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
