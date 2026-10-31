# STRINGER — lane canon

War photographer game, UE 5.8 shell + Rust deterministic sim. Read `docs/EXECUTION_PLAN.md` (the how) and `docs/BUILD_PLAN.md` (the what) before any non-trivial work. Where they disagree, EXECUTION_PLAN wins. Decisions go in `docs/DECISIONS.md`; gate criteria and results in `docs/GATES.md` (never edit a pre-registered criterion).

## Where you're running
- **On THOR** (Windows, `X:\STRINGER`, a session linked to Knox's machine): everything is in reach — UE, leases, the PowerShell tools below. THOR traffic rules apply.
- **Anywhere else** (cloud Claude Code session, Linux, a clone): only the Rust sim, the Python tools and the docs. There's no UE, no leases and no `_shots`/`_scratch`. CI is `bash tools/ci.sh` (fmt, clippy, test, golden, fixture replay, data, an ABI header compile in C and C++). Tool paths like `C:\Python313` and `%USERPROFILE%` are THOR's; use `python3` and `cargo` here. Any change to `ue/Source` or `sim/include` still has to pass the UE build on THOR before it merges.
- Project skills: `.claude/skills/stringer-ci` (how to run CI and when goldens may move) and `.claude/skills/stringer-gates` (the gate rules and tools; read it before touching anything G0/G2/G4/G6).

## Paths
- Repo: `X:\STRINGER`. Engine: `X:\Epic Games\UE_5.8`. Project: `ue\Stringer.uproject`.
- cargo: `%USERPROFILE%\.cargo\bin\cargo.exe` (not on PATH in every shell).
- `ue\Content` is NOT in git. Run `tools\snap_content.ps1 -Lane <lane>` before any asset edit. It holds about 16 GB: assets copied from CAGED and the engine templates (D33) under `/Game/CAGED`, `/Game/Fab`, `/Game/Cine`, `/Game/Weapons`, the cast's builds under `/Game/Cast` (D34), which `tools\run_stringer.ps1 -Mode cast` remakes, and Knox's Fab packs in their own folders (D41, `docs/FAB_LIBRARY.md`), which snapshots leave out.
- Images you open with Read show in Knox's transcript. Before he judges a gate, frames from its level go to a subagent that reports in words (S10). A window you open is on his screen too: nothing that shows a gate's level goes on the desktop (S13).
- Run evidence: `runs\<gate>\<stamp>\` (tracked) holds each play run's logs (`tools\keep_run.ps1`, automatic after `run_stringer.ps1 -Mode play`). `_shots` and `_scratch` are local only and not backed up.
- Gates: Knox runs them from the desk, `tools\gate_desk.cmd`. Answers go to `docs\gate_ledger.jsonl`, verdicts to the GATES.md results log.
- G0 packs: `tools\g0_pack.ps1 -Capture <name>` (throws on any missing piece). Hidden seeds: `tools\g2_seal.py` (never open any `runs\*\seeds.json`).
- Data: UE loads `data\` live (`FStringerSimBridge::CreateSim`). Data structs reject unknown keys; a golden diff after a data edit means the edit changed behavior. Regenerate goldens (`golden --write`) only when that change was intended, and say so in the commit.

## Lanes (write only what you own)
| Lane | Owns |
|---|---|
| L1 Lens | `sim/stringer_score`, `ue/Source/StringerLens`, `ue/Content/Lens`, `tools/develop.py`, `tools/contact_sheet.py`, `data/scoring`, `data/schema/l1` |
| L2 World | `sim/stringer_sim`, `ue/Source/StringerWorld`, `ue/Content/{World,Audio,Anims,Characters,Cast,CAGED,Fab,Cine,Weapons,FreeAnimationLibrary,DeadBodies_Poses_nikoff,AnimStarterPack}`, `ue/Scripts/build_greybox.py`, `ue/Scripts/dressed_lib.py`, `ue/Scripts/build_cast*.py`, `ue/Scripts/build_perf_crowd.py`, `ue/Scripts/retarget_mh_anims.py`, `ue/Scripts/export_grid.py`, `data/{map,events,factions,cues,anims}`, `data/schema/l2` |
| L3 Pipe | `sim/stringer_ffi`, `sim/stringer_bench`, `sim/include`, `ue/Source/StringerCore`, `ue/Config`, `ue/Stringer.uproject`, `tools/*.ps1`, `tools/perf_report.py`, `tools/check_data.py`, `tools/g2_seal.py`, `tools/gate_desk.*`, `tools/test_gate_desk.py`, `CLAUDE.md` |
| Knox | meaning of `data/scoring/weights.json`, `data/editor/*`, all copy, gate verdicts and gate inputs, `docs/gate_ledger.jsonl`, `runs/` (gate evidence: lanes never edit or delete it) |

A lane that breaks the UE build fixes it before any other work. A red build blocks merges from every lane.

**Commit identity (Knox, 2026-10-29):** lanes commit as themselves: `git -c user.name=stringer-L1 -c user.email=stringer-l1@stringer.invalid commit …` (L2, L3 likewise; this audit session is `stringer-spec`). Only Knox commits as `knx`, so a `knx` commit means Knox did it. That is what seals GATES amendments and results.

## THOR traffic (binding; the canon is the header of `C:\Users\KNX\CAGED\tools\thor_lease.ps1`)
- `thor_lease.ps1 status` before editor / GPU / C++ build work. `-By stringer-L1|L2|L3`, honest `-EstMin`, release the moment the step ends (HOLD RULE).
- UE C++ build = **build** lease (`tools\build_ue.ps1` takes it). Editor = **editor**. Any `-game` run = **gpu** via `tools\run_stringer.ps1` (submit). The cop kills unleased agent `-game` runs after 45 s.
- cargo needs no lease but breaks quiet GPU: heavy cargo in Window A (02:00–06:00) or when no timing run is queued. Timing runs (perfaudit) only in Window B (06:00–07:00).
- A tool call lives ~60 s. Long work = background process + poll the log.
- Editor MCP for this project is on port **8001** (CAGED holds 8000).

## Control board
Status lives on CONTROL, https://claude.ai/artifact/Facni4sx3427rHYbVpTcBu (D37): cards, queries to Knox, the log. Read and write it with ArtifactData, pinned with `if_version`. Ticket text stays in EXECUTION_PLAN and criteria in GATES; if the board and the repo disagree, the repo wins. Verdicts never go on the board, and no gate frame ever does. Source: `tools/control/control.html`. First state and the book copy: `tools/control/gen_seed.py`.

## Model routing
Headless Claude Code lanes on Knox's subscription are an accepted exception to the background-jobs-to-LiteLLM/Ollama rule (Knox, 2026-10-23). Max 2 Stringer lanes overnight; log usage on night one before night two.

## Determinism (CI-enforced in `stringer_sim` / `stringer_score`)
Integer state only; no HashMap/HashSet; splitmix64 named streams; no wall clock or threads in the tick. The score never reads a pixel. Rendering may be nondeterministic.

## UE API
Verify every UE symbol against the ue-bible (`py C:\Users\KNX\.claude\state\ue-bible\ue_bible.py exists <Class::member>`) before using it. Hallucinated APIs get logged as strikes in `docs/DECISIONS.md` and fed back into the bible.

## Style
One-line comments only where non-obvious. Code, docs and commits in standard English.
