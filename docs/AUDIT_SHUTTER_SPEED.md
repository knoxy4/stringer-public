# AUDIT — "SHUTTER SPEED" handoff

**2026-10-30 · stringer-spec.** Target: the "MASTER DESIGN & TECHNICAL HANDOFF DOCUMENT" Knox pasted on 2026-10-30, working title *SHUTTER SPEED*. Findings were written and frozen before any plan edit. What the plan took from it is D35; the parked material is in [BANK_SHUTTER_SPEED.md](BANK_SHUTTER_SPEED.md).

**Scope.** Read: the whole handoff; `docs/EXECUTION_PLAN.md`, `BUILD_PLAN.md`, `DECISIONS.md`, `GATES.md`, `PLAY.md`; `sim/stringer_score/src/lib.rs`; `sim/stringer_sim/src/sim.rs:940-1138`; `sim/include/stringer_abi.h`; `data/scoring/weights.json`, `data/events/day01.json`, `data/editor/desk01.json`; `tools/develop.py`; `ue/Source/StringerLens` capture, play and viewfinder paths. Three research agents checked the handoff's history and hardware against outside sources, without my suspicions in their briefs.

**Verdict.** Don't adopt it as written: its centre (rails, Sequencer truth, Lumen, UE-side scoring, a real war) contradicts the signed gates and the locked boundary. Adopt the mechanics underneath it. Read against the code, it exposes five holes in the current M1, and those are worth more than anything it proposes to add.

---

## [FLAG] Legal and taste exposure

Not legal advice. A lawyer reads this before any public release.

- **A living photographer's name on a minigame.** "The Ron Haviv Roll-Swap Minigame" uses a real person's name and work to sell a mechanic. Removed from everything the plan took. The mechanic survives unnamed (H5).
- **Named real perpetrators and sites.** "Arkan's Tigers", "Bosnian Serb mortar batteries", Bijeljina, Sarajevo and Vukovar as a game setting with scripted executions. BUILD_PLAN §4 already says "Real conflicts / real geography: Never", and §1 says why the country is fictional.
- **Real brands as game items.** Nikon, Leica, Kodak, Fuji, Ilford, Apple, Inmarsat, Volkswagen, Marlboro. Fine in a private design note. Period-accurate invented names before anything ships. Tobacco branding is the worst of them.
- **Identifiable victims in the reference list.** Several entries name people photographed as children or at the moment of their parents' death, and one is a naked child. The list is reference only: never recreated in the game, never used as a prop or an unlockable, never shipped.

---

## Findings

Severity: **crit** breaks a signed gate or a locked boundary; **major** the feature doesn't work or the claim is false in a way a lane would build on; **minor** cost is local.

### Against the canon

