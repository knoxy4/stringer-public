"""Writes the first state of the CONTROL board as one JSON file per document, for ArtifactData (D37).

    python tools/control/gen_seed.py [out_dir]          default: _scratch/control_seed
    python tools/control/gen_seed.py --book [out_dir]   only book/decisions, from docs/DECISIONS.md

Status lives on the board once it's seeded, so don't re-seed a live board. Ticket text lives in docs/EXECUTION_PLAN.md,
criteria in docs/GATES.md: the board mirrors them and never overrules them. --book is the one part meant to be re-run.
Nothing here reads runs/ or any gate frame.
"""
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
AS_OF = "2026-10-30"


def card(id, title, track, status, order=None, by=None, gate=None, owner="spec", size="M", dw=(), waits=(), notes="", docs=(),
         ev=(), trigger=None, sign=False, cmd=None, est_min=None, claim=None):
    doc = {"id": id, "title": title, "track": track, "status": status, "owner": owner, "size": size,
           "doneWhen": [{"t": d[0], "done": bool(d[1]), "ev": d[2] if len(d) > 2 else ""} for d in dw],
           "blockedBy": list(waits), "docs": list(docs), "evidence": [{"ref": e} for e in ev], "notes": notes,
           "history": [], "needsSign": sign, "claim": claim, "updatedBy": "stringer-spec"}
    for key, value in (("order", order), ("by", by), ("gate", gate), ("trigger", trigger), ("cmd", cmd), ("estMin", est_min)):
        if value is not None:
            doc[key] = value
    return doc


def done(id, title, track, ev, line=None, status="CHECKED", gate=None):
    return card(id, title, track, status, gate=gate, dw=[(line or "Landed", True, ev)], ev=[ev])


def park(id, title, track, trigger, why, docs=("docs/BUILD_PLAN.md §4",)):
    return card(id, title, track, "PARKED", owner="knox" if track == "KNOX" else "spec", notes=why, trigger=trigger, docs=docs)


