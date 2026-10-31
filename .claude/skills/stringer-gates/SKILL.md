---
name: stringer-gates
description: Gate work on STRINGER (G0 look, G2 readability, G4 full run, G6 verdict) — building packs, scoring runs, logging results. Use whenever a task touches docs/GATES.md, runs/, _shots/look, the grader packs, G2 seeds, or the words G0/G2/G4/G6.
---

# Gates: rules first, then tools

The gates are pre-registered and Knox is the sole judge. Break any of these and the gate result is worthless:

- **Never edit a signed criterion** in `docs/GATES.md`. Amendments are appended, must be logged before any result of that gate exists, quote Knox verbatim, and are sealed only by a commit authored `knx`. Lane commits never seal anything.
- **Never read `runs/g2/seeds.json`** and never print a G2 seed. The seeds are sealed; their commitment is in `runs/g2/commitment.txt`.
- **`runs/` is gate evidence:** lanes never edit or delete it. It's written only by `tools/keep_run.ps1`.
- **Never show Knox G0 frames or the clip** before he judges (N4), and never give the blind grader `grader_key.json`, `grader_foil_key.json`, or any build history. An image you open with Read shows in his transcript, so that counts as showing him: a test capture of the G0 street goes to a subagent that reports in words (S10). A window on the desktop counts: a `-game` run whose main view shows a gate's level opens past the desktop edge (S13).
- Verdicts are Knox's. Spec reports numbers and dissents, never a verdict.
- `docs/gate_ledger.jsonl` is append-only and written only by the desk, on Knox's clicks. Lanes never edit it, and never start the desk against the real repo or click through it: its clicks commit as `knx`.

## Tools
Knox runs every gate from the desk: `tools\gate_desk.cmd` (`tools/gate_desk.py`, rules in GATES A4). It calls the tools below in order. Rules test: `python3 tools/test_gate_desk.py` (in CI). End-to-end tests use `--root <throwaway repo>` with synthetic frames, never the real capture.

| Gate | Build | Run / score (the desk does these) |
|---|---|---|
| G0 | `pwsh tools\g0_pack.ps1 -Capture <name>` (prints, contact sheets, grader pack; throws on any missing piece) | `docs/G0_RUNBOOK.md`. G0.c (A1): `tools/g0_foil.py <shots> <setting> <foil_dir> --process film\|plain` → a fresh agent gets only the images |
| G2 | seeds already sealed (`tools/g2_seal.py verify`); retune cycles seal `--gate g2r1\|g2r2` | `run_stringer.ps1 -Mode play -G2 <i> [-SeedSet g2r1]` (i = 1..5) → `cargo run -q -p stringer_bench -- g2 --log runs/g2/run<i>-*/input.jsonl` ×5 (prints the seeds: not for Knox's eyes) |
| G4/G6 | `tools/g2_seal.py seal --gate g4 --n 8`, `--gate g6 --n 5` | `run_stringer.ps1 -Mode play -Gate g4\|g6 -Slot <i>` → `tools\replay_check.ps1 -Run <dir>` on each |

Agents test the paths with `-Mode playbot` (add `-G2Prompt` for the marker path), never `-Mode play`.
