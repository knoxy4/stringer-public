# STORY — day 01 on paper

**v0.2 · 2026-11-15 · stringer-spec, for Knox. Design signed off (D63, §8); nothing here is built yet, and every name and line is still a placeholder.**

Knox, 2026-11-15: "we need story naritives and drama", then "Siege on paper", then "i want a dramatic story and things happening that can be seen in the free roam that happen over a 10- minute period".

**All names and lines here are Spec placeholders `[PH]`.** Copy is Knox's (lane canon). The beats, timings and places are the design; the words are scaffolding.

---

## 1. The idea in one paragraph

The block is not one event with a crowd round it. It is **six people's days**, running at the same time in different corners of the block, around the checkpoint chain that already exists. Every thread plays out whether or not the player is there. At any moment two or three things worth a frame are happening in different places, and the player can be at one of them. **Where to stand is the drama.** One run can't see everything. The replay (D45's Snap loop) is how you learn the block: on the third run you know the wedding car comes at 1:45, so you go to the courtyard instead to see the pipe run dry. Each seed changes how each person's day ends, so knowing the routine never tells you the ending.

## 2. Rules this has to keep

- **The player changes nothing** (BUILD_PLAN §1, §2). Every beat fires on the clock and in the sim, seen or unseen. No rails, no cutscenes, no camera taken away (D35).
- **The sim owns it** (D4). Every beat is a stage with a time, a site and jitter, in data, in integers, and it replays headless. UE draws it.
- **Telegraphed** (BUILD_PLAN §1, legibility layer). Every beat a player could want has a cue 30 to 90 s ahead that can be seen or heard: radio, an engine, people moving, a voice, music.
- **The spine doesn't move.** Checkpoint 0:35, gather 2:15, detention 4:45 (±60 s), dispersal 5:45, aftermath 6:30 stay as `data/events/day01.json` has them. The detention is what G2 measures; nothing here may make it easier or harder to predict unless Knox says so (§8).
- **Fictional, and no analogue of a specific real atrocity** (D36). No shell lands on a queue, a market or a breadline. Nothing here copies a real photograph.
- **The score rewards witness, not the body count.** A frame of the wedding on the roof can outscore a body. What "a good photo of a bad thing" means is Knox's (`weights.json`).

## 3. The day: 10 minutes, four acts

The day is 10:00 real minutes; the clock label runs 08:00 → 18:00 (one hour a minute). D45 cut the day to about 8; Knox's 10 adds a fourth act, the evening (§8, decision 1).

| Act | Real time | Clock | What it's about |
|---|---|---|---|
| I · The street wakes | 0:00 – 2:15 | 08:00 – 10:15 | Routines. Everyone is introduced doing what they do every day. The checkpoint goes up. |
| II · The pressure | 2:15 – 5:45 | 10:15 – 13:45 | The crowd, the wedding stopped, the water runs out, the detention. |
| III · The break | 5:45 – 7:30 | 13:45 – 15:30 | Dispersal and the aftermath. Every thread is hit at once. |
| IV · What's left | 7:30 – 10:00 | 15:30 – 18:00 | Water back, music on the roof, the kid selling again, the army pulls out, curfew. The light goes. |

## 4. The people

Six threads, plus the people already in the sim. Each named person is one sim agent with their own schedule inside their faction; the rest of their faction behaves as it does now.

| Thread | Who | Where they live on the block | What their day is |
|---|---|---|---|
| A | **The Ruben family** `[PH]`: father, mother, son of about 15 | crowd west → checkpoint | The father's papers are wrong. They are the detention's three (they already exist as the family in the sim; this gives them faces and a morning). |
| B | **Danilo** `[PH]`, about 12, sells loose cigarettes | the checkpoint queue, everywhere | Works the soldiers all day. He's the one person who goes everywhere, so following him is a way to see the block. |
| C | **Mira** `[PH]`, 30s, water for her family | safe-house side → the courtyard standpipe | Has to cross the open main street twice to get water. The queue of cans in the courtyard is already built (D56). |
| D | **Teodor** `[PH]`, 70s, won't leave | a chair on the step of the four-storey (b1 front) | Sits through all of it. The one who doesn't run. |
| E | **Kosta** `[PH]`, 19, militia, Danilo's cousin | the militia post (north) | Scared in the morning, one of the men who take the family at noon, a boy again by evening. The perpetrator with a face (§8, decision 3). |
| F | **The wedding** `[PH]`: a bride, a groom, eight guests, a car, an accordion | east exit → the checkpoint → the courtyard → b1's roof | A wedding goes ahead in a war. Stopped and searched at the checkpoint, caught in the dispersal, and still on the roof at dusk with music. |

Already in the sim and given one beat each: the **army squad** (6), the **medics** (2; one of them, the doctor `[PH]`, gets a beat in act IV) and the **truck**.

Optional seventh, held back (§8, decision 4): **the rival** `[PH]`, another stringer who walks the block, always a step closer than you.

## 5. Where things are, minute by minute

Columns are the block's existing zones (`data/map/block01.grid.json`). Bold is a beat worth a frame. The point of the grid: at almost every minute, the strong beats are in different places.

| Time | Checkpoint / crossing | West main street | Courtyard (NE) | b1 front and roof | Militia post (N) |
|---|---|---|---|---|---|
| 0:00 | army arrives | Mira leaves home with cans | queue of cans, a few people | **Teodor carries his chair out** | **Kosta alone, smoking** |
| 0:35 | **barrier up** (spine) | the Rubens queue | | Teodor sits | |
| 1:00 | **Danilo sells to the soldiers; one lights his cigarette** | **Mira runs the crossing** | Mira's can in the line | a soldier tells Teodor to go in; he doesn't | |
| 1:45 | **the wedding car is stopped**, guests out, car searched | | | | radio |
| 2:15 | gather (spine) | | | | |
| 2:45 | the wedding is let through, walks north | | | | |
| 3:00 | | | **the pipe runs dry: two women fight over the last water** | | |
| 3:30 | the Rubens reach the barrier; papers taken | | the wedding arrives, people stand aside for the bride | | militia move out |
| 4:45 | | | | | **detention** (spine, at one of 4 sites; Kosta is in it) |
| 5:45 | **dispersal: warning shots, everyone runs** | Mira caught on the wrong side | the wedding scatters | **Teodor stays in his chair** | |
| 6:30 | aftermath (spine), medics in | | | **Teodor covers someone with his coat** | Kosta sits on the kerb |
| 7:30 | | Mira crosses home, cans full or empty | **water comes back: kids splash, everyone runs with cans** | the accordion starts on the roof | |
| 8:00 | **Danilo sells to the same soldiers again** | | | **dancing on the roof** | Kosta buys from Danilo |
| 8:30 | **the doctor on the ambulance bumper, smoking** | | | | |
| 9:00 | **the army pulls out; the barrier comes down** | | | | |
| 9:30 | curfew on the radio; the street empties | | | the music stops | |
| 10:00 | day ends | | | Teodor carries his chair in, or doesn't | |

## 6. Each thread, beat by beat

Format: **time · where · what you'd see · the cue that warns you · the frame.** Times are spine-relative where they hang off the spine, so they move with its jitter.

### A · The Ruben family (the spine, with faces)

| Time | Where | What | Cue (lead) | Frame |
|---|---|---|---|---|
| 0:35 | crowd west | The three queue for the checkpoint; the son keeps his hands in his pockets | the barrier going up | the family in line, the father checking his papers again |
| 3:30 | checkpoint | A soldier holds the father's papers up to the light, walks off with them | radio: papers called in `[PH]` (60 s) | the father watching his papers go |
| 4:45 | one of 4 sites (spine) | Detention: the militia take the three | existing radio site lines (D15) | existing: faces, hands, the son |
| 9:00 | truck / exit | Seeded ending (below) | the truck engine (60 s) | depends on the seed |

**Endings, by seed:** (1) the father comes back alone on foot at 9:00, without his shoes; (2) the truck leaves north with all three; (3) the son breaks and runs at the detention and gets clear, and is on the roof with the wedding at 8:00; (4) all three are released at 7:30 and walk home past the medics.

### B · Danilo

| Time | Where | What | Cue | Frame |
|---|---|---|---|---|
| 0:20 – 1:30 | checkpoint queue | Sells loose cigarettes up and down the queue; a soldier lights one for him | always there | the kid and the soldier, both smoking |
| 2:15 | gather | In the crowd, selling | | |
| 4:45 | high point near the site | Climbs something to watch the detention | crowd flow (existing) | the kid watching, the detention behind |
| 5:45 | crossing | Runs | gunfire | |
| 6:30 | aftermath | Seeded (below) | | |
| 8:00 | checkpoint | Back selling to the same soldiers, and to Kosta | | the bitterest frame of the day: the same deal as the morning |

**By seed:** (1) hides in the burnt kiosk, out at 6:45; (2) helps the medics carry someone, a kid with an adult's job; (3) hit at the dispersal. On seed (3) the 8:00 beat is the soldier waiting at the barrier for the kid who doesn't come.

### C · Mira and the water

| Time | Where | What | Cue | Frame |
|---|---|---|---|---|
| 0:00 | west, near the safe house | Leaves with four cans | | |
| 1:00 | the open main street | Runs the crossing, bent low, cans banging | the militia post has a view of it; she waits at the corner first (20 s) | a woman running with water past the barrier |
| 3:00 | courtyard | The pipe runs dry. Two women fight over the last can, the queue pulls them apart | the pipe sputtering, voices raised (40 s) | ugly and human: nobody with a gun in it |
| 5:45 | west main street | Caught on the wrong side of the crossing in the dispersal, flat against a wall | gunfire | |
| 7:30 | courtyard | Water back on. Everyone runs with cans; kids splash in it | a shout from the courtyard, people running there (40 s) | the one joyful frame in the day |
| 7:30 – 8:30 | crossing | Runs the crossing home | | the same frame as 1:00, full cans or empty |

**By seed:** (1) she makes it home both ways; (2) she doesn't come at all, and her can holds her place in the queue all day (the frame is the can); (3) she drops the full cans on the crossing home and leaves them.

### D · Teodor

| Time | Where | What | Cue | Frame |
|---|---|---|---|---|
| 0:00 | b1 front | Carries a kitchen chair out and sits | | an old man setting a chair down in a war |
| 1:00 | b1 front | A soldier tells him to go inside. He doesn't look up | | |
| 5:45 | b1 front | Everyone runs. He stays sitting | gunfire | **the iconic frame of the day**: the still man in the running crowd |
| 6:30 | near b1 | Takes off his coat and covers someone | the medics coming (30 s) | |
| 10:00 | b1 front | Carries the chair in, or doesn't | the curfew line | |

**By seed:** (1) all of it; (2) militia take him away at 6:00, and the chair stands empty to the end; (3) he's never there, and the chair is out with nobody in it from 0:00.

### E · Kosta

| Time | Where | What | Cue | Frame |
|---|---|---|---|---|
| 0:00 – 1:30 | militia post | Smoking alone, a boy in a man's kit | | a face that doesn't fit the gun |
| 3:30 | militia post → site | Moves out with the militia | existing radio | |
| 4:45 | site | One of the men in the detention, a scarf over his face | existing | **by seed the scarf slips**: the face frame (§7) |
| 6:30 | kerb near the post | Sits on the kerb. By seed: crying, or laughing with the others | | |
| 8:00 | checkpoint | Buys cigarettes from his cousin Danilo | | the two of them; only someone who saw the morning knows they're family |

### F · The wedding

| Time | Where | What | Cue | Frame |
|---|---|---|---|---|
| 1:00 | east exit | A car decked in ribbon, horn going | the horn and the accordion, from the east (45 s) | |
| 1:45 | checkpoint | Stopped. Guests out, hands on the roof; soldiers search the car and the cake box | | **a bride with her hands on a car roof** |
| 2:45 | crossing → north | Let through; they walk the rest, the accordion starts again | | |
| 3:30 | courtyard | The water queue stands aside for the bride | | |
| 5:45 | courtyard | Scattered by the dispersal; the bride runs holding her dress | gunfire | |
| 7:30 – 9:30 | b1 roof | Back on the roof. Accordion, dancing, the city behind them, the light going | the music from the roof (60 s) | the frame you climb for: the player has to know it's there and get up the stairs |

**By seed:** (1) all of it; (2) the groom isn't on the roof; (3) the car is turned back at 1:45 and they never come in, and the ribbons are left on the barrier.

## 7. What it does to the rest of the game

- **Shot list.** Each thread gets entries on the marks screen (D45): "Danilo at work", "Teodor stays", "The bride at the barrier", "Water". The day has a list of things to find, not just stages to cover.
- **The desk.** The lean decides which thread runs. The pro-government desk runs the wedding at the checkpoint ("Life goes on under army protection" `[PH]`) and asks questions about the detention. What runs and what happened stop matching, which is the secondary axis (BUILD_PLAN §2) with a face on it.
- **Consequence lines.** Named people make them hurt: "Your picture of the boy in the scarf ran. Danilo didn't sell at the checkpoint again." `[PH]`
- **The evening act** gives the day an ending instead of a timer. The barrier coming down at 9:00 is the closing image, and the light going is pressure of its own.

## 8. Decisions for Knox (recommendation first)

**Settled 2026-11-15 (D63).** Knox: "Take all your recs". All seven stand as recommended: the day is 10 minutes in four acts; the spine and its cues stay put; Kosta has a face; the rival is parked; the light follows the clock in act IV; Danilo is hit on at most one seed in six, never the default, never the frame the desk rewards most; every name and line stays `[PH]` until Knox writes it. Still open under 2: whether G2 is re-baselined once the cast moves the goldens.

1. **10 minutes, a fourth act.** Recommend yes. D45 cut the day to 8 so risk stays dense; the evening keeps it dense because three threads pay off there. Cost: about 25% longer runs. Your 10 overrides the 8.
2. **The spine stays where it is.** Recommend yes. Detention timing and its cues are what G2 measures, and the G2 seeds are sealed. One real conflict: D15 made crowd drift toward the courtyard a G2 cue for the courtyard site, and the wedding and the water queue go to the courtyard on every seed. They have to go there before the drift starts (they do: 3:30 against the drift's T-120 s) and must never move with it, or they drown the cue. On courtyard seeds the wedding is standing at the detention site at 4:45: strong, and it needs its own test. New agents move every golden and the day hash regardless; the stringer-gates skill gets read before any of this touches the sim, and whether G2 is re-baselined is your call.
3. **Kosta: a perpetrator with a face.** Recommend yes. "Factions as behavior, not characters" was M1's rule to keep scope down, not a principle. One named militiaman is what makes the detention not faceless. It also makes his face frame a consequence later (the campaign's faction memory).
4. **The rival stringer.** Recommend not yet. Good drama, and useful as a moving cue (follow him and you find the story), but it's a new faction that wants space at the same spots as the player, and that's a mechanic of its own. Parked, second out.
5. **The light goes over act IV.** Recommend yes, but it's work: scene EV is set by place today (H1), not by time. The meter and the score have to follow the clock, or the photographs lie about the light.
6. **How dark the seeds go.** Danilo hit (B3) is the hardest beat here. Recommend keeping it as one seed in six, never the default, and never the frame the desk rewards most. Your call on whether a child is hit at all.
7. **Names, lines, the wedding song.** All yours. Placeholders until then.

## 9. What it takes to build (for when it's signed off)

None of this is a new engine; it's the existing stage machinery with more on the clock.

| Piece | What | Lane |
|---|---|---|
| Named agents | `data/cast/day01.json`: a person per thread, a faction, a schedule (beats: time or spine-relative time, zone, behaviour), and seeded ending branches. The sim draws the branch from a named splitmix64 stream per person | L2 |
| New behaviours | sit, queue-hold, carry cans, argue, run-bent, cover a body, dance, smoke; a few clips each (FreeLib, Dramatic Death and Shopee already on disk, D49; anything missing goes on a list for you) | L2 |
| World state on the clock | the standpipe on/off; the barrier up/down; the wedding car (a vehicle with a route); the chair as a prop that moves | L2 |
| Cues | horn, accordion, the pipe, voices, roof music: cue lines in `data/cues`, sounds from `/Game/Audio` or a list for you | L2 data, Knox copy |
| Scoring | each beat a stage with a moment and apex ticks; shot-list entries per thread | L1 |
| Time-of-day light | the sim's EV follows the clock in act IV (decision 5) | L1 + L2 |
| The desk | which thread runs under which lean; consequence lines per person | L1 plumbing, Knox copy |

Order: named agents and act I first, because routines are cheap and prove the threads read in free roam. Then the three spine-hung threads (A, B, E), then the wedding, then the evening.

## 10. After this day (the siege, one line each)

Day 01 is the first of the five-day siege (BUILD_PLAN §4, parked until G6). Who lives through day 01 is who walks the block on day 02.

- **Day 02 · Water** `[PH]`: the pipe doesn't come back. Mira's thread is the day.
- **Day 03 · The ceasefire** `[PH]`: white vehicles, the press arrives, a ceasefire until noon that breaks at a seeded time.
- **Day 04 · The fire** `[PH]`: b1 burns. The roof where the wedding danced is gone. Wiring from a roof at night (bank §4).
- **Day 05 · The road out** `[PH]`: a convoy leaves. Who's on it is everything that happened before.