ITEMS = [
    # Knox's own queue (EXECUTION_PLAN §8). order is his queue; est_min is the plan's time.
    card("G0.JUDGE", "Judge g0d at the gate desk", "KNOX", "QUEUED", order=1, by="2026-11-01", gate="G0", owner="knox", size="S",
         cmd="tools\\gate_desk.cmd", est_min=45, docs=("docs/G0_RUNBOOK.md", "docs/GATES.md"),
         dw=(("Setting picked, frames judged, clip watched once, grader run: all on the desk", 0), ("Verdict in the GATES results log", 0)),
         notes="Earliest judging 2026-10-31 19:11 (24 h rule). Last try: a second fail is RETHINK. Frames stay off this board."),
    card("G2.COPY", "Write the oblique radio_site lines", "KNOX", "QUEUED", order=2, by="2026-11-14", gate="G2", owner="knox", size="S", est_min=30,
         waits=("G0.JUDGE",), docs=("data/cues/lines_day01.json", "docs/GATES.md A2"),
         dw=(("No radio_site line starts with [PH]", 0),),
         notes="GATES A2: any [PH] radio_site line at run 1 still runs, and the results row says so."),
    card("G2.RUN", "Play G2: 5 hidden seeds", "KNOX", "QUEUED", order=3, by="2026-11-15", gate="G2", owner="knox", size="M", est_min=90,
         cmd="tools\\gate_desk.cmd", waits=("G0.JUDGE",), docs=("docs/GATES.md",),
         dw=(("5 runs from the desk, scored by the bench", 0), ("Verdict in the GATES results log", 0))),
    card("G4.RUN", "Play G4: 2 full runs, then feature freeze", "KNOX", "QUEUED", order=4, by="2026-11-29", gate="G4", owner="knox", size="M", est_min=90,
         cmd="tools\\gate_desk.cmd", waits=("BLOCK.DRESS", "BLOCK.PUPPET", "G2.RUN"), docs=("docs/GATES.md",),
         dw=(("2 runs on different hidden seeds, replay check on both", 0), ("Verdict in the GATES results log", 0))),
    card("W5.MEANING", "Weights' meaning, desk voice, consequence copy, bait", "KNOX", "QUEUED", order=5, by="2026-12-13", owner="knox", size="L", est_min=360,
         waits=("G4.RUN",), docs=("data/scoring/weights.json", "data/editor/desk01.json", "docs/EXECUTION_PLAN.md §5"),
         dw=(("Every [PH] number and line in weights.json and desk01.json is yours", 0), ("Early events authored as bait: worth shooting, worth nothing", 0))),
    card("G6.RUN", "Play G6: 3 runs on 3 different days", "KNOX", "QUEUED", order=6, by="2026-12-13", gate="G6", owner="knox", size="M", est_min=90,
         cmd="tools\\gate_desk.cmd", waits=("W5.MEANING",), docs=("docs/GATES.md",),
         dw=(("Answers logged before each wire screen", 0), ("Verdict in the GATES results log", 0))),

    # L3 Pipe
    card("PERF.AUDIT", "perfaudit: the crowd of 32 against 60 fps and 7 GB", "L3", "ACTIVE", order=1, by="2026-10-31", size="M",
         claim={"by": "stringer-spec", "until": "2026-10-31T06:25:00-07:00"}, docs=("tools/perf_sweep.ps1", "tools/perf_report.py", "docs/BUILD_PLAN.md §5"),
         dw=(("Sweep runs clean as a smoke test", 1, "_scratch/perf/20261030-182534-smoke"), ("Timings taken in Window B on a quiet GPU", 0), ("Report logged, with what to cut if it misses", 0)),
         notes="The riskiest unknown in BUILD_PLAN §5. In flight under another session; its window stays off the desktop (S13)."),
    card("H7", "ABI v4, once: all new ShotResult and StepOut fields", "L3", "QUEUED", order=2, by="2026-11-06", gate="G4", size="M", waits=("G0.JUDGE",),
         docs=("docs/EXECUTION_PLAN.md §5", "sim/include/stringer_abi.h"),
         dw=(("InputFrame keeps its layout, so input logs stay readable", 0), ("abi_layout.rs, static_asserts, replay_check.py fields and bench digest updated", 0),
             ("CI green and build_ue.ps1 green", 0), ("Playbot replays to its new hash", 0))),
    card("REPO.MERGE", "Separate and commit the uncommitted work on spec/perfaudit", "L3", "QUEUED", order=3, size="S",
         dw=(("Perf, cast, handoff and CONTROL each in their own commit", 0), ("CI green, UE build green", 0)),
         notes="Several sessions' edits share the working tree. Commit by owner, never git add -A."),
    card("DOC.STALE", "Clear the stale canon the audit listed", "L3", "QUEUED", order=4, size="S", docs=("docs/AUDIT_SHUTTER_SPEED.md E9",),
         dw=(("EXECUTION_PLAN §2 ABI version, §3 UMG; BUILD_PLAN §3 and §8 corrected", 0),)),
    card("BIBLE.GAPS", "ue-bible coverage: FString, GameplayTags, pixel format enums", "L3", "QUEUED", order=5, size="S", docs=("docs/DECISIONS.md N11, N12",),
         dw=(("FString members, FGameplayTagContainer and PF_FloatRGBA resolve", 0),)),
    done("W0.1", "Scaffold the repo, port 8001, snapshots", "L3", "EXECUTION_PLAN §9"),
    done("W0.2", "Rust workspace, ABI, DLL build under the lease", "L3", "golden seeds 1-10; same hash on Linux and Windows"),
    done("W0.5", "ue-bible v2", "L3", "N10, selftest 54/54"),
    done("W0.6", "GATES pre-registered and signed", "L3", "commit 09f5ba7", status="SIGNED"),
    done("CI", "Local CI: fmt, clippy, test, golden, replay, data", "L3", "tools/ci_local.ps1, tools/ci.sh"),
    done("UE.DLL", "UE drives the DLL: selftest and SimView reproduce the cargo hash", "L3", "N5"),
    done("OFFSITE", "Offsite: private GitHub and gdrive", "L3", "D18"),
    done("DESK", "Gate desk: one page for G0-G6", "L3", "D30, GATES A4"),
    done("SEEDS", "Hidden seeds sealed for G2, G4, G6 and retune cycles", "L3", "S8, D25"),
    done("AUDIT.1029", "Full-spec audit fixes", "L3", "EXECUTION_PLAN §9, D23-D28"),
    done("AUDIT.SS", "SHUTTER SPEED handoff audited and integrated", "L3", "D35, D36, docs/AUDIT_SHUTTER_SPEED.md"),

    # L2 World
    card("ANIM.CC0", "Source and retarget the five missing clips", "L2", "QUEUED", order=1, by="2026-11-15", gate="G4", size="L", docs=("docs/ANIMS.md", "docs/DECISIONS.md D19"),
         dw=(("flee-run, cower, hands-up, kneel and drag/carry on the 5.8 retargeter", 0), ("Stand-ins gone from data/anims/manifest.json", 0)),
         notes="CC0 first. Mixamo only for what CC0 can't cover, and only then is it a Knox task."),
    card("H1", "Light by place: sun, shade, a meter", "L2", "QUEUED", order=2, by="2026-11-08", gate="G4", size="M", waits=("H7",), docs=("docs/EXECUTION_PLAN.md §5", "docs/AUDIT_SHUTTER_SPEED.md E2"),
         dw=(("Same settings on a sunlit and a shaded subject differ in exposure_pm by the offset", 0), ("A subagent checks shade against rendered shadows at 5 spots on L_Block01, in words", 0),
             ("HUD shows a ± stops meter from the sim (with L1)", 0), ("Goldens regenerated and said so", 0))),
    card("BLOCK.DRESS", "Dress L_Block01 to match the G0 street", "L2", "QUEUED", order=3, by="2026-11-22", gate="G4", size="L", waits=("G0.JUDGE", "PERF.AUDIT"), docs=("docs/DECISIONS.md D33", "ue/Scripts/dressed_lib.py"),
         dw=(("L_Block01 built by script from dressed_lib", 0), ("export_grid still matches the sim's grid", 0), ("A subagent checks shots in words", 0)),
         notes="A G0 pass isn't shipped until this and BLOCK.PUPPET are done. These outrank every H ticket for L2. Date is Spec's, from G4's need."),
    card("BLOCK.PUPPET", "StringerPuppetSync on the preset cast, with LOD that scales", "L2", "QUEUED", order=4, by="2026-11-22", gate="G4", size="L", waits=("PERF.AUDIT",), docs=("docs/DECISIONS.md S12, D34",),
         dw=(("Sim-driven MetaHumans in play and in shots", 0), ("No frozen figures or low-poly LODs in captures, without LOD 0 on the whole crowd", 0)),
         notes="S12: a scene capture doesn't drive skeletal LOD. Date is Spec's, from G4's need."),
    card("PAWN.BODY", "Merrick's body on the player's pawn", "L2", "QUEUED", order=5, by="2026-11-22", gate="G4", size="M", waits=("BLOCK.PUPPET",), docs=("docs/DECISIONS.md D34",),
         dw=(("The pawn has a body that doesn't clip the camera", 0),)),
    card("BODY.POSE", "A lying pose that holds up, for casualties", "L2", "QUEUED", order=6, by="2026-11-22", gate="G4", size="M", waits=("ANIM.CC0",), docs=("docs/DECISIONS.md D33",),
         dw=(("Casualties lie on the ground without folding at the waist", 0),), notes="The retargeted death clip folds at the waist and a ragdoll flew off."),
    card("H5", "Hiding the roll costs something", "L2", "QUEUED", order=7, by="2026-11-15", gate="G4", size="S", waits=("H7",), docs=("docs/EXECUTION_PLAN.md §5", "docs/AUDIT_SHUTTER_SPEED.md E5"),
         dw=(("Decoy at tick 0 leaves nothing to shoot", 0), ("Detained mid-stash rolls at bag odds", 0), ("Playbot replays; PLAY.md updated", 0)), notes="D8's odds don't change. Stash times start at 12 s and 20 s [Probably]."),
    card("H4", "Fire shakes the camera; a wall steadies it", "L2", "QUEUED", order=8, by="2026-11-22", gate="G4", size="M", waits=("H7",), docs=("docs/EXECUTION_PLAN.md §5",),
         dw=(("Same shot under fire has larger shake_um", 0), ("Braced under fire equals calm", 0), ("Other RNG streams unperturbed", 0)), notes="Cut order: the brace goes before the suppression."),
    done("W1.SIM", "Sim gaps: weights in data, ABI v2, avoidance, oracle, cuebot", "L2", "EXECUTION_PLAN §9"),
    done("D15", "Courtyard readability: earlier radio, crowd drift", "L2", "N9, cuebot radio 20/20 and 40/40"),
    done("LOOK.DRESS", "L_LookTest out of greybox", "L2", "D33, ue/Scripts/dressed_lib.py", gate="G0"),
    done("CAST", "Preset MetaHuman cast in premade clothes", "L2", "D34, S14, S15, tools/build_cast.ps1", gate="G0"),

    # L1 Lens
    card("H0", "The picture shows the exposure", "L1", "QUEUED", order=1, by="2026-11-08", gate="G4", size="S", waits=("H7",), docs=("docs/EXECUTION_PLAN.md §5", "tools/develop.py", "docs/AUDIT_SHUTTER_SPEED.md E1"),
         dw=(("Synthetic PFM test: +3 stops of error develops brighter than 0, -3 darker", 0), ("Look-path output byte-identical before and after", 0))),
    card("H2", "Distance counts; lens change takes time", "L1", "QUEUED", order=2, by="2026-11-15", gate="G4", size="M", waits=("H7",), docs=("docs/EXECUTION_PLAN.md §5", "docs/AUDIT_SHUTTER_SPEED.md E3"),
         dw=(("Same framing: 28 mm at 5 m beats 85 mm at 21.25 m", 0), ("Starting numbers marked [PH] in _doc for Knox", 0), ("Lens swap blocks the shutter (with L2)", 0)), notes="Cut order: the swap goes before the term."),
    card("BRUSH", "Brush burn and dodge in the darkroom", "L1", "QUEUED", order=3, by="2026-11-22", gate="G4", size="M", waits=("Q4",), docs=("docs/DECISIONS.md D22",),
         dw=(("Local burn and dodge on a pick, kept in wire.json", 0),)),
    card("UI.CHECK", "uishot mode; the darkroom and street HUD checked by eye", "L1", "QUEUED", order=4, by="2026-11-22", gate="G4", size="M", docs=("docs/PLAY.md", "docs/DECISIONS.md D22"),
         dw=(("run_stringer.ps1 -Mode uishot writes each screen", 0), ("A subagent reports on layout in words before Knox sees it", 0))),
    card("H3", "The instant counts: apex timing", "L1", "QUEUED", order=5, by="2026-11-22", gate="G4", size="M", waits=("H7",), docs=("docs/EXECUTION_PLAN.md §5", "docs/AUDIT_SHUTTER_SPEED.md E4"),
         dw=(("Same frame 1 s apart scores different timing", 0), ("A bot shooting on apex beats a fixed cadence over seeds 1-10", 0), ("Each apex state has a readable lead-in (with L2)", 0))),
    card("G4F", "Implied faces, or its replacement", "L1", "QUEUED", order=6, by="2026-11-29", gate="G4", size="M", waits=("Q4",), docs=("docs/BUILD_PLAN.md §7", "docs/EXECUTION_PLAN.md §5"),
         dw=(("Built as Knox's answer says, or cut to Parked and logged", 0),), notes="Faces render now, so the mask version needs rethinking (BUILD_PLAN §7)."),
    card("H6", "Composition and pairs", "L1", "QUEUED", order=7, by="2026-11-29", gate="G4", size="M", waits=("H7",), docs=("docs/EXECUTION_PLAN.md §5",),
         dw=(("One test per term; the cap holds", 0), ("Knox's numbers, no props", 0)), notes="First to cut."),
    done("W0.3", "Look donor read", "L1", "D9"),
    done("W0.4", "G0 build: capture path, develop, packs", "L1", "tools/develop.py, tools/g0_pack.ps1, S7", gate="G0"),
    done("PLAY", "Play and replay: viewfinder, input log, replay proof", "L1", "D21, N8, hash 243cb80b28e63cc8"),
    done("M1.LOOP", "M1 loop: brief, developing, darkroom, wire", "L1", "D22, commit 2525e9f"),
    done("HUD", "Street HUD and subtitle radio", "L1", "D28"),

    # Parked, with what un-parks each (BUILD_PLAN §4, docs/BANK_SHUTTER_SPEED.md).
    park("P.SPECTRAL", "Panchromatic B&W mix in develop.py", "L1", "The g0d verdict. Knox sees a before and after on non-gate frames first", "Rec.601 today, mislabelled. It's a G0-path look dial: it can't change before g0d is judged.", ("docs/BANK_SHUTTER_SPEED.md §3",)),
    park("P.STOCKS", "Three bodies, film stocks, filters", "L1", "Scoring feels right", "Variety, not proof.", ("docs/BANK_SHUTTER_SPEED.md §2-3",)),
    park("P.MOTOR", "Motor drive", "L1", "Scoring feels right and capture cost measured", "CaptureShot blocks per shot; needs render-by-replay.", ("docs/BANK_SHUTTER_SPEED.md §2",)),
    park("P.SETPIECE", "Set-pieces on a sim-owned mover", "L2", "G6 logs replay now = n with a low tense count, or a RETHINK points at pacing. First out", "Rails remove where to stand and void G2. Sequencer can't own truth.", ("docs/BANK_SHUTTER_SPEED.md §6",)),
    park("P.CAMPAIGN", "Multi-day campaign", "L2", "G6 passes", "M1 only proves one day."),
    park("P.MEMORY", "Faction memory, embed vs unilateral", "L2", "Campaign green-lit", "Needs multiple days."),
    park("P.FIXER", "Fixer NPC", "L2", "Faction memory exists", "Narrative and sim coupling."),
    park("P.HOTEL", "Hotel, scan and uplink from an exposed roof", "L1", "Campaign green-lit", "Needs days and nights.", ("docs/BANK_SHUTTER_SPEED.md §4",)),
    park("P.BARTER", "Barter and checkpoints", "L2", "Campaign green-lit", "Needs days.", ("docs/BANK_SHUTTER_SPEED.md §5",)),
    park("P.TASTE", "Editor taste model", "L1", "Campaign", "Needs at least 3 days of data."),
    park("P.STAGING", "Staging: acting on subjects, and the desk finding out", "KNOX", "Campaign green-lit and Knox reverses BUILD_PLAN §1 and §2", "Reverses the design's thesis today.", ("docs/BANK_SHUTTER_SPEED.md §7",)),
    park("P.LUMEN", "Lumen and Nanite", "L2", "Only if a publisher pays for it", "VRAM."),
    park("P.VO", "Voice acting", "KNOX", "Post-M1, local TTS only", "Cost."),
    park("P.ROAM", "Open district, free roam", "L2", "Campaign and event authoring tools exist", "Sim cost."),
]

