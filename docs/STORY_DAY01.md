# STORY — day 01 on paper

**v0.3 · 2026-11-15 · stringer-spec, for Knox.** The design was signed off as v0.2 (D63, §8). v0.3 fixes the 14 faults found in the audit Knox asked for (D64). Nothing here is built, and every name and line is still a placeholder.

Knox, 2026-11-15: "we need story naritives and drama", then "Siege on paper", then "i want a dramatic story and things happening that can be seen in the free roam that happen over a 10- minute period".

**All names and lines here are Spec placeholders `[PH]`.** Copy is Knox's (lane canon). The beats, timings and places are the design; the words are scaffolding.

---

## 1. The idea in one paragraph

The block is not one event with a crowd round it. It is **six people's days**, running at the same time in different corners of the block, around the checkpoint chain that already exists. Every thread plays out whether or not the player is there. Most minutes have two or three things worth a frame happening in places you can't see from one spot, and the player can be at one of them. **Where to stand is the drama.** One run can't see everything. The replay (D45's Snap loop) is how you learn the block: on the third run you know the wedding car comes at 1:45, so you go to the courtyard instead to see the pipe run dry. Each seed changes how each person's day ends, so knowing the routine never tells you the ending.

## 2. Rules this has to keep

- **The player changes nothing** (BUILD_PLAN §1, §2). Every beat fires on the clock and in the sim, seen or unseen. No rails, no cutscenes, no camera taken away (D35).
- **The sim owns it** (D4). Every beat is a stage with a time, a site and jitter, in data, in integers, and it replays headless. UE draws it.
- **Telegraphed** (BUILD_PLAN §1, legibility layer). Every beat a player could want has a cue at least 30 s ahead that can be seen or heard: radio, an engine, people moving, a voice, music. A beat that runs for minutes (a man in a chair, a kid working a queue) is marked *continuous* and needs no cue.
- **The spine doesn't move.** Checkpoint 0:35, gather 2:15, detention 4:45 (±60 s), dispersal 5:45, aftermath 6:30 stay as `data/events/day01.json` has them. So do the detainees' states in `data/factions/crowd.json` up to the end of the detention (street → gather → escorted on `cue:escort`), and D15's crowd drift toward the courtyard. Nothing here may make the detention easier or harder to predict unless Knox says so (§8).
- **Fictional, and no analogue of a specific real atrocity** (D36). No shell lands on a queue, a market or a breadline. **No gun ever points at the wedding and nobody in it is hurt**: a wedding party under fire in a city like this one is the 1 March 1992 Sarajevo wedding shooting, whatever the names. Nothing here copies a real photograph.
- **The score rewards witness, not the body count.** A frame of the wedding upstairs can outscore a body. What "a good photo of a bad thing" means is Knox's (`weights.json`).

## 3. The day: 10 minutes, four acts

The day is 10:00 real minutes; the clock label runs 08:00 → 18:00 (one hour a minute). Today `day01.json` runs 495 s (about 8:15, D45). Making it 600 s is a build item of its own (§9).

| Act | Real time | Clock | What it's about |
|---|---|---|---|
| I · The street wakes | 0:00 – 2:15 | 08:00 – 10:15 | Routines. Everyone is introduced doing what they do every day. The checkpoint goes up. |
| II · The pressure | 2:15 – 5:45 | 10:15 – 13:45 | The crowd, the wedding stopped, the water runs out, the detention. |
| III · The break | 5:45 – 7:30 | 13:45 – 15:30 | Dispersal and the aftermath. Every thread is hit at once. |
| IV · What's left | 7:30 – 10:00 | 15:30 – 18:00 | Water back, music upstairs, the kid selling again, the army pulls out, curfew. The light goes. |

## 4. The people

Six threads. Four of them are carved out of agents the sim already has, so the headcount only grows by the wedding.

