# STRINGER (working title) — BUILD PLAN

**v0.1.1 · 2026-10-23 · KNX/SPC**
Status: M1 specced. Execution lives in EXECUTION_PLAN v0.3; where they disagree, the execution plan wins.

A war photographer game that ships at greybox on purpose. The world is deliberately unreal; only the photograph is real. Every scope decision below serves that trade.

---

## 0. Constraints & core fantasy

- **Who / cadence:** solo (Knox) + Claude Code lanes running headless against UE on THOR. Knox is the sole tester and judge. Nights-and-weekends human time. Machine time is cheap but not free: THOR has 5+ tenants under the lease system, and lane capacity shares one Claude account.
- **Platform / budget / deadline:** Windows, Steam eventually. Budget ≈ $0 beyond Fab/Quixel/Mixamo freebies and maybe one $100–300 asset pack if the slice proves out. M1 is calendar-capped: verdict **2026-12-13**. Past that unproven, it's a RETHINK, not a push.
- **Hardware:** RTX 3080 Ti 12GB. Lumen/Nanite off in M1. Editor and local models never share the GPU (thor_lease rules bind).
- **Known failure pattern:** projects stall at greybox when systems work and art doesn't exist. This plan removes the art wall by making greybox the art direction (§7). If it stalls anyway, the problem is something else and we stop.
- **Core fantasy (one sentence):** *The player feels the weight of being three meters from something terrible, with the only choice being where to stand and when to press the shutter.*

---

## 1. The core (engine vs. content)

- **The system, theme-free:** a *witness* engine — an autonomous multi-faction event simulation the player cannot influence, plus a viewfinder whose shots are scored on composition, timing, and meaning, plus an editorial layer that decides which captured moments become public record.
- **Engine (reusable):**
  - **Clock-driven event sim (Rust, `stringer_sim`, loaded by UE as a DLL).** Factions with objectives, routes, and schedules; events fire on a timeline whether observed or not. The player is a ghost with a body: they affect nothing except their own survival and position. The sim owns all gameplay truth, including player position.
  - **Viewfinder capture + scoring.** UE renders the picture (post chain, capture to disk). The *score* is computed in Rust (`stringer_score`) from sim state + logged camera parameters (subject, faces, action, light, horizon, decisive-moment window). The score never reads a pixel.
  - **Editorial/selection layer.** Contact sheet → pick → caption → wire → consequence. Generic enough to power any "observe and report" game (the sheriff TFO sim shares this skeleton).
  - **Legibility/prediction layer.** Everything the sim does telegraphs 30–90 seconds ahead (radio chatter, vehicle noise, crowd flow). Stealth-game readability inverted: you want to be close.