GATES = [
    {"id": "G0", "order": 0, "name": "The look", "due": "2026-11-01", "question": "Does the street read as a photograph?", "state": "retry", "attempt": "g0d", "opens": "2026-10-31T19:11:00-07:00", "lastTry": True,
     "criteria": ["G0.a At least 3 of 12 frames Knox would post with no caption saying it's a game", "G0.b The 10 s clip makes Knox want to press the shutter (y/n, before re-watching)", "G0.c The blind grader labels at least 4 of the 12 game frames real (31 images: A1, A6)"],
     "rules": ["Judged at least 24 h after capture, on screen (A5)", "One develop setting, picked before the full-size view", "1 retry day on named failures, then RETHINK"],
     "results": [{"date": "2026-10-30", "verdict": "FAIL", "grader": "0 of 12 game frames real", "notes": "Capture g0c, setting hard. G0.a 5 of 12, G0.b y. G0.c on 19 foils, changed after G0.a and G0.b were logged (A6)."}]},
    {"id": "G2", "order": 1, "name": "Readability", "due": "2026-11-15", "question": "Can the detention be predicted 60 s out on unseen seeds?", "state": "open",
     "criteria": ["Marker inside the good-frame zone (about 15 m) in at least 3 of 5 hidden seeds, scored by the bench"],
     "rules": ["Marker from cues alone, at T-60 s", "Max 2 retune cycles, on fresh sealed seeds", "Third fail: explicit radio callouts, a RETHINK flag, and proceed"], "results": []},
    {"id": "G4", "order": 2, "name": "First full run", "due": "2026-11-29", "question": "Two clean full runs, then feature freeze", "state": "open",
     "criteria": ["G4.a Zero blockers", "G4.b Each run 30 min or less", "G4.c The replay check passes on both input logs", "G4.d At least 1 shot per run Knox would submit by choice"],
     "rules": ["Two consecutive runs on different hidden seeds", "Retune: bugs only, no scope adds"], "results": []},
    {"id": "G6", "order": 3, "name": "Verdict", "due": "2026-12-13", "question": "Replay now? on at least 2 of 3 days", "state": "open",
     "criteria": ["Replay now = y on at least 2 of 3 runs, on 3 different days, hidden seeds"],
     "rules": ["Answers logged right after each run, before the wire screen", "The blind grader may write a dissent", "Pass: un-park the campaign. Fail: RETHINK. No retune"], "results": []},
]

