# STRINGER — GATES (pre-registered)

Status: **SIGNED 2026-10-23 18:35 PDT.** This file's criteria are frozen. The git commit that adds the signature line is the seal. Changing a criterion after seeing a result = automatic fail of that gate.

Tester and judge: Knox (sole). Second grader: a fresh Claude agent with no build history, same criteria, dissent logged, never overriding.
Missing any gate date by more than 7 days → automatic RETHINK review (30 min: "design or plumbing?"). Plumbing → re-date once. Design → stop.

---

## G0 — the look · due Sun 2026-11-01
Input: 12 frames + one 10 s clip from `run_stringer.ps1 lookshots` / `lookclip`, captured through the shipping SceneCapture path, developed by `tools/develop.py`, printed 4×6.
Judged ≥ 24 h after capture.
**One develop setting only.** Knox picks one develop setting (e.g. `mid`, `hard`, `soft`) from the contact sheets *before* viewing any 4×6 print, and it's logged in the results table. Only that setting is judged. Picking the best of several variants after seeing the prints = several tries at one gate.

Pass needs all three:
- **G0.a** ≥ 3 of 12 frames Knox would post with no caption saying it's a game.
- **G0.b** The 10 s clip makes Knox want to press the shutter. (y/n, written before re-watching)
- **G0.c** Blind grader, shown the 12 developed frames + 12 raw no-post captures of the same setups, shuffled: identifies post vs raw in ≥ 10 of 12 pairs **and** picks ≥ 3 developed frames as "reads as photograph".

Retune: 1 retry day aimed at the named failures. Second fail → RETHINK.

## G2 — readability · due Sun 2026-11-15
Input: 5 seeds picked by `stringer_bench`, hidden from Knox. Each seed draws the detention site from 4 candidates, ±60 s jitter, cue-phrasing variant.
Procedure: play until the bench prompts at T-60 s before detention; drop a position marker from cues alone.
- **Pass:** marker inside the sim-computed good-frame zone (~15 m) in ≥ 3 of 5. Scored by the bench, not Knox.

Retune: max 2 cycles. Third fail → swap subtle cues for explicit radio callouts, log a RETHINK flag, proceed.

## G4 — first full run · due Sun 2026-11-29 (feature freeze)
Two consecutive runs on different hidden seeds. Pass needs all:
- **G4.a** zero blockers;
- **G4.b** each run ≤ 30 min;
- **G4.c** the replay check passes on both input logs (live UE run → headless replay → same timeline hash, same 36 ShotResults);
- **G4.d** ≥ 1 shot per run Knox would submit by choice.

Retune: bugs only, no scope adds.

## G6 — verdict · due Sun 2026-12-13
3 runs on 3 different days, hidden seeds. Right after each run, **before the wire screen**, Knox logs:
1. Replay now? (y/n)
2. Count of tense moments.
3. Would you show someone? (y/n)

- **Pass:** "replay now = y" on ≥ 2 of 3. Blind grader reviews the 3 logs + wire outputs and writes a dissent if it disagrees.

Pass → un-park campaign. Fail → RETHINK (the witness sim + scorer + viewfinder survive as engine).

---

## Signature
Knox: "bless all go" (verbatim, big-ask round 1 reply, 2026-10-23 18:35 PDT), which freezes G0–G6 as written above. G0 judging date: not set; window 2026-10-24 17:07 → 2026-11-01.

## Amendments (logged before any result of the gate they touch; criteria above stay as signed, for the record)

Source: Knox's big-ask answers, 2026-10-29 11:52 PDT, verbatim in the audit thread:
- "G0.c foil: Knox's own B&W photos"
- "G0.c new bar: 4 of 12"
- "G2 venue: In-game"
- "G2 cue set: Full cues, oblique site copy"
- "G0 judging date: 2026-10-29"

No G0 or G2 result existed when they were made. Lines marked *(instrument)* are Spec's details implementing an answer; Knox's seal covers them too, and if he rejects one it gets struck here before the gate runs.

**A1 — G0.c, foil and bar (supersedes G0.c above).**
- **Pack.** The blind grader gets 24 shuffled 1800×1200 B&W images: the 12 developed frames of the setting Knox picked, plus 12 of Knox's own photographs.
- **Grader's task.** The grader is told that exactly 12 of the 24 are real photographs, and must label exactly 12 "real" *(instrument: forced split, so labelling everything "real" can't pass)*.
- **Pass.** G0.c passes when **≥ 4 of the 12 game frames are labelled "real"**.
- **Foils.** Knox picks the 12 and puts them in one folder. `tools/g0_foil.py` builds the pack. The foil processing (`--process film|plain`) is recorded in `grader_foil_key.json`, and Knox resolves which one before the pack is built.
- **Grader.** A fresh agent with no build history, given only the `grader_foil/` folder and this A1 wording.

