# PLAY — Knox's first sessions

Gate runs (G2, G4, G6) start from the gate desk, `tools\gate_desk.cmd`: it picks the hidden seed and keeps the order. This file is for free play.

Launch it yourself, never through an agent (the GPU cop only spares Knox's own launches):

    cd X:\STRINGER
    pwsh tools\run_stringer.ps1 -Mode play          # optional: -Seed 7  (default 1; courtyard seeds: 1, 4, 5, 6)

Check `thor_lease.ps1 status` first. If a CAGED -game run holds the GPU, wait: two games on the card ruin the feel.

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
| Enter | extract at the safehouse (ends the day) |
| Esc | quit |

## What the screen tells you (since 2026-10-29)
- **Radio and vehicles:** subtitles at the bottom ("RADIO …" for 4 s). Line text comes from `data\cues\lines_day01.json`; a line without text shows its id in brackets.
- **Gunfire:** a short flash plus "[gunfire]".
- **Detention:** the screen dims while they search you and says where the roll is hidden, then whether they found it.
- **Being watched:** a thin bar along the top edge fills as the militia's attention on you builds.
- **Crowd:** no caption. You read it by watching people move.

## What a session is for (before G0 is judged)
The darkroom stays locked until G0 has a verdict (the look must not be seen before the kill test). So these sessions test **the street, not the photo**:
1. Can you read where the detention will happen from the radio and the crowd, 60 s out?
2. Does getting close feel dangerous: militia eyeline, detention, stray fire?
3. Does the camera fight you the right amount: 1/30 handheld should wander, 1/500 should hold?
4. Does 36 frames with no preview make you hesitate before each shot?

## After each session, write 4 lines in docs\PLAYLOG.md
    YYYY-MM-DD seed N | read the site? y/n at ~T-60 | felt danger? 1-5 | camera fight: too loose / right / too stiff | one sentence, gut

Not judging, just logging. Spec tunes sway, inertia and cues from these. When the game closes, the launcher copies the run's logs into `runs\play\<stamp>\`. Commit that folder: it's the only backed-up copy, and any session can be replayed exactly from it.

## Known rough edges
- The street HUD is new and untested by eye: layout, sizes and the detection bar are first guesses. Say what's off.
- Mannequins only. Flee, cower, hands-up, kneel and drag use stand-in anims (docs\ANIMS.md).
- Sway/inertia numbers are first guesses (DECISIONS D21).
- Courtyard seeds now get an earlier radio call (D15). If the crowd drifting early gives it away, say so.