| ID | Sev | Pass | Finding | Evidence | Cost | Fix |
|---|---|---|---|---|---|---|
| C1 | crit | 2 | Level Sequencer owns set-pieces and "Apex Windows" live in Sequencer animations, so gameplay truth sits in UE. | Handoff §3.1, §3.3. D4; EXECUTION_PLAN §2 | `stringer_bench` replays with no UE, so it can't reproduce those windows. **G4.c** (same 36 ShotResults) can't pass | Windows and events stay sim data. Sequencer stays cosmetic if ever used |
| C2 | crit | 4 | Rails remove the player's position from the game. | Handoff §3.1. BUILD_PLAN §0: "the only choice being where to stand and when to press the shutter"; §2 primary axis | Removes the fantasy and voids **G2**, whose whole test is choosing a position 60 s out. Its strawman ("empty 4km sandbox") isn't this game: M1 is 200 × 200 m with a timed event chain | Rejected for M1. Parked with a trigger (bank §6) |
| C3 | crit | 2 | `FFilmFrameMetadata` scores in UE: floats, skeletal raycasts, and `ExposureDeltaEV` "read from center-weighted Lumen scene luminance". | Handoff §4.2. EXECUTION_PLAN §2: "The score never reads a pixel"; `sim/clippy.toml` determinism rules | Nondeterministic score, no headless replay, **G4.c** fails. The existing `ShotResult` already carries most of it as integers | Rejected. New terms go in `stringer_score` and ABI v4 (H7) |
| C4 | crit | 4 | Real war, real factions, real people. | Handoff §2. BUILD_PLAN §1, §4 | See [FLAG]. Reverses a "Never" | Kept fictional, period locked to the early 1990s (D35). Knox can overrule in one line |
| C5 | major | 2 | Lumen is the premise of the "EV trap" and a named engine pillar. | Handoff title block, §3.1 archetype 2, §4. `ue/Config/DefaultEngine.ini:7-13`; BUILD_PLAN §4 | Lumen is off by canon, and 60 fps at 7 GB with 32 MetaHumans is already the riskiest unknown. The mechanic never needed it: the score reads a sim value and the picture reads a capture | Mechanic adapted without Lumen (H1). Lumen stays parked |
| C6 | major | 4 | Zippo, whistle and flash make subjects react to the player. | Handoff §3.3. BUILD_PLAN §1: "they affect nothing except their own survival and position"; §2: "cannot interfere" | Reverses the design's thesis, and a lane can't square that with canon | Parked as staging, tied to the editorial axis (bank §7). Knox's call |
| C7 | major | 2 | The capture and develop design conflicts with shipped decisions. `CaptureSceneDeferred()` renders "the next time the main view is rendered" (`SceneCaptureComponent2D.h:286-288`), not on "the exact frame", and one capture can't hold a shutter's blur. | Handoff §4.1. D9, D21, D27; `StringerLensCapture.cpp:69`; `StringerPlayRunner.cpp:255-261` | Throws away sub-frame accumulation, the offline `develop.py`, and the D27 rule that the picture renders the scorer's smear. An HLSL compute pass adds a shader module and a lease for no gain, since nobody sees the frame before the darkroom | Rejected. Film defects can go in `develop.py` |
| C8 | major | 4 | The handoff adds roughly a dozen systems: three bodies, film stocks, filters, set-pieces, suppression, catalysts, juxtaposition tags, hotel hub, scanner, uplink, barter, checkpoints, roll-swap. Freeze is 2026-11-29. | BUILD_PLAN §4 rule; EXECUTION_PLAN §5. Still open: `L_Block01` and `StringerPuppetSync` dressing, perf, G4-F, anims | Multiple film stocks / lenses is already parked "until scoring feels right". Taking them now misses G4 | Six small tickets in M1 (H0-H6), the rest parked, each with a trigger |

### Inside the handoff

| ID | Sev | Pass | Finding | Evidence | Fix |
|---|---|---|---|---|---|
| I1 | major | 2 | `bMakingEyeContact` is inverted as written: "Head LookAt vector is within 5 degrees of Lens Forward Vector" is true when the subject faces the same way as the camera, away from it. It also ignores where the subject stands in frame. | Handoff §4.2. Correct version already shipped: `stringer_score/src/lib.rs:315-319` compares subject yaw with the bearing to the camera | Don't port. Keep `face_pm` |
| I2 | major | 2 | The formula doesn't fit the score. Apex 3× × intimacy 3.5× against voyeur 0.3× is a 35× spread before the "exponential" juxtaposition, on a score the ABI bounds at 0..1000 (`stringer_abi.h:153`). Good frames saturate at 1000, and the pick-three lives at the top of the range. Any zero term also wipes a frame. | Handoff §3.3; `axis_check` numbers below | Additive terms, as `score_shot` does today |
| I3 | major | 1 | `U_decay` is never defined anywhere. `K_risk` measures framing and focal length, not risk. | Handoff §3.3 | Dropped. Risk stays in the fail rules; proximity is H2 |
| I4 | major | 1 | Declared, never consumed or set: `bWasStagedByPlayer` (no way to move a prop exists), the "FraudRisk hash", `bContainsWarCrimeEvidence` (nothing sets it). `UFilmRollItem` and `SContactSheetWorkbench` are named but defined nowhere; grep finds neither in the repo. | Handoff §4.1-4.2, §2.3 | Not ported. The darkroom exists as an AHUD canvas (`StringerDarkroom.cpp`) |
| I5 | minor | 2 | The scoring ladder pays out for a child's toy beside an execution as "Pulitzer-tier". The tag mechanism is sound and works from sim flags with no `FGameplayTag`; the payout is a statement about the game's morals. | Handoff §3.3. BUILD_PLAN §8: "what counts as a good photo of a bad thing" is Knox-only | H6 keeps a capped pair table with Knox's numbers. No props in M1 |
| I6 | minor | 3 | Seams from generation: "exclusivamente" (Spanish), "mult-second", "fast desert rewinding" in a Balkan winter, "Pester Balls" from another game. | Handoff §1, §4.1, §3.3 | Keep the doc out of canon as written |