- **Content (skin):** a fictional country, one city district, one five-day siege, four sides (government army, insurgents, a militia that answers to neither, civilians), one desk editor, the photographer. Flat-shaded faceless world; period-ish camera (manual-everything 35mm). Fictional so the game cuts without becoming a reenactment.
- **Determinism:** yes, hard. Seeded sim, fixed 30 Hz tick, integer state, replayable from seed + input log. Reasons: Claude lanes can bot-drive runs for regression; scoring tuning is reproducible; "the same day replayed" is a design hook later. Same discipline as DRILL, and the same Rust→DLL-in-UE pattern CAGED runs (its loader is reused; its protocol isn't).

---

## 2. The axis that makes it a game

- **Primary axis (one sentence):** *proximity versus survival under a ticking window* — the best frame is always closer, later, and more exposed than the safe one, and the moment is gone in seconds.
- **Secondary axis (editorial):** *truth versus what runs* — the desk wants a narrative; the player chooses what to submit, and the wire rewards the narrative, not the truth. Both axes are irreversible: no reshoots, no un-sending.
- **Example decision it forces:** a militia checkpoint is about to detain a family. From the rooftop you get a safe, wide, meaningless frame. From the street you get faces, but you're in the militia's eyeline and the window is maybe eight seconds. You go down, you get the shot, and now you're detained too, and your film might be confiscated depending on where you hid it. Or you stay up, and the shot that runs tomorrow is a rooftop nothing. The player should sweat that every single time.
- **What it must never become:** a shooter with a camera. The player has no weapon, cannot interfere, cannot save anyone. Intervening is a failure state (you drop the camera, the moment is lost, and the sim does not care).

---

## 3. M1 vertical slice (hard cap)

- **Test question:** *"Is one day — brief → shoot → survive → darkroom → wire → score — tense and satisfying for one full 20-minute run?"*
- **One of everything:**
  - **One map:** a single district block, ~200 × 200 m. Three streets, one intersection, one four-storey building with roof access, one courtyard. Greybox geometry, script-built. Player movement runs on the sim's floor graph (street, floors, roof; stairs and ladders are links).
  - **One day:** 08:00 → 18:00 sim time compressed to ~15 minutes real time, plus ~5 minutes darkroom/wire. The clock is a cosmetic label; the sim runs in real seconds.
  - **One scripted-but-simulated event chain:** a checkpoint forms (T+2m) → a crowd gathers (T+5m) → a detention (T+8m, ~10-second window) → dispersal with gunfire (T+9m) → aftermath (T+10m onward, casualties and recovery). Each stage fires on the clock; the player's position determines what they can see, not whether it happens. **Per seed, the detention site is drawn from 4 candidates with ±60 s timing jitter and cue-phrasing variants**, so the designer can playtest his own design honestly.
  - **Four factions as behavior, not characters:** army squad (6), militia (4), crowd (≈20 civilians with flee/gather/freeze states), medics (2, aftermath only). Faceless UE5 Manny/Quinn puppets driven by sim poses; Mixamo anims retargeted for flee, cower, hands-up, kneel, fall, dead, drag/carry, rifle stances.
  - **One camera:** manual focus, aperture, shutter, ISO; 36-exposure roll; one roll for the day. Film is the resource. No chimping — you don't see the shot until the darkroom.
  - **One editor, one brief:** "Get me the checkpoint." The desk has a lean (pro-government this run). Wire scores the shot on composition × moment × narrative fit; shows you the published frame and its caption as the end screen.
- **The complete run:** brief (text, 30 s) → spawn at the safe house → read the street → position → shoot across the event chain → survive → extraction trigger at 18:00 or when you choose to leave → darkroom: contact sheet of 36, pick three, crop, burn/dodge, caption → wire → one published frame + score + one line of consequence ("Your detention photo ran on page 1. The militia knows your face.").
- **Fail states (M1 rules):**
  - **Hit:** the day ends and the film is lost.
  - **Detained:** you're searched. Confiscation odds depend on where you hid the film (data: bag 0.8 / boot 0.3 / decoy-roll swap 0.1). Survive the search and the day continues.
- **Core mechanic, playable:** proximity-vs-survival is front and center via the detention window; editorial is front and center via the pick-three.
- **Run time-box:** 20 minutes. If a full run exceeds 30, cut sim time, not features.
- **In scope:**
  1. Seeded clock-driven event chain with four faction behaviors (Rust state machines from data) + per-seed variation.
  2. Legibility cues: radio chatter lines, vehicle audio, crowd flow — enough to predict the detention 60 s out.
  3. Viewfinder: exposure triangle, focus, film grain post chain, sub-frame shutter blur, 36-frame roll, no preview.
  4. Scoring (Rust, from sim state): subject-in-frame, face-or-action visibility, timing-to-window, horizon, light direction, blur penalty/bonus by context.
  5. Two fail states as above.
  6. Darkroom: contact sheet, pick three, crop, burn/dodge slider, caption field, **implied faces** (burn/dodge over a hidden face-proxy mask; the thesis feature, ticketed, with an explicit cut path).
  7. Wire: score, published frame, one consequence line.
  8. Deterministic replay: a live UE run's input log replays headless to the same timeline and the same 36 scores; bot for regression and tuning.
- **Explicitly out → PARKED (§4).**

---

## 4. Parked (named, not built)

Rule: adding here is cheap; pulling anything out is a decision gated on M1 proving the loop.

| Item | What it is | Why parked | Un-parks when |
|---|---|---|---|
| Multi-day campaign | Five days, escalating siege, consequences carry | M1 only proves one day | G6 passes |
| Faction memory / reputation | Militia remembers your face; army embeds you | Needs multi-day | Campaign green-lit |
| Embed vs unilateral | Choose access with restrictions vs freedom with risk | Second strategic layer | Campaign green-lit |
| Fixer NPC | Local who gets you places, can be burned | Narrative + sim coupling | Faction memory exists |
| Editor taste model | Learnable desk preferences across days | Needs ≥3 days of data | Campaign |
| Multiple film stocks / lenses | Palette and reach as loadout | Variety, not proof | Scoring feels right |
| Faces | Rendered faces anywhere outside the darkroom | Art wall | Never, probably. Faces are darkroom-only by design |
| Lumen / Nanite / photoreal pass | The expensive look | Art wall + VRAM | Only if a publisher pays for it |
| Voice acting | Spoken radio chatter | Cost | Local TTS only, post-M1 |
| Digital-era variant | Chimping, burst, instant upload, social media | Different game | Separate project |
| Multiplayer / co-op | Two photographers, one event | Scope | No |
| Video / stringer footage | Moving-image capture | Different scoring problem | No |
| Open district / free roam | Larger map, unscripted days | Sim cost | Campaign + event authoring tools exist |
| Real conflicts / real geography | | Discourse, legal, taste | Never |

---

## 5. Feasibility verdict

- **Call: SHIP** (as M1), conditional on G0. The timeline is honest *only because* the art direction is greybox-as-style, the sim and scorer run in cargo with no lease, and content is script-built. The same slice with a photoreal target is RETHINK.
- **Riskiest unknown:** whether the viewfinder post chain makes greybox read as *photograph* rather than *unfinished*. Everything else is known engineering. If the first contact sheet looks like a dev screenshot, the whole premise fails and no amount of sim fixes it.
- **First de-risking prototype (G0, by 2026-11-01):** greybox street, one Manny walking, the full post chain through the shipping SceneCapture path (grain, contrast curve, vignette, halation, handheld shake, sub-frame shutter blur), 12 frames + a 10 s clip. Judged printed at 4×6, 24 h after capture, against pre-registered criteria, with a blind second grader.
- **Second-riskiest:** the detention window being readable 60 s out. G2: 5 hidden seeds, position marker at T-60 s, scored by the bench.

---

## 6. Donors

- **CAGED (primary):** the Rust-sim-as-DLL pattern and its shadow-copy loader (`CagedSimBridge.cpp`), the lease-aware DLL build, cargo-only local CI in throwaway worktrees, `check_*.py` data validators, and `.gitattributes` (`* -text`). Not lifted: its JSON-per-call protocol, `run_headless.ps1` (CAGED-specific modes), its C:/X: repo split.
- **SwingShift (secondary):** its existing post-process look pipeline (`make_look.cmd`, `-run=SwingShiftLook`) and `_build\fab\` frame tools as the G0 starting point. It's a multi-game sandbox, not a two-week toy. Read before lifting.
- **DRILL:** determinism discipline (seeded tick, input log, replay harness) as pattern.
- **KNX Framework:** the engine-as-code / game-as-data stance. The event chain, faction schedules, cues, and scoring weights are data files from day one so Claude lanes can tune without recompiling.

---

## 7. Art direction — greybox as the look

This is the section that keeps the project alive past week four.

- **The world:** flat-shaded, two-tone per material (base + shadow), zero textures, hard edges. Palette: concrete, dust, one accent (red — blood, flags, tail lights). The world is supposed to look like a memory of a place, not the place.
- **People:** UE5 Manny/Quinn, already faceless. Silhouette and posture carry everything. Mixamo anims retargeted with the 5.8 IK Retargeter via editor Python.
- **The photograph:** everything the world lacks, the viewfinder adds. Tri-X-style grain scaled by ISO, contrast curve with crushed blacks, halation on highlights, lens vignette, handheld shake scaled by shutter, motion blur from sub-frame accumulation that is a *feature* at 1/30. Black and white only in M1. The darkroom's burn/dodge is where a face can be *implied* out of grain — the only place faces exist.
- **The rule:** if a screenshot of the world looks worse than a screenshot of a photo from it, the direction is working. The game is ugly on purpose and beautiful through the lens. That's the thesis, not a limitation.
- **Reference points (feel, not copy):** Obra Dinn's one-bit discipline; Umurangi's camera feel; Capa's blurred D-Day frames; the look of a contact sheet under a loupe.

---

## 8. Build lanes & checkpoints

Lanes, ownership, THOR traffic windows, and the ticket list live in EXECUTION_PLAN v0.3. Summary:

| Lane | Owns |
|---|---|
| **L1 Lens** | `stringer_score`, StringerLens module (camera, post, capture, darkroom, wire), Lens content |
| **L2 World** | `stringer_sim`, StringerWorld module (puppets, player pawn, cues), map/events/factions/cues data, World/Audio/Anims content |
| **L3 Pipe** | FFI + SimBridge, StringerCore module, tools, CI, schemas validator, ue-bible, config |

**Gates (Knox = tester and judge; pre-registered, randomized, blind second grader):**

| Gate | Date | Question |
|---|---|---|
| G0 | 2026-11-01 | Does greybox read as photograph? |
| G2 | 2026-11-15 | Can the detention be predicted 60 s out on unseen seeds? |
| G4 | 2026-11-29 | Two clean full runs; feature freeze |
| G6 | 2026-12-13 | Fun on ≥ 2 of 3 days? Un-park campaign or RETHINK |

Missing a gate by more than 7 days triggers a RETHINK review automatically.

Taste work that is Knox-only and cannot be delegated: the editor's voice and lean, caption/consequence copy, the scoring weights' *meaning* (what counts as a good photo of a bad thing), the detention-window feel, the Mixamo download.

---

## Changelog
- **v0.1.1, 2026-10-23.** Aligned with EXECUTION_PLAN v0.3 after the blind audit: CAGED primary donor; sim + scorer in Rust; Manny/Quinn + Mixamo; fail rules fixed (hit loses the film; detention odds from the hide spot); implied faces in scope with a cut path; per-seed variation; calendar gates; Knox as sole tester/judge.
- **v0.1.0, 2026-10-22.** Initial build plan. M1 specced, greybox-as-style thesis, three Claude lanes, day-1 kill test.