HOLDS = [
    ("Mitigated", "Editor lease contention across 5+ projects", "Script-first content, at most 2 batched editor sessions a day. Still the tightest resource on the box."),
    ("Open", "MCP plugin is Experimental", "If it breaks on a 5.8.x hotfix, lanes fall back to editor Python commandlets."),
    ("Open", "Animations", "CC0-first sourcing; retargeting is real work (ANIM.CC0)."),
    ("Mitigated", "Self-graded gates", "Pre-registration, randomization, a blind grader. The residual risk is wanting it to pass. The dates exist for that."),
    ("Open", "Claude usage limits", "Max 2 lanes overnight; log usage on night one before night two (D17)."),
    ("Accepted", "Lease tool lives in the CAGED repo", "If CAGED moves it, Stringer breaks."),
    ("Open", "Crowd cost at 60 fps and 7 GB", "The rehearsal clears 60 fps on engine LOD (D39), but it had no sim, HUD or StringerPuppetSync, on a busy box. The timing run is due in Window B (PERF.AUDIT)."),
    ("Open", "The shutter stalls the game", "About 200 ms a picture, and an extrapolated 1.2 s at 1/30 and 4.5 s at 1/8 (D39). Needs a design answer (Q6, SHOT.STALL)."),
    ("Open", "Wounds and gore against the freeze", "A full system with no tickets yet, all made from scratch, in the tightest lane, 30 days from freeze (D38, Q7)."),
    ("Open", "VRAM for gore", "With every texture loaded, about 0.6 GB is left of the 7 GB budget (D39). Dropping hair strands beyond the near figures buys the most, unjudged through the lens."),
    ("Mitigated", "Handoff scope (D35)", "Six small tickets with a cut order, the rest parked with triggers. L2 is the tight lane."),
    ("Open", "M1 dull at G6", "Set-pieces are the first thing out of Parked. Rejecting them for M1 is the audit's weakest call."),
    ("Open", "Real names in copy", "The fictional setting holds only if nobody writes an analogue of a specific atrocity. Knox's eye, and a lawyer before release."),
]