**A2 — G2 inputs (no criterion change).**
- **Venue.** In-game. Run *i* of 5 is `pwsh tools\run_stringer.ps1 -Mode play -G2 <i>`.
- **Seeds.** The seeds were sealed by `tools/g2_seal.py` before run 1. Commitment: `runs/g2/commitment.txt` = `917941f2228ecde79074a7b767c9d8cf177ac213245b5a33fa0994e300afc698`.
- **Cue set.** Full cues. The radio_site lines are Knox's oblique copy in `data/cues/lines_day01.json`: they imply the site, they don't name it. If any radio_site line still starts with `[PH]` when run 1 starts, G2 runs on it and the results row says so.
- **Marker** *(instrument)*. The prompt opens at T-60 s for 5 s. The marker is the player's position on the first M press inside that window. With no press, the position at the window's end counts, flagged "auto".
- **Scoring.** `stringer_bench g2 --log runs\g2\run<i>-*\input.jsonl` (×5), against the sim's good-frame zone.

**A3 — G0 judging date: 2026-10-29.**

**A4 — The gate desk (no criterion change).** Source: Knox, 2026-10-30, verbatim: "set me up a way to finish this and grade everythitng andf  give virdicts". Every line below is *(instrument)*.
- **Desk.** `tools/gate_desk.py` walks G0-G6 in the signed order and blocks a later step until the earlier answer exists. Each answer goes to `docs/gate_ledger.jsonl` (append-only, timestamped). It does the arithmetic; the verdict stays Knox's, and it won't log a PASS the signed criteria don't support. Knox's clicks commit as `knx`.
- **A3 date.** 2026-10-29 passed with nothing judged. The results row records the real judging date. G0's due date (2026-11-01) doesn't move.
- **G0 medium.** G0.a stays on paper, as signed: the desk shows the contact sheets for the pick and the PDF for printing, and never shows a frame large on screen.
- **G0.c grader.** Headless `claude -p`, model `claude-opus-5-5`, in an empty temp folder holding only the 24 images: `Read` only, no CLAUDE.md, memory, skills or MCP. It's told the A1 pack and task, but not the pass bar. One valid answer is final. Only a malformed answer (not exactly 12 labels from the pack) reruns, and the rerun is logged.
- **G2 retune seeds.** Each retune cycle plays 5 fresh sealed seeds (`g2r1`, `g2r2`), so the player can't remember a site from the last cycle. The desk shows hit or miss and distance only: seed and site stay out of the page and the ledger.
- **G4/G6 seeds.** The signed text says hidden seeds, and the launcher had none (default seed 1). They're now sealed per gate like G2 (`g2_seal.py --gate g4|g6`, 8 and 5 slots to cover retries and voids), and each run takes the next slot.
- **G4.b clock.** Run start to wire written, so the darkroom counts. With no wire (hit, roll lost): the street day in sim ticks.
- **G6 order.** Answers are logged before the wire screen. If `wire.json` is older than the answers, the results row says so.
- **Void.** A run that never started can be voided with a logged reason. A crash mid-run isn't a void: it's a G4.a blocker.

Seal: Knox, 2026-10-30T07:30:12-07:00, at the gate desk. The commit carrying this line (author `knx`) is the seal.

**A5 — G0 is judged on screen (supersedes "printed 4×6" in G0's input line and A4's "G0 medium").** Source: Knox, 2026-10-30, verbatim: "Amend to screen", "thisd is a vvideo game, i dont need to priont anyhting".
- **What changes.** G0.a is judged from the 12 frames of the picked setting on Knox's screen, on the desk. Nothing is printed. Every other G0 line stands: one setting picked before the full-size view, judged at least 24 h after capture, the bar of 3 in G0.a, then G0.b and G0.c (A1).
- **State when made.** No G0.a, G0.b or G0.c answer existed. The setting (hard) was already committed (`e685dbc`). Knox had seen frames on screen and said so before choosing this: "i dint print any but they do look god on the screen". So this change isn't blind to how they look on screen, and the record says that.
- **False line.** The ledger's `printed` event at 07:32:25 is void: nothing was printed. The ledger is append-only, so the line stays, and the results row says it was voided.
- **Spec's dissent.** Spec recommended paper, because a backlit screen forgives crushed blacks and fake grain. Knox's call stands: players only ever see the game on a screen. Logged, never overriding.
- *(instrument)* The desk shows each frame at page width with its tick box. Clicking a frame opens it at full size.

Seal: Knox, 2026-10-30T07:44:13-07:00, at the gate desk. The commit carrying this line (author `knx`) is the seal.

**A6 — G0.c runs on 19 foils (supersedes the 12 foils, the 24-image pack and the 12-label split in A1).** Source: Knox, 2026-10-30, verbatim: "make it use 19", "im the fuicking grader, just do it".
- **What changes.** The pack is 31 images: the 12 game frames plus 19 of Knox's own photographs. The grader is told exactly 19 of the 31 are real, and must label exactly 19 "real". The pass bar doesn't move: at least 4 of the 12 game frames labelled "real".
- **Made after results.** Unlike A1-A5, this was not logged before any result of the gate it touches: G0.a (5 of 12) and G0.b (y) were already logged. The top of this file calls a criterion changed after seeing a result an automatic fail of that gate. Spec told Knox so, and Knox overruled it. The results row says this whichever verdict he logs.
- **Spec's dissent.** A blind guesser's expected count of game frames labelled "real" rises from 6 to 7.4 of 12, so the bar is easier to hit by chance. A G0.c pass under A6 isn't the test A1 sealed. Spec offered a random draw of 12 from the 19, which needed no amendment. Logged, never overriding.