### Hardware and arithmetic

Items resting on forums or retailers are marked [secondary]. Full source list in bank §9.

| ID | Sev | Claim | What holds | Source |
|---|---|---|---|---|
| F1 | major | "Nikon F3HP / FM2 (Manual Mechanical SLR)" | The F3's shutter is electronic: with a dead battery a backup lever fires one speed, about 1/60. Only the FM2 is fully mechanical. A battery-failure mechanic built on the table is wrong for the F3 | eecs.yorku.ca/~oz/nikon/bodylens/F3.htm |
| F2 | major | "6 to 8 minutes at 2400 baud" for a 500 KB JPEG | 27.8 min at best. 6-8 min carries 108-144 KB at that rate. 6.9 min fits 9600 bit/s, which is Inmarsat-A; Inmarsat-M runs 2.4 kbps | Arithmetic; wavecom.ch systems table |
| F3 | major | A 35-pound "Inmarsat-A / Inmarsat-M parabolic dish suitcase" | Two different machines. A: fold-up dish about 120 cm, under 30 kg (66 lb) by 1989. M: flat panel, about 9-13 kg, no dish. 35 lb fits neither | ethw.org MTI milestone; kddi.com 1996 release |
| F4 | major | The roll-swap is "modeled" on Haviv at Bijeljina, under gunpoint, in 4 seconds, into a sock | By the published accounts: rolls hidden beforehand, the rolls in the cameras surrendered when Arkan demanded film, the hidden film flown out later. No gunpoint swap, no sock, no 4-second minigame. Re-checked by me | theglobeandmail.com article25016202; encyclopedia.com "Pictorial Guide to Hell"; detektor.ba 2015 |
| F5 | major | 4 s for rewind + palm + reload; elsewhere 10 s for rewind + reload | Nikon lists F4s power rewind at about 8 s per 36 exposures, so 4 s can't happen even with a motor, and the two figures disagree. Hand crank unsourced: [Probably] 15-30 s, my estimate | scribd F4 manual [snippet] |
| F6 | major | The kit runs on f/1.4: suppression "forces" f/1.4 or f/2, archetype 2 is shot at f/1.4, and SLRs "view wide-open at f/1.4" | Only slot 3 has f/1.4. Slot 1 is f/2.8, slot 2 f/2.5 or f/2.8 | Handoff §2.1 against §3.1, §3.2, §4.1 |
| F7 | minor | Red filter brings out "blood contrast" | Backwards: red lightens red subjects, so blood moves toward skin tone and contrast falls. Green darkens it. The blood case is the general rule applied, no source mentions blood. #16 is about 1⅔ stops, not 1.5 | Filter tables: dofmaster.com, Tiffen #56 |
| F8 | minor | "8 stops" from f/1.4 1/60 to f/8 1/1000; "blazing midday sun" = EV 14 | 9.09 stops. Full sun is about EV 15. The settings match the claimed scenes only at about ISO 400, where interior reads EV 4.9, not 6 | `axis_check`; Sunny-16 |
| F9 | minor | Flat "hand-hold down to 1/30" | Ignores focal length. 1/30 on a 180 mm is not steady, and `weights.json:29` already has the 1/focal rule | `weights.json:29` |
| F10 | minor | Flash at 1/250 | Works on the F4 and FM2n only. F3 1/80, FM2 1/200, M6 1/50 | Nikon history; eecs.yorku.ca |
| F11 | minor | M6 rangefinder base "68mm" | Mechanical base 69.25 mm, effective 49.86 mm at 0.72× | lens-db.com |
| F12 | minor | Cold wash water causes reticulation | Largely a myth on modern pre-hardened emulsions [secondary]. Fine as drama, wrong as physics | photrio.com; Ilford chart |
| F13 | minor | Mortar crews triangulate the uplink | No source found, for the act or the fear. Satphones can be located only from relatively close by | rferl.org 2012 |
| F14 | minor | Period and label slips | "Fuji Press 800" probably post-dates 1995 (inference, no launch date found). EOS-1N on sale only from Nov 1994. Provia 100 under that name from about 1993-94. "High-Speed Motor Drive" on an F4 is the MB-21 grip. Tri-X ±3 stops overstated (about 1 under, 2-3 over [secondary]). Holiday Inn is modernist, nobody calls it brutalist. LS-10 dates to 1993; "in field use" is unsupported. The Leafax was self-contained and needed no PowerBook | Bank §9 |