| Thread | Who | Taken from | Where they are | What their day is |
|---|---|---|---|---|
| A | **The Ruben family** `[PH]`: father, mother, son of about 15 | the crowd's `family` group (3), as they are | east main street (`crowd_e`) → gather → the site | The detention's three, given faces and endings. |
| B | **Danilo** `[PH]`, about 12, sells loose cigarettes | the crowd (1 of its 20) | the checkpoint queue, everywhere | Works the soldiers all day. The one person who goes everywhere, so following him is a way to see the block. |
| C | **Mira** `[PH]`, 30s, water for her family | the crowd (1 of its 20) | home in the north-west block → across market road at the lane's mouth → the courtyard standpipe | Has to cross market road in the militia post's view to get water. The queue of cans in the courtyard is already built (D56). |
| D | **Teodor** `[PH]`, 70s, won't leave | the crowd (1 of its 20) | a chair on the step of the south-east block, at its east end, about 75 m from the crossing | Sits through all of it. The one who doesn't run. |
| E | **Kosta** `[PH]`, 19, militia, Danilo's cousin | the militia (1 of its 4) | the militia post (north on market road) | Scared in the morning, one of the men who take the family, a boy again by evening. The perpetrator with a face. |
| F | **The wedding** `[PH]`: bride, groom, three guests, an accordion player, a car | **new: 6 people and a vehicle** | east exit → the checkpoint → the four-storey (b1), top floor | A wedding goes ahead in a war. Searched at the checkpoint, indoors before the shooting, music upstairs at dusk. |

Already in the sim and given one beat each: the **army squad** (6), the **medics** (2; one, the doctor `[PH]`, gets a beat in act IV) and the **truck**.

Headcount: 32 people today, 38 with the wedding. perfaudit has only measured 32 (2026-10-31, before Lumen, D61), so it runs before any of this is built (§9).

Parked: **the rival** `[PH]`, another stringer (BUILD_PLAN §4, D63).

## 5. Where things are, minute by minute

Columns are places on the block (`data/map/block01.grid.json`). Bold is a beat worth a frame. The strong beats are spread over places that can't see each other: the crossing, the east end of main street (75 m off, past b1), the courtyard (behind walls), the militia post and the lane's mouth (up market road), and b1's top floor (indoors).