def queries():
    lines = json.loads((REPO / "data/cues/lines_day01.json").read_text(encoding="utf-8"))
    placeholders = len(re.findall(r'"\[PH\]', json.dumps(lines, ensure_ascii=False)))
    return [
        {"id": "Q1", "kind": "run", "ask": "Judge g0d at the gate desk.", "item": "G0.JUDGE", "cmd": "tools\\gate_desk.cmd",
         "why": "Opens 2026-10-31 19:11, due 2026-11-01. Last try: a second fail is RETHINK. The verdict goes in on the desk, not here."},
        {"id": "Q2", "kind": "decide", "ask": "You saw the street before judging (S10, S13). Does g0d still count?", "item": "G0.JUDGE",
         "why": "Spec's slips. You saw a rough test capture of the street, and the street in motion with the old cast and no film look. You haven't seen the new cast, the 12 frames or the clip.",
         "options": [{"key": "a", "label": "It counts, and the results row says so", "detail": "Judge g0d as captured. The row names S10 and S13."},
                     {"key": "b", "label": "Void it and capture again", "detail": "A new capture restarts the 24 h clock, which runs past the 11-01 date unless it's done tonight."}],
         "pick": "a", "pickWhy": "G0.a asks whether you'd post these frames, and you haven't seen them. A recapture wouldn't unsee the street."},
        {"id": "Q3", "kind": "run", "ask": "Write the oblique radio_site lines before G2 run 1.", "item": "G2.COPY",
         "why": f"data/cues/lines_day01.json has {placeholders} [PH] placeholders. Any radio_site line still [PH] at run 1 runs as it is, and the results row says so (GATES A2)."},
        {"id": "Q4", "kind": "decide", "ask": "Implied faces: faces render now, so what happens to G4-F?", "item": "G4F",
         "why": "The mask version resolved grain into a suggestion of a face, on a world with no faces. BUILD_PLAN §7 says it needs rethinking.",
         "options": [{"key": "a", "label": "Replace it with brush burn and dodge", "detail": "A rendered face comes up out of shadow under your brush. No mask. Merges G4F into BRUSH."},
                     {"key": "b", "label": "Keep the face-proxy mask", "detail": "Burn and dodge over a hidden mask, as ticketed."},
                     {"key": "c", "label": "Cut it to Parked", "detail": "Global burn and dodge stays. Logged, not quietly dropped."}],
         "pick": "a", "pickWhy": "It keeps the thesis, that the darkroom decides what a face says, and costs one ticket instead of two."},
        {"id": "Q5", "kind": "decide", "ask": "Working title: STRINGER, or SHUTTER SPEED from the handoff?", "item": "AUDIT.SS",
         "why": "The repo, tools and docs all say STRINGER. *The Stringer* is also the 2025 film behind the \"Terror of War\" attribution dispute.",
         "options": [{"key": "a", "label": "Keep STRINGER for now", "detail": "Decide again before a store page."},
                     {"key": "b", "label": "Rename to SHUTTER SPEED", "detail": "Docs and copy change. Repo and tool names stay."}],
         "pick": "a", "pickWhy": "A title costs nothing to change until a store page exists."},
    ]


