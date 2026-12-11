# STRINGER

*Working title.* A war photographer game. You are a foreign photojournalist in a civil war, a few meters from something terrible, and the only things you choose are where to stand, when to press the shutter, and what you send.

You have no weapon and can't change what happens. The day plays out on a clock whether you watch or not: a checkpoint goes up, a crowd gathers, someone gets detained, the shooting starts. The best frame is always closer, later and more exposed than the safe one, and it's gone in seconds. You get one roll of 36, no preview, and no reshoots. At the end of the day the desk marks your roll, and what you send runs, for someone.

![The block from a rooftop: the intersection, the checkpoint's barriers, a burning wreck](docs/media/roof_b1.jpg)

*The district block from a rooftop, morning light. One map, three streets, one intersection, and the checkpoint the day turns on.*

---

## How it's built

Two halves with a hard line between them.

- **The sim is Rust.** `stringer_sim` runs the day at a fixed 30 Hz: factions with schedules and routes, a crowd that gathers, freezes and flees, a militia whose attention on you builds while you stand in its eyeline, and the event chain itself. It owns all gameplay truth, including where you are. It's deterministic by rule and CI enforces it: integer state only (centimeters, milli-degrees, ticks), no hash maps, named splitmix64 streams, no wall clock and no threads in the tick. A seed plus an input log replays a day exactly, so bots can play it for regression and the same seed is the same day every time.
- **The score is Rust too.** `stringer_score` marks each frame from sim state and the camera's logged settings: size, closeness, facing, moment, focus, motion, exposure and level. It never reads a pixel.
- **Unreal Engine 5.8 is the front end.** It loads the sim as a DLL through a hand-written C ABI (`sim/include/stringer_abi.h`, layout checked from both the Rust and the C/C++ side), draws the world, drives the people from the sim's poses, and renders the picture. Rendering may be nondeterministic; the game isn't.
- **Data drives the day.** Factions, events, the map, radio cues and scoring weights live in `data/` as JSON, and UE loads them live. The data structs reject unknown keys, and golden fixtures catch any edit that changes behavior.

The camera is fully manual: focus, aperture, shutter, ISO and focal length, with hand shake that grows at slow shutter speeds and shrinks when you crouch. Film is the resource. If the militia searches you, where you hid the roll (bag, boot, or a decoy swap) decides whether you keep it.

## Look development

The project started at deliberate greybox, betting that black-and-white grain would carry it. That bet failed its own blind look test, so the world went realistic: scanned surfaces, MetaHuman people in real clothes, real mocap. The shots below are raw color captures from the in-engine sim view, before the black-and-white develop the player sees through the lens.

![A building's corner blown open by shelling, debris across the pavement](docs/media/high_wide.jpg)

*A shell hole that goes through the wall, with a room behind it. The block is script-built (`ue/Scripts/build_greybox.py`, `dressed_lib.py`), so every hole, wreck and piece of litter comes back the same on every rebuild.*

![The same street and the same corner before and after a weathering pass](docs/media/weathering_before_after.jpg)

*Before (left) and after (right) a weathering pass: a low warm sun through haze, sagging power lines, leak streaks under sills and rooflines, debris piled at the walls' feet, chipped kerbs, and real car wrecks in faded, rusting paint. About 7,000 small pieces were added, all placed by script from their own seeded stream.*

![Close-up of cinder block, brick and painted metal with real surface relief](docs/media/close_cinder.jpg)

*Displaced surfaces. With Nanite on, walls carry real height from their scans instead of flat normal maps, with non-tiling projection so a long wall doesn't repeat. Cinder block reads clearly; fine concrete relief, under a centimeter, still reads flat.*

![A barricade of steel hedgehogs, cones and tyres across the street](docs/media/street_gather.jpg)

*The checkpoint end of the main street, where the crowd gathers.*

![A box truck before and after its paint fix, now olive drab and rusting](docs/media/truck_olive.jpg)

*The sim's truck. The paint used to blend back over a plain white color map and came out pale; now it's olive drab, dusty and rusting at the sills.*

## The cast

Twenty people built from Epic's MetaHuman presets, each set to a real height and build before rigging. The presets' men run 180 to 194 cm; this cast is built for a Central American street around 1980, men 160 to 175 cm, women 148 to 162. Faces were cast by skin tone, and no face plays two sides. The same agent is the same person every day. Full spec list in [`docs/CAST.md`](docs/CAST.md).

![Three militia in dark T-shirts holding rifles](docs/media/militia.jpg)

*The militia, in drab tops and jeans. Every garment is a MetaHuman refitting garment, so it fits the body it was built on.*

![The same militia earlier, all in the same plaid flannel](docs/media/greybox_cast_before.jpg)

*For comparison, the cast a day earlier: everyone in the same plaid shirt, which only shipped two body shapes and ballooned on the heavier builds.*

![Army soldiers in olive shirts and field caps, rifles held by grip and handguard](docs/media/army_rifle_grip.jpg)

*The army. The rifle is held by its grip and handguard: the pose comes from a rifle idle's first frame, with two-bone IK on the left hand.*

![Civilians on the street in work shirts and tees](docs/media/crowd.jpg)

*The crowd, in a civilian palette of plain, faded colors. Colors are set as each garment's own base color, so the cloth keeps its weave and folds.*

![A woman walking down the main street toward the camera](docs/media/crowd_walk.jpg)

*Real mocap: idles, walks and runs from Epic's Game Animation Sample, retargeted to the MetaHumans, with a clip and start offset per person so the crowd doesn't move in step. Hair is drawn as groom strands, seated on each head.*

## Status

Pre-alpha. One map, one day, four factions, one camera, one desk. Development runs in gates, each with criteria written down and sealed before the run it judges ([`docs/GATES.md`](docs/GATES.md)): play the day, then look and performance, then whether the street can be read before things happen, then a full run and feature freeze, then a verdict. A gate opens when the one before it has a verdict, and a gate that fails past its retry budget stops the project. There are no dates.

The plan is in [`docs/BUILD_PLAN.md`](docs/BUILD_PLAN.md) (the what) and [`docs/EXECUTION_PLAN.md`](docs/EXECUTION_PLAN.md) (the how). Every decision, including the ones that reversed earlier ones, is logged in [`docs/DECISIONS.md`](docs/DECISIONS.md).

It's built by one person with Claude Code agents working in lanes (lens and scoring, world, pipeline), each committing under its own name and owning its own part of the tree.

## Layout

| Path | What |
|---|---|
| `sim/stringer_sim` | the deterministic day: world, factions, events, player, ABI |
| `sim/stringer_score` | per-frame scoring from sim state |
| `sim/stringer_ffi` | the C ABI the engine loads |
| `sim/stringer_bench` | headless runner: golden fixtures, replays, cue bot |
| `sim/include` | `stringer_abi.h` |
| `ue/Source` | UE modules: `StringerCore` (sim bridge), `StringerWorld` (player pawn, puppets and vehicles, the road), `StringerLens` (viewfinder, capture, darkroom, desk, HUD, bots) |
| `ue/Scripts` | editor Python that builds the level and the cast |
| `data` | factions, events, map, cues, scoring weights, schemas |
| `tools` | CI, data checks, develop and contact-sheet tools, launch scripts |
| `docs` | plans, decisions, gates, cast, play notes |

## Building

The Rust half builds and tests anywhere:

```bash
bash tools/ci.sh    # fmt, clippy, tests, golden fixtures, fixture replay, data check, ABI header compile in C and C++
```

The game itself needs Unreal Engine 5.8 on Windows and the project's content, which isn't in this repo. `ue/Content` holds licensed third-party assets (Megascans, MetaHumans, Fab packs) that can't be redistributed, so the repo carries the code, data, tools and build scripts, and the content lives offsite. [`docs/CONTENT_PACKS.md`](docs/CONTENT_PACKS.md) lists every pack the build loads and where it goes. Many tool scripts also assume the author's own machine layout.

## License

[Apache License 2.0](LICENSE): code, data, tools and docs, use them however you like. Third-party assets seen in the screenshots (Megascans, MetaHumans, Fab packs) aren't part of this repo and stay under their owners' licenses.