| Time | Checkpoint / crossing | East main street | Market road north, the lane's mouth | Courtyard | b1, top floor |
|---|---|---|---|---|---|
| 0:00 | army arrives | **Teodor sets his chair upright** (it's been out since yesterday, on its side); the Rubens wander | **Kosta alone, smoking** | queue of cans, a few people | empty flat |
| 0:35 | **barrier up** (spine) | | Mira leaves home with cans | | |
| 0:50 | | | **Danilo runs up to the post; Kosta cuffs him and hands him a carton** | | |
| 1:00 | **Danilo sells to the soldiers; one lights his cigarette** | a soldier walks up to tell Teodor to go in; he doesn't look up | Mira waits at the corner | | |
| 1:30 | | | **Mira runs market road into the lane** | Mira's can goes in the line | |
| 1:45 | **the wedding car is stopped**, guests out, car searched | | | | |
| 2:15 | gather (spine); the Rubens join it | | | | |
| 2:45 | the wedding is let through, walks to b1 | | | | the wedding comes up the stairs |
| 3:00 | | | | **the pipe runs dry: two women fight over the last water** | **the accordion, quietly; a toast** |
| 3:15 | | | Mira crosses home with empty cans | | |
| 4:45 | **detention** (spine, at one of 4 sites; Kosta is in it); collisions in §6.0 | | | | |
| 5:30 | | | Mira comes back: someone says the water's on | | |
| 5:45 | **dispersal: warning shots, everyone runs** | **Teodor stays in his chair** as the crowd runs east past him | Mira pinned flat in the lane's mouth | the queue scatters, the cans stay | the wedding away from the windows, on the stairs |
| 6:30 | aftermath (spine), medics in | Teodor gets up | Kosta sits on the kerb | | |
| 6:45 | **Teodor covers someone with his coat** | | | | |
| 7:30 | | | | **water comes back: kids splash, everyone runs with cans** | the accordion starts again |
| 7:45 | | | **Mira runs market road home**, cans full or empty | | |
| 8:00 | **Danilo sells to the same soldiers again; Kosta buys from him** | | | | **dancing, the city through the empty windows** |
| 8:30 | **the doctor on the ambulance bumper, smoking** | | | | |
| 9:00 | **the army pulls out; the barrier comes down** | | | | |
| 9:30 | curfew on the radio; the street empties | | | | the music stops |
| 9:45 | | **Teodor carries his chair in, or doesn't** | | | |
| 10:00 | day ends | | | | |

## 6. Each thread, beat by beat

Format: **time · where · what you'd see · the cue that warns you (lead) · the frame.** Times hanging off the spine move with its jitter.

### 6.0 Where the detention lands

The detention is drawn from four sites per seed. Three of them land on a thread, and those are the best frames in the day:

| Site | Who's already there | The frame |
|---|---|---|
| `site_courtyard` | the water queue (there from 0:00, so it never moves with D15's drift) | the queue watching, then turning its backs; the cans in a line beside the detainees |
| `site_b1_front` | the wedding, upstairs | the bride at a top-floor window above the detention; from the street, the guests' faces looking down |
| `site_main_west` | Mira's road home, and her family's door | Mira at the corner with her cans, waiting it out between the detention and home |
| `site_lane` | nobody | the seed where the detention happens alone: the threads are quiet, and that's its own picture |

### A · The Ruben family

The family keeps its existing states through the detention; the morning only adds poses, not states (so nothing G2 reads moves).

| Time | Where | What | Cue (lead) | Frame |
|---|---|---|---|---|
| 0:00 – 2:15 | east main street | Wander near the east end; the father takes his papers out, reads them, puts them away (pose only) | continuous | the father and his papers, Teodor in his chair behind |
| 2:15 | gather | Join the gather, as now | existing | |
| 4:45 | one of 4 sites (spine) | Detention, as now | existing radio site lines (D15) | existing: faces, hands, the son |
| 7:30 – 9:00 | by ending | Seeded ending (below), all after the detention | the truck engine (60 s) for endings 1 and 2 | depends on the seed |

**Endings, by seed:** (1) the father comes back alone on foot at 9:00, without his shoes; (2) the truck leaves north with all three; (3) the son breaks and runs at the detention and gets clear, and is in the courtyard queue at 7:30 as if nothing happened; (4) all three are released at 7:30 and walk home past the medics.

### B · Danilo

| Time | Where | What | Cue (lead) | Frame |
|---|---|---|---|---|
| 0:50 | militia post | Runs up to Kosta, gets cuffed round the head and handed a carton | continuous: he's in the street from 0:00 | the only beat that shows they're family |
| 1:00 – 2:15 | checkpoint queue | Sells loose cigarettes up and down the queue; a soldier lights one for him | continuous | the kid and the soldier, both smoking |
| 2:15 | gather | In the crowd, selling | | |
| 4:45 | nearest stairs, ladder or doorway to the site | Gets up high, or into a doorway, to watch the detention | crowd flow (existing) | the kid watching, the detention behind |
| 5:45 | crossing | Runs | gunfire | |
| 6:30 | aftermath | Seeded (below) | | |
| 8:00 | checkpoint | Back selling to the same soldiers, and to Kosta | the queue re-forming (60 s) | the same deal as the morning |

**By seed, weighted in the data:** (1) hides in the burnt kiosk, out at 6:45 (3 in 6); (2) helps the medics carry someone, a kid doing an adult's job (2 in 6); (3) hit at the dispersal (1 in 6, never the default, never the desk's best frame, D63). On (3) the 8:00 beat is the soldier waiting at the barrier for the kid who doesn't come.

### C · Mira and the water

| Time | Where | What | Cue (lead) | Frame |
|---|---|---|---|---|
| 0:35 | north-west block | Leaves home with four cans | | |
| 1:00 – 1:30 | the lane's mouth | Waits at the corner for 30 s, watching the militia post 20 m up the road, then runs market road into the lane, bent low, cans banging | her wait at the corner (30 s) | a woman running with water under the militia's eye |
| 3:00 | courtyard | The pipe runs dry. Two women fight over the last can; the queue pulls them apart | the pipe sputtering, voices raised (40 s) | ugly and human, nobody with a gun in it |
| 3:15 | the lane's mouth | Crosses home with empty cans | the queue breaking up (30 s) | |
| 5:30 | the lane's mouth | Comes back on a rumour the water's on, and the dispersal catches her in the open; she goes flat against the wall | gunfire at 5:45 | |
| 7:30 | courtyard | Water back on. Everyone runs with cans; kids splash in it | a shout from the courtyard, people running there (40 s) | the one joyful frame of the day |
| 7:45 | the lane's mouth | Runs market road home | the courtyard emptying (30 s) | the same frame as 1:30, full cans or empty |

**By seed:** (1) she makes it home both ways; (2) she doesn't come at all, and her can holds her place in the queue all day (the frame is the can); (3) she drops the full cans on the crossing home and leaves them.

### D · Teodor

| Time | Where | What | Cue (lead) | Frame |
|---|---|---|---|---|
| 0:00 | east main street, south-east block's step | Sets upright a kitchen chair that's been out since yesterday, on its side, and sits | continuous | an old man setting a chair right in a war |
| 1:00 | his step | A soldier walks 75 m from the checkpoint to tell him to go inside. He doesn't look up | the soldier walking (40 s) | |
| 5:45 | his step | The crowd runs east past him. He stays sitting | gunfire | the still man in the running crowd |
| 6:30 – 6:45 | his step → the nearest body | Gets up and covers the nearest fallen person with his coat. If nobody fell near, he walks the 75 m to the crossing to do it | the medics coming (30 s) | an old man walking into the aftermath |
| 9:45 | his step | Carries the chair in, or doesn't | the curfew line at 9:30 | |

**By seed:** (1) all of it; (2) militia take him away at 6:00, and the chair stands empty to the end; (3) he's never there: the chair lies on its side from yesterday all day, and nobody sets it up.

### E · Kosta

| Time | Where | What | Cue (lead) | Frame |
|---|---|---|---|---|
| 0:00 – 1:30 | militia post | Smoking alone, a boy in a man's kit; cuffs Danilo and hands him a carton at 0:50 | continuous | a face that doesn't fit the gun |
| 3:30 | militia post → site | Moves out with the militia | existing radio | |
| 4:45 | site | One of the men in the detention, a scarf over his face | existing | **by seed the scarf slips**: his face in the frame |
| 6:30 | kerb near the post | Sits on the kerb. By seed: crying, or laughing with the others | the militia walking back (40 s) | |
| 8:00 | checkpoint | Buys cigarettes from his cousin Danilo | the queue re-forming (60 s) | the two of them; anyone who saw 0:50 knows they're family |

### F · The wedding

No gun points at it and nobody in it is hurt (§2).

| Time | Where | What | Cue (lead) | Frame |
|---|---|---|---|---|
| 1:00 | east exit | A car decked in ribbon, horn going, accordion out the window | the horn and the accordion, from the east (45 s) | |
| 1:45 | checkpoint | Stopped. The guests stand by the car with their hands where the soldiers can see them; two soldiers, rifles slung, search the car and the cake box | | **a bride standing at a barrier, hands open** |
| 2:45 | crossing → b1 | Let through; they walk to the four-storey and go in | the accordion starting again (30 s) | |
| 3:00 | b1, top floor | A toast in a flat with the windows blown out | the accordion through the windows | |
| 5:45 | b1 stairwell | Away from the windows when the shots start; the bride sitting on the stairs with her shoes off | gunfire | the frame is inside, and you have to have climbed for it |
| 7:30 – 9:30 | b1, top floor | Music again, dancing, the city through the empty windows, the light going | the accordion (60 s) | the frame you climb for |

**By seed:** (1) all of it; (2) the groom isn't upstairs at 7:30, and nobody says why; (3) the car is turned back at 1:45 and they never come in, and the ribbons are left on the barrier.

## 7. What it does to the rest of the game

- **Shot list.** Each thread gets entries on the marks screen (D45): "Danilo at work", "Teodor stays", "The bride at the barrier", "Water". The day has a list of things to find, not just stages to cover.
- **The desk.** The lean decides which thread runs. The pro-government desk runs the wedding at the checkpoint ("Life goes on under army protection" `[PH]`) and asks questions about the detention. What runs and what happened stop matching, which is the secondary axis (BUILD_PLAN §2) with a face on it.
- **Consequence lines.** Named people make them hurt: "Your picture of the boy in the scarf ran. Danilo didn't sell at the checkpoint again." `[PH]`
- **The evening act** gives the day an ending instead of a timer. The barrier coming down at 9:00 is the closing image, and the light going is pressure of its own.

## 8. Decisions for Knox (recommendation first)

**Settled 2026-11-15 (D63).** Knox: "Take all your recs". All seven stand as recommended: the day is 10 minutes in four acts; the spine and its cues stay put; Kosta has a face; the rival is parked; the light follows the clock in act IV; Danilo is hit on at most one seed in six, never the default, never the frame the desk rewards most; every name and line stays `[PH]` until Knox writes it. Still open under 2: whether G2 is re-baselined once the cast moves the goldens.

1. **10 minutes, a fourth act.** Recommend yes. D45 cut the day to 8 so risk stays dense; the evening keeps it dense because three threads pay off there. Cost: about 25% longer runs. Your 10 overrides the 8.
2. **The spine stays where it is.** Recommend yes. Detention timing and its cues are what G2 measures, and the G2 seeds are sealed. The family's states up to the detention don't change (thread A adds poses only), and the courtyard queue is there from 0:00 so it never moves with D15's drift. New agents move every golden and the day hash regardless; the stringer-gates skill gets read before any of this touches the sim, and whether G2 is re-baselined is your call.
3. **Kosta: a perpetrator with a face.** Recommend yes. "Factions as behavior, not characters" was M1's rule to keep scope down, not a principle. One named militiaman is what makes the detention not faceless. It also makes his face frame a consequence later (the campaign's faction memory).
4. **The rival stringer.** Recommend not yet. Good drama, and useful as a moving cue (follow him and you find the story), but it's a new faction that wants space at the same spots as the player, and that's a mechanic of its own. Parked.
5. **The light goes over act IV.** Recommend yes, but it's work: scene EV is set by place today (H1), not by time. The meter and the score have to follow the clock, or the photographs lie about the light.
6. **How dark the seeds go.** Danilo hit (B3) is the hardest beat here. One seed in six, by weight in the data, never the default, and never the frame the desk rewards most.
7. **Names, lines, the wedding song.** All yours. Placeholders until then.