LOG = [
    {"id": "2026-10-30-1", "at": "2026-10-30", "by": "knx", "summary": "G0 verdict: FAIL. Grader 0 of 12, every note named mannequins.", "commits": ["6c54a33"], "moved": []},
    {"id": "2026-10-30-2", "at": "2026-10-30", "by": "stringer-spec", "summary": "Out of greybox: the G0 street dressed with owned assets (D33).", "commits": ["34c2584"], "moved": ["LOOK.DRESS"]},
    {"id": "2026-10-30-3", "at": "2026-10-30", "by": "stringer-spec", "summary": "Preset cast, Merrick is the player. g0d recaptured at 18:11 after a subagent check failed the 17:43 capture (D34, S14, S15). perfaudit built. Uncommitted.", "commits": [], "moved": ["CAST", "PERF.AUDIT"]},
    {"id": "2026-10-30-4", "at": "2026-10-30", "by": "stringer-spec", "summary": "SHUTTER SPEED handoff audited. H tickets planned, setting kept fictional (D35, D36). Uncommitted.", "commits": [], "moved": ["AUDIT.SS", "H0", "H1", "H2", "H3", "H4", "H5", "H6", "H7"]},
    {"id": "2026-10-30-5", "at": "2026-10-30", "by": "stringer-spec", "summary": "CONTROL board built, on the CAGED pattern (D37). Uncommitted.", "commits": [], "moved": []},
]

