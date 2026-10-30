"""Contact sheet of a simview run's key frames: every stage start from every vantage, plus every on_detainee frame.

    C:/Python313/python.exe tools/sim_sheet.py <simview_dir> [dev_subdir]
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

STAGES = ["pre", "checkpoint", "gather", "detention", "dispersal", "aftermath"]


def main() -> int:
    src = Path(sys.argv[1])
    dev = src / (sys.argv[2] if len(sys.argv) > 2 else "dev")
    meta = json.loads((src / "meta.json").read_text())["shots"]
    pick = [s for s in meta if s["why"] == "stage" or s["name"].endswith("on_detainee")]
    cols, tw = 4, 540
    th = tw * 2 // 3
    pad, label = 20, 24
    rows = (len(pick) + cols - 1) // cols
    sheet = Image.new("L", (cols * (tw + pad) + pad, rows * (th + pad + label) + pad), 12)
    d = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("consola.ttf", 16)
    except OSError:
        font = ImageFont.load_default()
    for i, s in enumerate(pick):
        x, y = pad + (i % cols) * (tw + pad), pad + (i // cols) * (th + pad + label)
        sheet.paste(Image.open(dev / f"{s['name']}.png").convert("L").resize((tw, th), Image.LANCZOS), (x, y))
        st = STAGES[s["stage"]] if s["stage"] < len(STAGES) else str(s["stage"])
        d.text((x, y + th + 3), f"t={s['t']:.0f}s  {st:<10} {s['name'].split('_', 1)[1]}", fill=200, font=font)
    out = src / "sim_sheet.png"
    sheet.save(out)
    print(f"{len(pick)} frames -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
