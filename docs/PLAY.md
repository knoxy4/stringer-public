# PLAY — Knox's first sessions

Gate runs (G2, G4, G6) start from the gate desk, `tools\gate_desk.cmd`: it picks the hidden seed and keeps the order. This file is for free play.

Double-click `tools\play.cmd` in Explorer. Keep its window open: it saves the run's logs when the game closes.

From a prompt outside the Claude app: `tools\play.cmd -Seed 7` (default 1; courtyard seeds: 1, 4, 5, 6). The Run button and the terminal inside the Claude app don't work: the GPU cop counts anything started there as an agent run and kills it after 45 s, and that run keeps nothing.

If a CAGED -game run holds the GPU, wait: two games on the card ruin the feel.

## How a day goes
You start on the red pad at the safehouse, with one roll and 8 minutes 15 seconds on the clock. The brief says what the desk wants. Hold Tab for the map. The radio opens the day, the checkpoint goes up 35 seconds in, and the worst comes between 3:45 and 5:45 depending on the seed (3:45 on seed 1), so a roll spent early is gone when it counts. Get back to the red pad and press Enter, or stay out until the clock runs out.

Then the desk marks your roll (D45). You see every frame as a plain proof, its score out of 1000, what earned and cost it (size, closeness, facing, moment, focus, motion, exposure, level) and one remark from the editor. Under the sheet is the shot list: your best frame for each stage of the day, added up as the day's score, with your best ever beside it. Press R to go again at once on the same day, or Enter to close. The same seed is the same day every time, so you can learn it.