TRACKS = [
    {"id": "KNOX", "order": 0, "name": "Knox", "owns": "Gate verdicts and inputs, weights' meaning, all copy", "by": "knx"},
    {"id": "L1", "order": 1, "name": "L1 Lens", "owns": "stringer_score, StringerLens, Content/Lens, develop.py, contact_sheet.py, data/scoring", "by": "stringer-L1"},
    {"id": "L2", "order": 2, "name": "L2 World", "owns": "stringer_sim, StringerWorld, Content/{World,Audio,Anims,...}, build_greybox.py, data/{map,events,factions,cues,anims}", "by": "stringer-L2"},
    {"id": "L3", "order": 3, "name": "L3 Pipe", "owns": "stringer_ffi, stringer_bench, sim/include, StringerCore, ue/Config, tools/*.ps1, CLAUDE.md", "by": "stringer-L3"},
]


def book():
    rows = []
    pattern = re.compile(r"^- (\d{4}-\d{2}-\d{2}) ([DSN])(\d+) (.*)$")
    for line in (REPO / "docs/DECISIONS.md").read_text(encoding="utf-8").splitlines():
        m = pattern.match(line)
        if m:
            rows.append({"id": m.group(2) + m.group(3), "date": m.group(1), "kind": m.group(2), "text": m.group(4)})
        elif rows and line.strip():
            rows[-1]["text"] += "\n" + line.strip()  # a decision can run on: D39 carries a table
    return {"rows": rows, "asOf": AS_OF, "updatedBy": "stringer-spec"}