Seal: Knox, 2026-10-30T10:10:56-07:00, at the gate desk. The commit carrying this line (author `knx`) is the seal.

## RETHINK 2026-11-20: M1 restarted (R0 to R6)

Source: Knox, 2026-11-20, verbatim: "REALISTIC game similar theme of Under Fire (1983) where Nick Nolte plays photojournalist Russell Price in Nicaragua.", then "i dont like hard dates", then 2026-11-22 "do it". Review: https://claude.ai/artifact/6pgyahBZW191YYjbgHEsqR, D71.

**Verdict: design.** G0 failed because greybox can't pass as real, and the game is now a realistic one. By the rule at the top of this file, design means stop: M1 as signed above is stopped, not re-dated, and a new M1 runs under the gates below. The signed G0 to G6 text above stays as it was, for the record.

**Old gates.** G0: closed FAIL (results log). g0d: VOID, unjudged, seen in play before judging (D48). G2, G4, G6: carried into R2, R4, R6 with their signed criteria.

**Order, not dates.** No gate has a date. A gate opens when the one before it has a verdict, and no later gate's work merges before then. **Build budget:** while an open gate waits on Knox, lanes get at most 2 build sessions (a Claude session that commits), only on what that gate needs; then building stops until Knox acts. **Retry budget is the stop:** R1 gets 1 retry on named failures, R2 gets 2 retune cycles, R4 is bugs only, R6 has none. A gate that fails past its retries stops the project. The 7-day rule at the top of this file no longer applies.

**Pre-registration, tightened.** These criteria are frozen by the commit that adds this section. A criterion or input changed after any result of that gate is logged as a FAIL of that gate, whatever the verdict cell says. No override clause. The blind grader stays: dissent logged, never overriding.

### R0 Play (1st)
Pass needs all: 3 complete runs by Knox in `play`, each ending in extraction, a hit or a search; zero blockers; four lines each in `docs/PLAYLOG.md`. Logs kept in `runs/r0/`.

### R1 Look (2nd)
Pass needs all:
- **R1.a** At least 3 of 12 frames Knox would post with no caption saying it's a game. Knox has walked the block, so this half isn't blind.
- **R1.c** Blind grader, A1 protocol (12 game frames plus 12 of Knox's own B&W photos, forced 12/24 split), labels at least 4 of the 12 game frames real. A random guesser labels about 6, so the bar means "can't reliably tell".
- **R1.p** Window B perfaudit on `L_Block01` with sim, HUD, full cast, Lumen, Nanite and VSM: p95 tick 33 ms or less at 1440p; VRAM 9 GB or less by the card's count.

Inputs: the 12 game frames are drawn at random by script from Knox's own R0 rolls *(instrument, to build)*. Knox picks one develop setting from the contact sheets before he sees any full frame; judging is at least 24 h after the draw. The darkroom lock lifts at R1's verdict, not G0's.

### R2 Readability (3rd)
G2 as signed: marker inside the sim-computed good-frame zone on at least 3 of 5 hidden seeds, scored by the bench. Inputs: seeds resealed fresh with `g2_seal.py` (the 2026-10-31 set is retired: slot 1 was spent on `[PH]` copy). Knox's oblique copy replaces all 12 radio_site `[PH]` lines before R2 opens; any `[PH]` left is noted in the results row. With 4 candidate sites, a blind guesser passes about 10% of the time.

### R4 Full run, feature freeze (4th)
G4 as signed, with "same 36 ShotResults" read as every ShotResult in the log. Feature freeze at R4's verdict.

### R6 Verdict (5th)
G6 as signed. Pass: un-park the campaign, gore (D38) and day 01's threads. Fail: stop; the witness sim, scorer and viewfinder survive as engine.

Seal: Knox, 2026-11-22 19:04 PST, verbatim: "rethink good". Committed by `stringer-spec` on his word, because only Knox commits as `knx` (CLAUDE.md). That is the same footing as the 10-23 signature ("bless all go"). An empty `knx` commit on top confirms it in his own hand.

## Results log
| Gate | Date | Knox verdict | Grader | Notes |
|---|---|---|---|---|
| G0 setting | 2026-10-30 | - |  | hard picked from the contact sheets, before any print (capture g0c) |
| G0 | 2026-10-30 | FAIL | 0/12 game frames real (19 foils, claude-opus-5-5) | capture g0c; setting hard; judged on screen (A5); G0.a 5/12 (2,3,5,11,12); G0.b y; foils film; judged 2026-10-30 (A3 said 2026-10-29); false print click voided by A5; G0.c on 19 foils, changed after G0.a and G0.b were logged (A6: GATES calls that an automatic fail; Knox overruled it); failures: i never did the gradfe |
| g0d | 2026-11-20 | VOID | - | unjudged; seen dressed in play before judging (D48); retired by the RETHINK |