## Controls
| Key | Does |
|---|---|
| WASD | move (sim-driven: speed and collision are the sim's, not UE's) |
| Mouse | look (inertia + hand sway: grows with slow shutter, shrinks crouched/prone) |
| C / Z | crouch / prone |
| Wheel | focus |
| Q / E | aperture down / up |
| R / F | shutter faster / slower |
| T / G | ISO up / down |
| [ / ] | focal length |
| Left click | shutter (36 frames, no preview) |
| Hold Alt + mouse X | roll |
| V / B | take a floor link up / down (stairs, roof ladder) within 1.5 m |
| H | cycle where the exposed roll is hidden (bag / boot / decoy); the settings line shows it |
| M | G2 runs only: drop the position marker when the G2 prompt shows |
| Enter | extract, within 3 m of the safehouse on the street (ends the day). It doesn't move you there |
| Tab (hold) | map and keys. The day keeps running |
| Esc | end the day here |
| R (on the desk's marks) | the same day again, at once |

## What the screen tells you
- **Every frame:** a blackout and a shutter click. The number bottom left is frames left. There is still no preview.
- **Day clock:** top right.
- **Prompts:** a line shows when Enter, V or B will work where you stand. The red pads and frames in the world mark the same places.
- **Out of film:** how far the safehouse is and which way.
- **Map:** streets, buildings, you and your heading, the safehouse, the checkpoint, the door and stairs of the tall building. It never shows where the detention will be.
- **Radio and vehicles:** subtitles at the bottom ("RADIO …" for 4 s). Line text comes from `data\cues\lines_day01.json`; a line without text shows its id in brackets.
- **Gunfire:** a short flash plus "[gunfire]", and now a burst you can hear.
- **Sound (D47, D50):** bursts, the radio keying up, the truck, wind, and people crying out when the firing starts. The shots are recorded pistol shots pitched down, the wind is a recorded loop, the radio and truck are synthesized stand-ins and the cries are from an owned voice pack. None of it comes from a direction yet, and nobody has heard it: bot runs are silent.
- **Detention:** the screen dims while they search you and says where the roll is hidden, then whether they found it.
- **Being watched:** a thin bar along the top edge fills as the militia's attention on you builds. All day they mind anyone within 8 m in front of them: standing 4 m away gets you searched in about 7 seconds, crouching in about 13. Step back, break their line of sight or get behind them and it drains. During the detention itself they watch the whole street out to 50 m, much faster. A search holds you for 20 seconds and can cost you the roll, and it only happens once a day.
- **Crowd:** no caption. You read it by watching people move.

## What a session is for (before G0 is judged)
The darkroom stays locked until G0 passes, or fails a second time (the look must not be seen before the kill test, S18). `tools\play.cmd -Darkroom` opens it anyway, and that can't be undone for the judging ahead. The desk's marks don't break that: proofs are the plain game render you already saw through the viewfinder, with no film look, and a proof doesn't show an exposure mistake the way a print will. Once the darkroom opens, a day ends in the darkroom and the wire instead; the marks don't follow it there yet. So these sessions test **the street and the loop, not the photo**:
1. Can you read where the detention will happen from the radio and the crowd, 60 s out?
2. Does getting close feel dangerous: militia eyeline, detention, stray fire?
3. Does the camera fight you the right amount: 1/30 handheld should wander, 1/500 should hold?
4. Does 36 frames with no preview make you hesitate before each shot?

Closeness is new (D46): a long lens from across the street fills the frame as well as a wide one up close, so size alone never paid for standing there. Closeness does: full marks at 4 m from your main subject, nothing at 25 m.

The instant is paid too (D47). For 0.4 s after someone is seized, forced down, raises a rifle, fires the first burst, falls, cowers or breaks into a run, a frame with that person as its main subject gets full marks for the moment. A frame of the detention that misses the instant now gets 75, not 100.

## After each session, write 4 lines in docs\PLAYLOG.md
    YYYY-MM-DD seed N | read the site? y/n at ~T-60 | felt danger? 1-5 | camera fight: too loose / right / too stiff | one sentence, gut

Not judging, just logging. Spec tunes sway, inertia and cues from these. When the game closes, the launcher copies the run's logs into `runs\play\<stamp>\`, and each further go from R into `runs\play\<stamp>-r<N>\`. Commit that folder: it's the only backed-up copy, and any session can be replayed exactly from it.

## Known rough edges
- The marks screen is new: its layout, the editor's remarks and the shot list's names are Spec's placeholders (`data\editor\marks01.json`). Your best scores live in `ue\Saved\album_day01.json`, which isn't in git; delete it to start over.
- The street HUD is new: layout, sizes and the detection bar are first guesses. Say what's off. Its key lines and prompts are Spec's placeholder copy.
- Every press still stalls the game while the frame is captured (about 0.2 s at 1/250, longer at slow shutters; board Q6).
- The shutter click and the street's sounds are synthesized or borrowed, and flat: no direction, no distance.
- The buildings have real fronts now (D51): shutters, doorways and shop glass at street level, cut-in windows above, some balconies. They are still solid behind the fronts, so inside the tall building you see the street through the walls, and no doorway leads anywhere but the one with the prompt.
- The people are Epic's preset MetaHumans in the Fab shirt, jeans and boots (D48). Soldiers wear olive, a low dome for a helmet and carry a rifle; militia carry a rifle in a civilian shirt. Walk, jog, rifle walk and aim are real clips. Cowering is a crouch; kneeling is a pose on one knee with the hands clasped; hands up is a pleading pose with the arms out, not raised; the fall and the body on the ground are a mocap death (D49). Carrying walks, and nobody has seen the hands-up pose in the game yet.
- The checkpoint has a boom gate (raised), roadblocks, a barrier, cones, a drum and a pallet. The lane has two skips, a fence and a container; the tall building's door has a meter and a lamp; the two widest roofs carry plant. They're a modern construction set, bright orange in colour.
- Soldiers wear a peaked field cap and everyone armed carries a Kalashnikov (D53). The truck is an army lorry put together from plain shapes: better than the box, still not a model.
- People walk round the truck, the sandbag walls, the containers, the skips and the braziers (D55), and round the car wrecks, kiosks and market stalls (D56). You still walk through them.
- Shell holes go through (D65): eight upper-floor holes with broken brick edges and a wrecked room behind each. You can see in; you cannot go in. The north-west block's corner on the crossing is blown open on both faces (D66).
- The ground is dirty (D67): silt in the gutters, dust, mud tracks, brick under the walls that were hit, loose stone on the road. The road surface itself carries mud in its gutters and dips, wet where it is lowest, and dust on its crown (D68).
- Light bounces (D61): Lumen is on, in the finder and in the photograph, so shade has shape and things in it sit on the ground.
- Props are real meshes where there are any (D60): rubble, hedgehogs, tyres, sandbags, water cans, barrels, benches, the checkpoint's table, stools and kettle, washing on ropes. Cars, buses, the tram, kiosks, stalls and the truck are still built from plain shapes.
- The block has small things now (D59): pipes, cables, cornices and boarded fronts on the buildings, notices on the walls, washing across the lane, street lamps, bins, benches, shelters, a phone box, tanks on the roofs, and at the posts crates, chairs, a kettle, bedrolls and spent cases. None of it is in the sim: people and you walk through it.
- Surfaces are laid on properly (D58): walls, road and kerbs carry their scans the right way up at life size, and painted things (cars, cloth, signs, cans) are worn and uneven, not one flat colour.
- The ground is not flat (D57): the roads are crowned and a little uneven, the pavements stand 12 cm up behind kerb stones, and there are five shell craters people walk round. You, everyone else and the truck ride the surface; the sim underneath is still flat, so nothing about where you can go has changed.
- The street has what the reference photographs have (D56): wrecked cars at the kerbs, tram rails with their wire overhead, a dead tram and two burnt buses where the main street leaves the block, empty window openings, a warehouse roof burnt to its trusses, water cans left in a line, stumps where the street trees were, kiosks, market stalls, puddles. The cars, buses and tram are plain shapes, not models.
- The street is lit low and warm through haze, the city carries on past the map's edge, and the buildings show the war: shell holes, burnt windows, boarded and sheeted windows, bullet strikes (D53, D54).
- In the finder: corner marks and a focusing ring, the view goes dark while the mirror is up, focus pulls across instead of snapping, and your own shadow is on the road. After each frame you hear the film wind on.
- Sound comes from where it happens now: the burst from the man firing, with a late echo; the truck from the truck; feet from people passing close; the cries from the crowd. Still unheard by anyone.
- A man firing shows a muzzle flash, and dust kicks up down the line of fire. Heads turn toward the shooting, and toward you if you walk up to someone.
- You hear your own footsteps now, like the rest of the sound unheard by anyone yet. The boots have blue laces in the colour proofs.
- The streets are littered and dirty now (D52): paper, cardboard, rubbish bags, cartons, drums, pallets, concrete blocks and sheet metal, with stains on the road and runs down the walls.
- Rubble, litter, weeds, poles and wires are for the eye only: people walk through a rubble pile, and through a rubbish heap.
- You have no body: the camera floats.
- Sway/inertia numbers are first guesses (DECISIONS D21).
- Courtyard seeds now get an earlier radio call (D15). If the crowd drifting early gives it away, say so.