def save(out, collection, doc_id, doc):
    path = out / collection / f"{doc_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def main():
    args = [a for a in sys.argv[1:] if a != "--book"]
    out = Path(args[0]) if args else REPO / "_scratch" / "control_seed"
    save(out, "book", "decisions", book())
    if "--book" in sys.argv:
        print("book rows:", len(book()["rows"]))
        return
    ids = [i["id"] for i in ITEMS]
    assert len(ids) == len(set(ids)), "duplicate card id"
    for it in ITEMS:
        for wait in it["blockedBy"]:
            assert wait in ids or wait.startswith("Q"), f"{it['id']} waits on unknown {wait}"
        save(out, "items", it["id"], it)
    for g in GATES:
        save(out, "gates", g["id"], g)
    for t in TRACKS:
        save(out, "tracks", t["id"], t)
    for q in queries():
        q.update({"answer": None, "filed": False, "askedOn": AS_OF, "updatedBy": "stringer-spec"})
        assert q["item"] in ids
        save(out, "queries", q["id"], q)
    for row in LOG:
        save(out, "log", row["id"], row)
    save(out, "book", "holds", {"rows": [{"state": s, "risk": r, "note": n} for s, r, n in HOLDS], "asOf": AS_OF, "updatedBy": "stringer-spec"})
    save(out, "meta", "next", {"lastCommit": "34c2584", "branch": "spec/perfaudit", "asOf": AS_OF, "updatedBy": "stringer-spec"})
    print("items", len(ITEMS), "open", sum(i["status"] not in ("CHECKED", "SIGNED", "PARKED") for i in ITEMS), "parked", sum(i["status"] == "PARKED" for i in ITEMS),
          "| knox minutes", sum(i.get("estMin", 0) for i in ITEMS), "| book rows", len(book()["rows"]), "|", out)


if __name__ == "__main__":
    main()