### Holes in the current plan the handoff exposed

These stand whatever happens to the handoff. Checked by reading the code and by `axis_check` below.

| ID | Sev | Finding | Evidence | Cost | Fix |
|---|---|---|---|---|---|
| E1 | major | **The photograph doesn't show the exposure.** `develop()` meters every frame back to `KEY` and takes only `iso`. Aperture and shutter never reach the picture, so a frame six stops over develops like a correct one while `exposure_pm` scores it near zero. | `tools/develop.py:102`, `:144`. Breaks the D27 rule, "the photograph and its score can't disagree" | "Exposure triangle" (BUILD_PLAN §3 item 3) is invisible in the only place the player judges it. The handoff's whole exposure design rests on it | H0 |
| E2 | major | **Exposure is one setting all day.** `scene_ev_milli` is a single constant, and the HUD has no meter. | `data/events/day01.json:5`; `sim.rs:1046`; no meter in `StringerStreetHud.cpp` or `StringerHUD.cpp` | Set the dials once at the safehouse and never touch them. Not a decision | H1 |
| E3 | major | **The primary axis isn't in the score.** Size credit is image height, so a longer lens buys it from safety: an 85 mm at 21.25 m scores the same size credit as a 28 mm at 5 m, with detection gain 0.68 vs 0.93 and stray-fire scale 0.65 vs 0.92. Nothing else reads distance. | `lib.rs:267-268`; `weights.json:19`; `day01.json:30-43`; `StringerViewfinder.cpp:7`; `axis_check` | "The best frame is always closer" is false in the scorer. On the score and the fail rules alone, not on play, standing back to 21 m wins | H2 |
| E4 | major | **The timing term is flat.** Every tick of the 10 s detention window scores `timing_pm` 1000, and every other tick scores its stage's constant. Per-state `weight_pm` still moves `subject_pm` when an agent changes state, but nothing rewards the instant. | `sim.rs:1023-1029`; `day01.json:9-18`; `data/factions/*.json` | "When to press" is half the core fantasy. Inside a stage the timing term is worth nothing: 300 ticks, all equal | H3 |
| E5 | major | **Hiding the roll is free, so it's no choice.** `H` flips the spot at any time at no cost, and `decoy` (100 per-mille) dominates: set it at tick 0 and forget it. | `sim.rs:827`, `:954`; `StringerViewfinder.cpp:71`; `day01.json:38` | D8's only tension is gone, and the roll is hidden while it's still in the camera shooting | H5 |
| E6 | minor | BUILD_PLAN promises terms the scorer doesn't have: "light direction" (§3 item 4) and composition (§3, §1). | `lib.rs:325-334` has seven terms and neither of these | The doc over-promises | H1 gives sun and shade. H6 gives composition. Doc line corrected |
| E7 | minor | Lens changes are instant and free across 28/35/50/85 mm. | `StringerViewfinder.cpp:7`, `:69-70` | Weakens E3's fix: rack to 85 mm, shoot, rack back | H2 |
| E8 | minor | `develop.py:100` calls Rec.601 weights "orthochromatic-leaning". Ortho film barely sees red, so the comment is wrong, and neither this mix nor Rec.709 is a panchromatic film response. | `tools/develop.py:100`, `:113` | A G0-path look dial. **Must not change before g0d is judged** | Post-verdict ticket (bank §3) |
| E9 | minor | Stale canon, none of it new: EXECUTION_PLAN header version; its §2 "ABI (v1)" (it's v3); "UMG" for the darkroom (no UMG or Slate in `ue/Source`); BUILD_PLAN "RTX 3080 Ti" (`nvidia-smi`: RTX 3080, 12288 MiB, this session); §1 "Flat-shaded faceless world"; §3 "Greybox geometry", "Faceless UE5 Manny/Quinn"; §8 "the Mixamo download". `ue-bible` reports `FGameplayTagContainer` and `PF_FloatRGBA` NOT FOUND; both are real (`GameplayTags/Classes/GameplayTagContainer.h`, `Core/Public/PixelFormat.h:28`). | As cited | Misleads the next lane | Hardware and §1 lines fixed with this change; the rest listed for the next doc pass; bible gap N12 |

### `axis_check` output

Python port of the scorer's size term and the fail rules' range terms, reading the real data files. Python on purpose: a `perfaudit` held the GPU, and cargo breaks quiet GPU. H2's acceptance test makes the same claim in `stringer_score`.

```
focal  dist_m  size_pm  detection_gain  stray_fire_scale
   28    3.00     1000           0.955             0.950
   28    5.00     1000           0.925             0.917
   28    7.00     1000           0.895             0.883
   28   21.25      329           0.681             0.646
   35    8.75     1000           0.869             0.854
   50   12.50     1000           0.812             0.792
   85   21.25     1000           0.681             0.646
   85   30.00      708           0.550             0.500
   85   40.00      531           0.400             0.333
```

Handoff arithmetic: 500 kB at 2400 bit/s = 27.8 min; at 9600 bit/s = 6.9 min. f/1.4 1/60 = EV100 6.88; f/8 1/1000 = EV100 15.97; the change is 9.09 stops, not 8. Intimacy 3.5 / voyeur 0.3 = 11.7×; with apex 3× = 35×. Apex 0.4 s = 12 ticks. A 5.7 fps motor burns 33 frames in 5.8 s.

---

## Reference list: 50 entries against outside sources

**13 hold, 15 are wrong, 18 are disputed or overstated, 4 can't be settled.** A list that labels itself "verified" is wrong on names, units and places in nearly a third of its entries. **None of its four "Verified Audit Notes" holds as written:** #4 overstates ("fraudulently", "his own"), #7 misplaces the staging (the trench mortar school is where the bursts were shot), #9 overstates ("proved", and no source says "training exercise"), #16 overstates ("physically and chemically impossible", "forensic historians conclude", and Riley is the best candidate, not a confirmed identification). None of this is load-bearing for M1: the list is reference only. It would have been if it reached copy. The corrected list with sources is bank §8.

The wrong ones:

| # | Handoff says | Sources say | Source |
|---|---|---|---|
| 1 | "US Army surgeon Pedro Vander Linden" | Chief Surgeon of the Mexican Medical Corps, captured at Cerro Gordo | militaryimagesmagazine.com/?p=372 |
| 11 | Vinnitsa, Einsatzgruppen soldier, "Walther PPK" | Berdychiv citadel, probably 28 Jul 1941 (Matthäus 2023), Einsatzgruppe C. No source names the pistol | en.wikipedia.org/wiki/The_Last_Jew_in_Vinnitsa |
| 14 | "levels an MP 40"; Konrad as photographer | MP 28, pointed down toward the boy. Konrad or a Propaganda Company member, unproven | pov.imv.au.dk/Issue_15/section_1/artc2A.html |
| 15 | "coxswain's view" | Sargent was Chief Photographer's Mate. The coxswain was someone else | archives.gov "Into the Jaws of Death" |
| 17 | W. Eugene Smith; "Cpl Thomas E. Weaver" | Ray Platnick; Pvt Theodore J. Miller, off Engebi, Feb 1944. A rival ID exists. Re-checked by me | historynet.com "The Haunted Eyes of Pvt. Miller" |
| 20 | Bourke-White credit | Pvt Harry Miller, Signal Corps, 16 Apr 1945 | encyclopedia.ushmm.org |
| 21 | "Five Marines and a Navy corpsman" | Six Marines. USMC corrected in 2016 (Schultz for Bradley) and 2019 (Keller for Gagnon) | marinecorpstimes.com 2016-06-23 |
| 27 | Micha Bar-Am | Micha Perry. Adan is the man on the pole | ynetnews.com L-4635640 |
| 29 | Chosin, frostbite, sub-zero | Naktong River, Pusan Perimeter, summer 1950, rain. Nearly out of ammunition is right | art.nelson-atkins.org objects/51001 |
| 31 | "his co-pilot bleeds out" | 1st Lt James Magel, co-pilot of a different helicopter, YP-3 | historynet.com "One Wild Ride" |
| 34 | Operation Irving, "paratrooper" | 30 Jan 1966, An Thi. Irving was October. Treating a 1st Cav soldier | en.wikipedia.org/wiki/Operation_Irving; Huet accounts |
| 38 | Colour on a "personal Leica" | Reversed: Army Leica for B&W, personal Nikon for colour | time.com/5200422 |
| 41 | "airborne family" | They ran from a car on the tarmac | en.wikipedia.org/wiki/Burst_of_Joy |
| 42 | "from the UPI bureau roof" | A balcony of the UPI office, about four blocks away | upi.com 2015-04-28 |
| 49 | Ali Shallal al-Qaisi | Abdou Hussain Saad Faleh. The NYT corrected this in March 2006 | nbcnews.com wbna11892241 |

The dispute most worth knowing: **#40, "The Terror of War".** World Press Photo suspended the attribution to Nick Út on 16 May 2025 after the documentary *The Stringer*; AP keeps its credit. Re-checked by me (worldpressphoto.org/news/2025/authorship-attribution-suspended-for-the-terror-of-war). It's a live dispute over who gets credit for a picture, about a stringer, in a game called STRINGER. Worth knowing before a stranger brings it up.

---

## Disposition of every handoff element

| Handoff element | Call | Where |
|---|---|---|
| Suppression tax, tremor under fire | **Adopt, adapted** (proxy from bursts, no projectiles) | H4 |
| Physical bracing | **Adopt** | H4 |
| Apex window | **Adopt, adapted** (sim state changes, timing term, no ×3) | H3 |
| Focal-length honesty, Capa intimacy | **Adopt, adapted** (additive distance term, no ×3.5, no real name) | H2 |
| Rule of thirds, three planes | **Adopt, adapted** (from capsules, no raycasts). First to cut | H6 |
| Juxtaposition bonus | **Adopt, adapted** (capped pairs from sim flags, Knox's numbers) | H6 |
| Dynamic light collapse, EV trap | **Adopt the idea** (light by place, meter). Wall collapse parked | H1, bank §6 |
| Exposure latitude, slide punishing errors | **Adopt the base** (picture shows exposure). Slide parked | H0, bank §3 |
| Roll-swap | **Adopt, adapted** (timed, ends the roll, unnamed) | H5 |
| Lens swap is costly (the point of the three bodies) | **Adopt the point** (timed swap) | H2 |
| 36-frame bait trap | **Adopt as authoring** in W5: M1 has one roll and no reload, so the trap already has teeth | §5 W5 |
| Panning through a moving subject | **Already built** (`lib.rs:226-228`, test at `:519`) | none |
| Eye contact | **Already built, correctly** (`lib.rs:315-319`) | none |
| Period hardware and vocabulary | **Adopt as period lock**, invented names at ship | D35, bank §1 |
| Reference photographs | **Reference only, corrected** | bank §8 |
| Three bodies, film stocks, filters | **Park** | bank §2-3 |
| Motor drive | **Park**: `CaptureShot` blocks on sub-frame captures, readback and a disk write (`StringerPlayRunner.cpp:255-264`). Cost unmeasured; needs render-by-replay | bank §2 |
| Hotel hub, scan, uplink | **Park** | bank §4 |
| Barter, checkpoints, factions | **Park** | bank §5 |
| Set-pieces, rails | **Park** with a trigger | bank §6 |
| Catalysts, staging | **Park**, Knox's call | bank §7 |
| Rangefinder patch | **Park** with the bodies | bank §2 |
| Lumen, compute-shader develop, UE-side scoring structs, Sequencer truth, Slate workbench | **Reject** | C1, C3, C5, C7 |
| Real war, real names | **Reject** unless Knox reverses "Never" | C4 |
| Title *SHUTTER SPEED* | **Unchanged**: STRINGER stays the working title | Knox's call |

## Gate check

No signed criterion changes and no amendment is needed. G0: nothing lands in `L_LookTest` or the look path of `develop.py` before g0d is judged. G2: H0-H6 touch no cue, site draw or `cues` RNG stream; sealed seeds stay valid. G4.c: every new term is sim-side, so replay still proves it. G6: unchanged. A second G0 fail means RETHINK under GATES, and this audit and the bank become inputs to that review.

## Design seats

- **Knox at G6** wants to feel something inside 20 minutes. Fights the axis owner: rails give adrenaline at once, while a 15-minute day can be fifteen minutes of waiting.
- **The axis owner** wants only position and timing to matter. Fights the G6 seat on rails, and wins for M1 because G2 and the fantasy die otherwise.
- **The calendar** has 30 days to freeze with `L_Block01` and the puppets undressed. Fights everyone over H6, and fights the axis owner over H3.
- **The determinism lane** wants nothing in UE that replay can't see. Fights the render seat over light: a sim EV can't know about a dust cloud. Accepts that, because the picture and the score only need to agree on stops, which H0 and H1 give.
- **The stranger with a lawyer** wants no real names. Fights the handoff's strongest quality: the Bosnia specifics are what make it vivid, and "a fictional country" is duller. That loss is real, and it's the price.

Where they stayed apart: the G6 seat and the axis owner never agreed. The compromise is a trigger, not a resolution: if G6 logs "replay now = n" with a low tense-moment count, set-pieces are the first thing out of Parked.

## Verified clean

- **Every engine symbol is real.** `CaptureSceneDeferred`, `bCaptureEveryFrame`, `UCineCameraComponent`, `ULevelSequencePlayer` by `ue_bible exists`; `FGameplayTagContainer`, `PF_FloatRGBA` in engine source. The handoff's problem is the design, not hallucinated API.
- **Hardware that holds:** F4s 5.7 fps on the MB-21; FM2 fully mechanical; M6 mechanical cloth shutter, battery only for the meter; Velvia 1990; HP5 Plus 1989; #8 and #25 filter factors; C-41 at 100°F; panchromatic blue response; Deutsche Marks as hard currency; cigarettes and diesel as barter; Holiday Inn as the press hub; French VABs in UNPROFOR; SB-24 in period.
- **Its critique of the rangefinder fake is right:** a screen-space offset has no disocclusion data.
- **Panning and eye contact** already work in `stringer_score`, with tests.
- **13 reference entries** (bank §8).
- **No gate result, ledger line or `runs/` file** was read or changed by this audit. `runs/*/seeds.json` not opened.

## Cold read

I re-read this report as written, without my notes. Changes: I1 narrowed to "as written", since the handoff's line is a code comment, not an implementation. E4 narrowed to `timing_pm`, because per-state `weight_pm` in `data/factions/*.json` still moves `subject_pm` as agents change state, so the score isn't flat even though the timing term is. E3's "dominant" now says what it rests on (score and fail rules, not play). F5's hand-crank figure and F7's blood case stay marked as mine. The one finding that deserves a second reader is C4's "Never" reading: it's a judgement about what a fictional setting can carry, and I wrote the fix too.

## Not audited

Feel: no H ticket has been played, and the numbers are starting values. Perf: `perfaudit` timings don't exist yet, so the cost of `CaptureShot` under a burst is unmeasured. G0 frames: not opened, per N4 and S10. Outside sources are as cited by the research agents; I re-checked only what's marked. Not legal review.

## What I'd bet against myself on

1. **Rails.** If M1 fails G6 it will likely be pacing, and the handoff's instinct will have been right. I rejected the means, not the worry.
2. **E3's size.** A distance term in an additive mix may be too weak to move anyone, or the fail rules may already drive players back further than the sum shows. Only play settles it.
3. **The 0.4 s apex.** Taken from the handoff as a starting value. With no telegraph it's a reaction test, and at 30 Hz input it may read as luck.
4. **"Fictional" as a defence.** A fictional early-1990s post-federation war with a besieged city will still read as Bosnia. C4's fix holds only if nobody writes a direct analogue of a specific atrocity. That line takes Knox's eye on the copy, and a second reader before release.
