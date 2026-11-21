# Where STRINGER stands, for the next session

Written 2026-11-15 by stringer-spec at the end of a long session on `L_Block01`. Replace this file when it goes stale; the record is `docs/DECISIONS.md` (D52 to D68; D62 to D64 are the day 01 story, another session's) and the board.

## State

- `main` is committed and CI-clean; nothing is pushed. Knox pushes when he says so.
- `ue/Content` is not in git. The level on disk was built from `ue/Scripts/build_block01.py` as committed. If in doubt, rebuild it: `tools\run_stringer.ps1 -Mode block01 -By <lane>` (about 5 minutes, editor lease).
- Knox has not played any of this. He judges from frames, and his last word on the look was: "hella floatiung shit, thats no good, this still looks like original quake engine".
- The comparison page he asked for is https://claude.ai/artifact/6dZeA79aCMA4eDkzkXTHuX: twelve frames beside the reference photographs. Its frames predate D60 and D61, so re-shoot it before showing it again (the scripts were scratch and are gone; the method is in D60).

## What changed this session

| D | What |
|---|---|
| D52-D55 | Clutter and grime; the ten-point polish pass; dressing from the reference photographs; people walk round props |
| D56 | Second reference pass: wrecks, tram track, empty windows, burnt roof, water, stumps, kiosks, stalls |
| D57 | The ground: crowned uneven road (`AStringerRoad`), kerbed pavements, craters; feet, eye and camera ride it; the sim stays flat |
| D58 | Textures laid on from three sides at life size (`M_WorldTri`); weathered flat colours; craters as pits; banks as terrain |
| D59 | Detail on fronts, walls, roofs and at the posts |
| D60 | Real meshes from two CAGED packs for rubble, hedgehogs, tyres, sandbags, cans, the posts' kit, washing; flat cards cut |
| D61 | Lumen on for the whole project (Knox: "Yes, turn it on"), and asked for in every scene capture so photographs match the finder |
| D65 | Eight shell holes through upper-floor fronts, each with a wrecked room behind it |
| D66 | The north-west block's blown corner made real: a hole in each face into one gutted room |
| D67 | Dirt on the ground: gutter silt, dust, mud tracks, brick under hit walls, loose stone |
| D68 | The dirt in the road's own surface: mud in the gutters and dips, wet where lowest, dust on the crown |
| D69 | (2026-11-21, another session) Nanite and VSM on for the project; the block's axis-aligned boxes get displaced surfaces (`M_WorldDisp`, `MI3_*`), ported from Fat Cap's recipe. Cinder joints read; concrete relief is under a centimetre and reads flat |

## What is still wrong, worst first

1. **Wall damage is eight holes and one blown corner (D65, D66).** They go through, with broken brick edges and a room behind each. Everything else on a wall is still a stain: no missing floors, no fallen roofs, no pocked render. `Scene_UnfinishedBuilding` (in `ue/Content`) has wall, pillar, beam and stair pieces at 4 m modules for a gutted building.
2. **The buildings are boxes.** One gutted building from the pack's pieces would be the next step.
3. **Still built from plain shapes:** cars, buses, the tram, kiosks, stalls, shelters, phone boxes, lamps, the truck. No mesh for them is on disk. City Sample Vehicles is in Knox's Fab library; he downloads Fab items himself.
4. **The ground (D67, D68).** The road surface carries mud, wet mud and dust, and reads at eye level in the gutters and near ground; the broad crown of main street toward the sun still looks clean. Pavements and the courtyard have only decals.
5. **The light is a low sun; the references are flat overcast.** An overcast, wet variant is Knox's call and has not been asked for.
6. **Nobody does anything but walk.** Queueing at the standpipe, keeping to walls and running the open crossings are sim behaviour and change what G2 measures: Knox's call.
7. **The player walks through everything.** Stopping him changes where a photographer can stand, which G2 scores: Knox's call.

## Not verified

- D69: frame time and VRAM with Lumen, Nanite and VSM on together are unmeasured. The G0 street renders with Nanite on now and was not looked at. Any material on a Nanite mesh needs the Nanite usage or draws the default material in game (D69).
- No sound has been heard by anyone. Head turns, the photographer's shadow and the muzzle flash ran without errors and were never seen in a frame.
- Frame time has only been read off bot runs: 20.5 to 21 ms a tick on a quiet GPU at D66, against a 33 ms budget. A perfaudit in Window B (06:00 to 07:00) is owed, and more so now that Lumen is on.
- With Lumen on, the G0 street (`L_LookTest`) renders differently from when its frames were taken. Nothing there was rebuilt or re-captured. Anyone touching G0 must read `.claude/skills/stringer-gates` first.

## Rules that bit this session

- **Disk.** Do not take a content snapshot before every rebuild: the level is rebuilt from the script. One per session at most. Knox noticed 100 GB gone; 82 GB was given back and `snap_content.ps1` now keeps 3. Prune `_shots\simview` and `_scratch\playbot` as you go.
- **Look before you report.** Shapes that were fine in a description were wrong in a frame nearly every time: smooth spheres read as eggs and domes, flat boxes read as cards. Shoot a frame with the sim view's own cameras (`-StringerSimViewAt=name/x/y/z/lookx/looky/lookz/mm:...`) before saying a thing reads.
- **A level can save with no materials.** It did once (D58). `materials()` raises now; if a build "succeeds" in under two minutes, check a frame.
- **Scene captures drop Lumen** unless the component asks for it, and need warm-up frames after the camera jumps (D61).
- **`dressed_lib.py` is shared with the G0 street.** Anything new for the block goes in under a new name (`M_WorldTri`, `MI2_*`, `mottled`) or is swapped in at the top of `build_block01.py`'s `main()`.

## Good next moves

1. Knox has the D65 and D66 frames; wait for his word on them before cutting more.
2. Re-shoot the comparison page from the current level.
3. Run the perfaudit with Lumen on.
