# STRINGER (working title) — BUILD PLAN

**v0.2.0 · 2026-11-22 · KNX/SPC**
Status: M1 restarted under the RETHINK of 2026-11-20 (D71, GATES "RETHINK"). Execution lives in EXECUTION_PLAN v0.4; where they disagree, the execution plan wins.

A war photographer game. The world has to pass as real through the lens: real surfaces and clothed people, black and white, under grain and blur. The original bet, shipping at greybox on purpose, failed G0 on 2026-10-30 (§7, D33). On 2026-11-20 Knox made it a realistic game: a foreign photojournalist in a civil war, in the thematic vein of *Under Fire* (1983). That film is theme only: no names, characters, story or scenes from it (D71).

---

## 0. Constraints & core fantasy

- **Who / cadence:** solo (Knox) + Claude Code lanes running headless against UE on THOR. Knox is the sole tester and judge. Nights-and-weekends human time. Machine time is cheap but not free: THOR has 5+ tenants under the lease system, and lane capacity shares one Claude account.
- **Platform / budget / deadline:** Windows, Steam eventually. Budget ≈ $0 beyond Fab/Quixel/Mixamo freebies and maybe one $100–300 asset pack if the slice proves out. M1 has no calendar (D71). Gates run in order R0, R1, R2, R4, R6, with no dates (Knox, 2026-11-20: "i dont like hard dates"). A gate opens when the one before it has a verdict. **Build budget:** while an open gate waits on Knox, lanes get at most 2 build sessions (a build session = a Claude session that commits), and only on what that gate needs; then building stops until Knox acts. **Retry budget is the stop:** R1 gets 1 retry on named failures, R2 gets 2 retune cycles, R4 is bugs only, R6 has none. A gate that fails past its retries stops the project.
- **Hardware:** RTX 3080 12GB. Lumen (D61), Nanite and virtual shadow maps (D69) are on; their cost together is R1.p. Editor and local models never share the GPU (thor_lease rules bind).
- **Known failure pattern:** projects stall at greybox when systems work and art doesn't exist. Greybox-as-style was meant to remove that wall and failed G0. The wall is now kept low with assets already owned (§7): nothing is bought or modelled for M1. It stalled again in the dressing, 11-12 to 11-22 (D51 to D70), while the gates sat. Look work is now capped to the failures R1 names (D71).
- **Core fantasy (one sentence):** *You are a foreign photojournalist three meters from something terrible, in a world that looks real, and the only things you choose are where to stand, when to press the shutter, and what you send.*

---

## 1. The core (engine vs. content)

- **The system, theme-free:** a *witness* engine — an autonomous multi-faction event simulation the player cannot influence, plus a viewfinder whose shots are scored on composition, timing, and meaning, plus an editorial layer that decides which captured moments become public record.
- **Engine (reusable):**
  - **Clock-driven event sim (Rust, `stringer_sim`, loaded by UE as a DLL).** Factions with objectives, routes, and schedules; events fire on a timeline whether observed or not. The player is a ghost with a body: they affect nothing except their own survival and position. The sim owns all gameplay truth, including player position.
  - **Viewfinder capture + scoring.** UE renders the picture (post chain, capture to disk). The *score* is computed in Rust (`stringer_score`) from sim state + logged camera parameters (subject, faces, action, light, horizon, decisive-moment window). The score never reads a pixel.
  - **Editorial/selection layer.** Contact sheet → pick → caption → wire → consequence. Generic enough to power any "observe and report" game (the sheriff TFO sim shares this skeleton).
  - **Legibility/prediction layer.** Everything the sim does telegraphs 30–90 seconds ahead (radio chatter, vehicle noise, crowd flow). Stealth-game readability inverted: you want to be close.