## 9. What it takes to build (for when it's built)

None of this is a new engine; it's the existing stage machinery with more on the clock.

| Piece | What | Lane |
|---|---|---|
| perfaudit first | 38 people with Lumen on, in Window B (06:00 to 07:00), before anything is added. If it doesn't fit 33 ms, the wedding shrinks before anything else | L3 |
| The day's length | `day01.json` `duration_s` 495 → 600, act IV's stages added after the aftermath. Moves the day hash and every golden; the commit says so | L2 |
| Named agents | `data/cast/day01.json`: a person per thread, taken from an existing group (or the new wedding group), a schedule (beats: time or spine-relative time, zone, behaviour), and weighted seeded endings. The sim draws the ending from a named splitmix64 stream per person. The family's states before and during the detention are untouched | L2 |
| New behaviours | sit, queue-hold, carry cans, argue, run-bent, cover a body, dance, smoke, play the accordion; a few clips each (FreeLib, Dramatic Death and Shopee already on disk, D49; anything missing goes on a list for you) | L2 |
| World state on the clock | the standpipe on/off; the barrier up/down; the wedding car (a vehicle with a route); the chair as a prop that moves; b1's top floor and stairwell open in the floor graph for the wedding | L2 |
| Watch points | a stair, ladder or doorway near each of the four sites for Danilo, in the floor graph | L2 |
| Cues | horn, accordion, the pipe, voices, the soldier walking: cue lines in `data/cues`, sounds from `/Game/Audio` or a list for you | L2 data, Knox copy |
| Scoring | each beat a stage with a moment and apex ticks; shot-list entries per thread | L1 |
| Time-of-day light | the sim's EV follows the clock in act IV (decision 5) | L1 + L2 |
| The desk | which thread runs under which lean; consequence lines per person | L1 plumbing, Knox copy |

Order: perfaudit, then the day's length, then named agents and act I, because routines are cheap and prove the threads read in free roam. Then the three spine-hung threads (A, B, E), then the wedding, then the evening.

## 10. After this day (the siege, one line each)

Day 01 is the first of the five-day siege (BUILD_PLAN §4, parked until G6). Who lives through day 01 is who walks the block on day 02.

- **Day 02 · Water** `[PH]`: the pipe doesn't come back. Mira's thread is the day.
- **Day 03 · The ceasefire** `[PH]`: white vehicles, the press arrives, a ceasefire until noon that breaks at a seeded time.
- **Day 04 · The fire** `[PH]`: b1 burns. The floor where the wedding danced is gone. Wiring from a roof at night (bank §4).
- **Day 05 · The road out** `[PH]`: a convoy leaves. Who's on it is everything that happened before.
