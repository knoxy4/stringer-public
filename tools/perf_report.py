"""perfaudit's table: reads a tools/perf_sweep.ps1 output folder and writes <dir>/report.md against the budget.

    python tools/perf_report.py _scratch/perf/<stamp>
"""
import csv
import json
import sys
from pathlib import Path

FRAME_BUDGET_MS = 1000.0 / 60.0
VRAM_BUDGET_MB = 7 * 1024


def worst_vantage(run):
    return max(run["vantages"], key=lambda v: v["frame_ms"]["p95"])


def row(run, peaks, idle):
    if not run["vantages"]:
        return f"| {run['name']} | failed: no vantage finished | | | | | | | | | |"
    v = worst_vantage(run)
    f, g = v["frame_ms"], v["gpu_ms"]
    vram = run["vram_mb"]["peak"]
    smi = peaks.get(run["name"])
    fits = f["p95"] <= FRAME_BUDGET_MS and vram <= VRAM_BUDGET_MB
    shot = max((c["ms"]["p50"] for c in run["capture"]["shots"]), default=0)
    full = max((c["total_ms"] for c in run["capture"].get("full_detail_shots", [])), default=None)
    return (f"| {run['name']} | {run['figures']} | {v['name']} ({v['on_screen']} on screen) | {f['avg']:.1f} / {f['p95']:.1f} | {g['avg']:.1f} | "
            f"{v['game_ms']['avg']:.1f} / {v['render_ms']['avg']:.1f} | {vram:.0f} | {smi - idle if smi else '?'} | {shot:.0f} | {f'{full:.0f}' if full else '-'} | {'yes' if fits else 'no'} |")


def passes(path):
    """The GPU passes of one CSV profile, largest first. Stats can appear mid-capture, so the full header is the last row before the metadata."""
    with path.open(newline="", encoding="utf-8", errors="replace") as f:
        rows = list(csv.reader(f))
    end = next(i for i in range(len(rows) - 1, 0, -1) if rows[i] and rows[i][0] == "EVENTS")
    head, body = rows[end], rows[1:end]
    totals = []
    for i, name in enumerate(head):
        if name.startswith("GPU/"):
            vals = [float(r[i]) for r in body if len(r) > i and r[i]]
            if vals:
                totals.append((sum(vals) / len(body), name[4:]))
    return sorted(totals, reverse=True)[:18], len(body)


def main(folder):
    d = Path(folder)
    meta = json.loads((d / "sweep.json").read_text(encoding="utf-8-sig")) if (d / "sweep.json").exists() else {}
    peaks = {r["name"]: r["nvidia_smi_peak_mb"] for r in meta.get("runs", [])}
    idle = meta.get("nvidia_smi_idle_mb", 0)
    runs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(d.glob("*.json")) if p.name != "sweep.json"]
    out = [f"# perfaudit {d.name}{' (SMOKE: not timings)' if meta.get('smoke') else ''}", "",
           f"Budget: frame p95 at or under {FRAME_BUDGET_MS:.1f} ms, VRAM at or under {VRAM_BUDGET_MB} MB. Build {meta.get('head', '?')}. Worst vantage per setting.", "",
           "| setting | figures | worst vantage | frame avg / p95 ms | GPU ms | game / render ms | VRAM peak MB | nvidia-smi over idle MB | shutter sub-frame ms | full-detail shot ms | fits |",
           "|---|---|---|---|---|---|---|---|---|---|---|"]
    order = {r["name"]: i for i, r in enumerate(meta.get("runs", []))}
    runs.sort(key=lambda r: order.get(r["name"], 99))
    out += [row(r, peaks, idle) for r in runs]
    out += ["", "## Every vantage", "", "| setting | vantage | frames | frame avg / p95 / max ms | GPU avg ms | game / render / RHI avg ms | body LODs (0, 1, 2...) |", "|---|---|---|---|---|---|---|"]
    for r in runs:
        for v in r["vantages"]:
            f = v["frame_ms"]
            lods = ",".join(str(x) for x in v["body_lods"]).rstrip(",0") or "0"
            out.append(f"| {r['name']} | {v['name']} | {v['frames']} | {f['avg']:.1f} / {f['p95']:.1f} / {f['max']:.1f} | {v['gpu_ms']['avg']:.1f} | "
                       f"{v['game_ms']['avg']:.1f} / {v['render_ms']['avg']:.1f} / {v['rhi_ms']['avg']:.1f} | {lods} |")
    for p in sorted(d.glob("*.csv")):
        top, frames = passes(p)
        out += ["", f"## GPU passes, {p.stem} ({frames} frames at in_crowd)", "", "| pass | ms |", "|---|---|"]
        out += [f"| {name} | {ms:.2f} |" for ms, name in top]
    if runs:
        c = runs[0]["cvars"]
        out += ["", "Settings read back: " + ", ".join(f"{k}={v}" for k, v in c.items()) + f"; viewport {runs[0]['viewport']}."]
    text = "\n".join(out) + "\n"
    (d / "report.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