- **Content (skin):** a fictional country in the early 1990s, a civil war after a federation broke up (D35, D36). One city district, one five-day siege, four sides (government army, insurgents, a militia that answers to neither, civilians), one desk editor, the photographer. Period manual-everything 35mm, film on the body, pictures wired by satellite; period vocabulary in `docs/BANK_SHUTTER_SPEED.md` §1. Fictional so the game cuts without becoming a reenactment: no real place, person, unit or brand.
- **Determinism:** yes, hard. Seeded sim, fixed 30 Hz tick, integer state, replayable from seed + input log. Reasons: Claude lanes can bot-drive runs for regression; scoring tuning is reproducible; "the same day replayed" is a design hook later. Same discipline as DRILL, and the same Rust→DLL-in-UE pattern CAGED runs (its loader is reused; its protocol isn't).

---

## 2. The axis that makes it a game

- **Primary axis (one sentence):** *proximity versus survival under a ticking window* — the best frame is always closer, later, and more exposed than the safe one, and the moment is gone in seconds.
- **Secondary axis (editorial):** *truth versus what runs* — the desk wants a narrative; the player chooses what to submit, and the wire rewards the narrative, not the truth. A neutral observer is a fiction: every frame that runs helps someone, and the consequence line says who (D71). Sides that remember you are parked. Both axes are irreversible: no reshoots, no un-sending.
- **Example decision it forces:** a militia checkpoint is about to detain a family. From the rooftop you get a safe, wide, meaningless frame. From the street you get faces, but you're in the militia's eyeline and the window is maybe eight seconds. You go down, you get the shot, and now you're detained too, and your film might be confiscated depending on where you hid it. Or you stay up, and the shot that runs tomorrow is a rooftop nothing. The player should sweat that every single time.
- **What it must never become:** a shooter with a camera. The player has no weapon, cannot interfere, cannot save anyone. Intervening is a failure state (you drop the camera, the moment is lost, and the sim does not care).

---

## 3. M1 vertical slice (hard cap)

- **Test question:** *"Is one day — brief → shoot → survive → darkroom → wire → score — tense and satisfying for one full 20-minute run?"*
- **One of everything:**
  - **One map:** a single district block, ~200 × 200 m. Three streets, one intersection, one four-storey building with roof access, one courtyard. Greybox geometry, script-built. Player movement runs on the sim's floor graph (street, floors, roof; stairs and ladders are links).
  - **One day:** 08:00 → 18:00 sim time compressed to about 8 minutes real time (D45; it was 15), plus ~5 minutes darkroom/wire. The clock is a cosmetic label; the sim runs in real seconds.
  - **One scripted-but-simulated event chain:** a checkpoint forms (T+0:35) → a crowd gathers (T+2:15) → a detention (T+4:45, ~10-second window) → dispersal with gunfire (T+5:45) → aftermath (T+6:30 onward, casualties and recovery); everything after the checkpoint moves together by up to a minute either way per seed (D45). Each stage fires on the clock; the player's position determines what they can see, not whether it happens. **Per seed, the detention site is drawn from 4 candidates with ±60 s timing jitter and cue-phrasing variants**, so the designer can playtest his own design honestly.
  - **Four factions as behavior, not characters:** army squad (6), militia (4), crowd (≈20 civilians with flee/gather/freeze states), medics (2, aftermath only). Faceless UE5 Manny/Quinn puppets driven by sim poses; Mixamo anims retargeted for flee, cower, hands-up, kneel, fall, dead, drag/carry, rifle stances.
  - **One camera:** manual focus, aperture, shutter, ISO; 36-exposure roll; one roll for the day. Film is the resource. No chimping — you don't see the shot until the darkroom.
  - **One editor, one brief:** "Get me the checkpoint." The desk has a lean (pro-government this run). Wire scores the shot on composition × moment × narrative fit; shows you the published frame and its caption as the end screen.
- **The complete run:** brief (text, 30 s) → spawn at the safe house → read the street → position → shoot across the event chain → survive → extraction trigger at 18:00 or when you choose to leave → darkroom: contact sheet of 36, pick three, crop, burn/dodge, caption → wire → one published frame + score + one line of consequence ("Your detention photo ran on page 1. The militia knows your face.").
- **Fail states (M1 rules):**
  - **Hit:** the day ends and the film is lost.
  - **Detained:** you're searched. Confiscation odds depend on where you hid the film (data: bag 0.8 / boot 0.3 / decoy-roll swap 0.1). Survive the search and the day continues. Hiding costs something: the roll stays in the camera at bag odds until you rewind and stash it, which takes seconds and ends your shooting (H5).
- **Core mechanic, playable:** proximity-vs-survival is front and center via the detention window; editorial is front and center via the pick-three.
- **Run time-box:** 20 minutes. If a full run exceeds 30, cut sim time, not features.
- **In scope:**
  1. Seeded clock-driven event chain with four faction behaviors (Rust state machines from data) + per-seed variation.
  2. Legibility cues: radio chatter lines, vehicle audio, crowd flow — enough to predict the detention 60 s out.
  3. Viewfinder: exposure triangle with a meter, light that changes by place (sun and shade), focus, film grain post chain, sub-frame shutter blur, 36-frame roll, no preview. The negative shows your exposure error. Fire near you shakes the camera; a wall steadies it.
  4. Scoring (Rust, from sim state): subject-in-frame, face-or-action visibility, distance to the subject, timing to the window and to the instant, exposure against the light, horizon, blur penalty/bonus by context, composition and subject pairs if they make the freeze (H6).
  5. Two fail states as above.
  6. Darkroom: contact sheet, pick three, crop, burn/dodge slider, caption field. Implied faces is cut (D71): the cast has faces.
  7. Wire: score, published frame, one consequence line.
  8. Deterministic replay: a live UE run's input log replays headless to the same timeline and the same 36 scores; bot for regression and tuning.
- **Explicitly out → PARKED (§4).**

---

## 4. Parked (named, not built)

Rule: adding here is cheap; pulling anything out is a decision gated on M1 proving the loop.

| Item | What it is | Why parked | Un-parks when |
|---|---|---|---|
| Multi-day campaign | Five days, escalating siege, consequences carry | M1 only proves one day | R6 passes |
| Wounds and gore (D38) | Hit location, wounded behaviour, blood, limb loss | Not needed to prove the loop; VRAM | R6 passes |
| Day 01's six threads (D62 to D64) | Six people's days around the checkpoint chain | Adds 6 people and perf cost; nothing built | R6 passes |
| More look and dressing | Gutted buildings, vehicle meshes, ground, light variants | The stall pattern (§0) | Only against failures R1 names |
| Player collision, new crowd behaviours | Stopping the player; queues, wall-hugging, running crossings | Both change what R2 scores | After R2 |
| Faction memory / reputation | Militia remembers your face; army embeds you | Needs multi-day | Campaign green-lit |
| Embed vs unilateral | Choose access with restrictions vs freedom with risk | Second strategic layer | Campaign green-lit |
| Fixer NPC | Local who gets you places, can be burned | Narrative + sim coupling | Faction memory exists |
| Rival stringer | Another photographer walking the block, always a step closer; a moving cue (D63) | A new faction competing for the player's spots | Day 01's six threads read in free roam |
| Editor taste model | Learnable desk preferences across days | Needs ≥3 days of data | Campaign |
| Multiple film stocks / lenses | Palette and reach as loadout: three bodies, stocks, filters (`docs/BANK_SHUTTER_SPEED.md` §2-3) | Variety, not proof | Scoring feels right |
| Motor drive | Hold to burn frames at about 6 fps | The capture path blocks per shot; needs render-by-replay (bank §2) | Scoring feels right + capture cost measured |
| Set-pieces | Riding a sim-owned mover through scripted chaos: boulevard run, light collapse (bank §6) | Rails remove "where to stand" and void G2. Sequencer can't own truth | G6 logs "replay now = n" with a low tense count, or a RETHINK points at pacing. First out |
| Hotel, scan, uplink | Develop, scan and wire from an exposed roof against a deadline (bank §4) | Needs days and nights | Campaign green-lit |
| Barter and checkpoints | Goods and hard currency buy passage (bank §5) | Needs days | Campaign green-lit |
| Staging | Player acts on subjects; the frame is marked and the desk may find out (bank §7) | Reverses §1 and §2 | Campaign green-lit + Knox reverses §1 and §2 |
| Implied faces (G4-F) | Burn/dodge resolves a face out of grain | Cut: the cast has faces (D71) | Never in M1 |
| Voice acting | Spoken radio chatter | Cost | Local TTS only, post-M1 |
| Digital-era variant | Chimping, burst, instant upload, social media | Different game | Separate project |
| Multiplayer / co-op | Two photographers, one event | Scope | No |
| Video / stringer footage | Moving-image capture | Different scoring problem | No |
| Open district / free roam | Larger map, unscripted days | Sim cost | Campaign + event authoring tools exist |
| Real conflicts / real geography | | Discourse, legal, taste | Never |

---

## 5. Feasibility verdict

- **Call: SHIP** (as M1), restarted under the RETHINK of 2026-11-20 (D71), conditional on R1. The first call rested on greybox-as-style and said a photoreal target was a RETHINK. G0 failed that bet (grader 0 of 12, every note naming mannequins and box buildings), and Knox moved the target (D33). The timeline stays honest only because the assets are already owned and placed by script, and the sim and scorer run in cargo with no lease.
- **Riskiest unknown (D71):** whether the block reads as a real place through the lens, at a frame rate that holds, before dressing eats the project. R1 tests both on frames Knox took in play. *Before D71:* whether a street of real surfaces and MetaHumans holds at 60 fps inside 7 GB with a crowd of 32. Measured (`perfaudit`, D43): on engine LOD it holds with about 5 ms and 0.7 GB to spare, before sim, HUD, puppet sync and gore, and the shutter jumps to full detail for its frames. Everyone at full detail misses 60 fps. The G0 street has 8 figures at full detail. If the crowd stops holding, G0 approved a look the game can't render.
- **First de-risking prototype (G0, closed FAIL; g0d VOID, D71):** the full post chain through the shipping SceneCapture path (grain, contrast curve, vignette, halation, handheld shake, sub-frame shutter blur), 12 frames + a 10 s clip, 24 h after capture, against pre-registered criteria, with a blind second grader. Greybox g0c failed; the retry is g0d on the dressed street.
- **Second-riskiest:** the detention window being readable 60 s out. G2: 5 hidden seeds, position marker at T-60 s, scored by the bench.

---

## 6. Donors

- **CAGED (primary):** the Rust-sim-as-DLL pattern and its shadow-copy loader (`CagedSimBridge.cpp`), the lease-aware DLL build, cargo-only local CI in throwaway worktrees, `check_*.py` data validators, and `.gitattributes` (`* -text`). Not lifted: its JSON-per-call protocol, `run_headless.ps1` (CAGED-specific modes), its C:/X: repo split.
- **SwingShift (secondary):** its existing post-process look pipeline (`make_look.cmd`, `-run=SwingShiftLook`) and `_build\fab\` frame tools as the G0 starting point. It's a multi-game sandbox, not a two-week toy. Read before lifting.
- **DRILL:** determinism discipline (seeded tick, input log, replay harness) as pattern.
- **KNX Framework:** the engine-as-code / game-as-data stance. The event chain, faction schedules, cues, and scoring weights are data files from day one so Claude lanes can tune without recompiling.

---

## 7. Art direction — real through the lens

Greybox-as-the-look was the first direction. It failed G0 on 2026-10-30, and Knox moved the game out of it: "can we go out of greybox so they look like real stufdf?", "Yes, go real" (D33). The test is what a stranger makes of the photograph, so the world has to hold up under it.

- **The world:** Megascans surfaces projected in world space on script-built geometry (`ue/Scripts/dressed_lib.py`), with cut-in windows, shutters, balconies, rubble heaps, weeds and wires. Black and white means only luminance has to hold, which is why owned assets are enough. Lumen (D61), Nanite and displaced surfaces (D69) are on.
- **People:** Epic's preset MetaHumans in premade clothes (`/Game/Cast/Built`: the Fab shirt, jeans and boots, fitted by the MetaHuman tool, D34); Merrick is the player, not the crowd. Anims go through CAGED's Manny-to-MetaHuman retargeter. Knox: "lets just used premade clothes". Stitched outfits tore on other bodies.
- **Wounds and gore (D38):** the horrors of war, mature rated; Knox's reference is the opening of *Saving Private Ryan*. Hit location and severity come from the sim; wounded people crawl, go into shock and die on a clock; blood on skin, cloth, ground and walls; limb loss. All of it made from scratch. Parked until R6 passes (D71).
- **Faces:** the street now has rendered faces, because a mannequin's blank head was the first thing the grader named. The darkroom's implied face (G4-F) is cut (D71).
- **The photograph:** the viewfinder still does the rest. Tri-X-style grain scaled by ISO, contrast curve, halation on highlights, lens vignette, handheld shake scaled by shutter, motion blur from sub-frame accumulation that is a *feature* at 1/30. Black and white only in M1.
- **Done 2026-11-12 (D48):** `L_Block01` is dressed and the sim's people are the preset cast, all at full detail, at about 15 to 22 ms a frame in bot runs against the 33 ms the game needs. Knox dropped the wait for a G0 verdict to get there.
- **Reference points (feel, not copy):** Umurangi's camera feel; Capa's blurred D-Day frames; the look of a contact sheet under a loupe. Corrected list of war photographs in `docs/BANK_SHUTTER_SPEED.md` §8: reference only, never recreated in the game.

---

## 8. Build lanes & checkpoints

Lanes, ownership, THOR traffic windows, and the ticket list live in EXECUTION_PLAN v0.3. Summary:

| Lane | Owns |
|---|---|
| **L1 Lens** | `stringer_score`, StringerLens module (camera, post, capture, darkroom, wire), Lens content |
| **L2 World** | `stringer_sim`, StringerWorld module (puppets, player pawn, cues), map/events/factions/cues data, World/Audio/Anims content |
| **L3 Pipe** | FFI + SimBridge, StringerCore module, tools, CI, schemas validator, ue-bible, config |

**Gates (Knox = tester and judge; pre-registered, randomized, blind second grader):**

| Gate | Order | Question |
|---|---|---|
| R0 | 1st | Does the day run end to end in Knox's hands? |
| R1 | 2nd | Does the block read as real through the lens, at a frame rate that holds? |
| R2 | 3rd | Can the detention be predicted 60 s out on unseen seeds? |
| R4 | 4th | Two clean full runs; feature freeze |
| R6 | 5th | Fun on ≥ 2 of 3 days? Un-park campaign, or stop |

Gates run in order R0, R1, R2, R4, R6, with no dates (Knox, 2026-11-20: "i dont like hard dates"). A gate opens when the one before it has a verdict. **Build budget:** while an open gate waits on Knox, lanes get at most 2 build sessions (a build session = a Claude session that commits), and only on what that gate needs; then building stops until Knox acts. **Retry budget is the stop:** R1 gets 1 retry on named failures, R2 gets 2 retune cycles, R4 is bugs only, R6 has none. A gate that fails past its retries stops the project. The old G0 to G6 dates are retired (GATES "RETHINK").

Taste work that is Knox-only and cannot be delegated: the editor's voice and lean, caption/consequence copy, the scoring weights' *meaning* (what counts as a good photo of a bad thing), the detention-window feel, the Mixamo download.

---

## Changelog
- **v0.2.0, 2026-11-22.** RETHINK of 2026-11-20 (D71): a realistic photojournalist game, *Under Fire* as theme only. New core fantasy and a sharpened secondary axis; no calendar, gates R0 to R6 in order with build and retry budgets; implied faces cut; gore, day 01's threads, extra dressing, collision and new crowd behaviour parked; renderer lines match D61 and D69.
- **v0.1.4, 2026-11-12.** The loop moves toward Pokémon Snap's on Knox's call (D45): §3's day is about 8 minutes, and free play ends on the desk's marks with a shot list and an instant restart. §2's axes and §4's parked list stand.
- **v0.1.3, 2026-10-30.** SHUTTER SPEED handoff audited and integrated (D35): §1 period lock, §3 scoring, viewfinder and hide cost (tickets in EXECUTION_PLAN §5), §4 new parked rows. Hardware line corrected to the card `nvidia-smi` reports. Removed the "light direction" promise: the scorer never had one, and H1's sun and shade replace it.
- **v0.1.2, 2026-10-30.** Out of greybox after the G0 fail, on Knox's call (D33): §0, §4, §5, §7 rewritten; rendered faces moved out of Parked; the riskiest unknown is now the crowd's cost.
- **v0.1.1, 2026-10-23.** Aligned with EXECUTION_PLAN v0.3 after the blind audit: CAGED primary donor; sim + scorer in Rust; Manny/Quinn + Mixamo; fail rules fixed (hit loses the film; detention odds from the hide spot); implied faces in scope with a cut path; per-seed variation; calendar gates; Knox as sole tester/judge.
- **v0.1.0, 2026-10-22.** Initial build plan. M1 specced, greybox-as-style thesis, three Claude lanes, day-1 kill test.
