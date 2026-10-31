# BANK — parked design from the "SHUTTER SPEED" handoff

**2026-10-30 · stringer-spec. Parked, not planned.** The corrected remains of the handoff, kept so nobody has to re-derive them. Nothing here is M1 scope except what D35 and the H tickets in EXECUTION_PLAN §5 took. Pulling anything out is a decision gated on M1 proving the loop (BUILD_PLAN §4). Findings and reasons are in [AUDIT_SHUTTER_SPEED.md](AUDIT_SHUTTER_SPEED.md).

**Rules for anything that comes out of here:**
- The sim owns truth (D4). Anything that scores or changes the world is sim data, in integers, and replays headless. UE draws it.
- No real war, place, person or unit. Real brand names stay in this file: anything that ships gets an invented one.
- No direct analogue of a specific real atrocity, however the names are changed.

---

## 1. Period lock (taken, D35; Knox kept it fictional, D36)

A fictional country, early 1990s, a civil war after a federation broke up. The lock gives Knox's copy and the street's props a vocabulary at no code cost.

- **Press:** no press pool and no censor board. Film on the body, chemistry in a hotel, pictures wired over a satellite terminal against a deadline. Photographers carry two or three bodies instead of changing lenses in dust.
- **Money:** one hard foreign currency. Cigarette cartons, spirits, batteries and diesel buy passage.
- **Sides:** regular army, territorial defenders, peacekeepers in white vehicles who won't intervene, paramilitaries who answer to no one.

M1 stays one day, one block, four sides as BUILD_PLAN §3 has them. Peacekeepers and the hotel wait for the campaign.

## 2. Cameras — un-parks when scoring feels right (BUILD_PLAN §4)

| Role | Real reference | Lens, film | Behaviour |
|---|---|---|---|
| Close | Nikon F4s (5.7 fps on the MB-21 grip, 6 AA) or Canon EOS-1N from Nov 1994 | 28 mm f/2.8, Tri-X | Loud. Dead battery = dead camera, and cold kills batteries |
| Long | Nikon FM2 | 105 mm f/2.5 or 180 mm f/2.8, slide | Fully mechanical, works with no battery. Front glass glints from a dark window. **Not an F3:** its shutter is electronic, with one mechanical backup speed near 1/60 |
| Quiet | Leica M6 | 35 mm f/1.4, HP5 Plus | Quiet mechanical cloth shutter. Battery only runs the meter. Slow to reload (bottom-loading, knob rewind) |

The point of the three bodies is that changing what's on the camera costs time. M1 takes that much as a timed lens swap (H2).

Only the quiet body has f/1.4. Any design that assumes f/1.4 is really about that body. Calm hand-holding depends on focal length: the 1/focal rule is already in `weights.json`.

**Motor drive.** Burns 33 frames in 5.8 s at 5.7 fps. Blocked by the capture path: `AStringerPlayRunner::CaptureShot` does its sub-frame captures, readback and disk write on the spot (`StringerPlayRunner.cpp:255-264`), at a cost nobody has measured under a burst. Way through: render shots after the street by replaying the sim to each shot tick. Poses are deterministic and the picture needn't be, so there's no hitch at any frame rate.

**Rangefinder patch.** A second `USceneCaptureComponent2D` beside the lens at the real base (mechanical 69.25 mm, not 68), 128 × 128, for the focus patch. Right that a screen-space offset has no disocclusion data. It's a second scene traversal every frame, though, and frame cost is the riskiest unknown.

**Flash.** Top sync: F4 and FM2n 1/250, FM2 1/200, F3 1/80, M6 1/50.

## 3. Film and filters — un-parks when scoring feels right

| Stock | Latitude | Field process |
|---|---|---|
| Tri-X class B&W | About 1 stop under, 2-3 over [secondary]; pushes to 1600 | Hotel bathroom, poor water |
| Slide (Velvia from 1990; Provia 100 from about 1993-94) | About ±½ stop | Lab, so it has to be flown out |
| Colour negative | Good highlights | C-41 at 100°F. "Fuji Press 800" probably post-dates 1995: check before using the name |

| Filter | Factor | On panchromatic film |
|---|---|---|
| Yellow #8 | 2× (1 stop) | Sky darkens |
| Orange #16 | About 3× (about 1⅔ stops) | Sky darker, smoke separates |
| Red #25 | 8× (3 stops) | Sky near black. **Reds and skin lighten, so blood loses contrast** |
| Green (#56, #58) | Check per film | Reds darken. The filter that makes blood read |

**Build path.** All offline, in `tools/develop.py`: stock = channel mix + `SPREAD`, filter = channel mix + a fixed EV offset on the shot. No compute shader. Film defects (dust, drying marks, light leaks) go there too. Cold-wash reticulation is largely a myth on modern emulsions [secondary]: fine as drama, not as physics.

**Spectral mix, the one item with a date.** `develop.py:100` is Rec.601 labelled "orthochromatic-leaning", and it's neither ortho nor a panchromatic response. A real panchromatic mix is the handoff's best look idea. **It can't change before g0d is judged.** After a pass it would change the look that passed, so Knox sees a before and after on non-gate frames before it lands.

## 4. Hotel, scan, uplink — un-parks with the campaign

Between days: a shelled hotel, the press's base.

1. **Develop** in a dark bathroom. Water and dust mark the negative.
2. **Contact sheet and loupe.** Already built, as the darkroom.
3. **Scan** to a laptop on rationed generator power. In period: Nikon LS-10 (1993), PowerBook (1991). A Leafax 35 scanned and transmitted on its own.
4. **Wire** before the deadline, from an exposed roof or balcony. A 500 KB JPEG at 9.6 kbps takes 6.9 min on an Inmarsat-A class terminal: fold-up dish about 120 cm, under 30 kg. An M class terminal is a flat panel at 9-13 kg and 2.4 kbps: 27.8 min for the same file, so it sends a smaller picture (the record has 150-300 KB).

This is the axis again at night: minutes exposed on a roof, against a deadline. From Sarajevo the terminal needs clear sky at 25-30° elevation to the south-west or south-east (my geometry). **The threat is being seen on a roof.** Mortars homing on the RF has no source; keep it out, or call it rumour in the fiction.

## 5. Barter, checkpoints, sides — un-parks with the campaign

Passage, fixers and generator hours cost hard currency or goods. Each side reads a checkpoint its own way: papers, bribes, or nothing works. Pairs with faction memory and the fixer, both parked already.

## 6. Set-pieces — un-parks on a trigger

**Trigger:** G6 logs "replay now = n" on 2 of 3 with a low tense-moment count, or a RETHINK review points at pacing. This is the first thing out of Parked if M1 turns out dull. The handoff is right to worry about that.

**How, if it un-parks:** the player rides a sim-owned mover on the floor graph (a car, an APC, the last man in a squad). Events and apex ticks are data. Sequencer may drive cosmetics, never truth. G2 and G4.c still have to mean something, so a ride is one stretch of a day and the rest stays free movement.

| Archetype | In sim terms |
|---|---|
| The boulevard run: shooting sideways from a car at speed | The existing pan bonus (`lib.rs:226-228`) already rewards this. New: the mover, and a vehicle speed in the data |
| The light collapse: a wall goes and a dark room floods with sun, about 9 stops in under 3 s | An event changes a light rect (H1's plumbing). UE swaps a broken mesh and lights the dust with local lights and fog. **No Lumen.** The score reads the sim's EV |
| The bait trap: early small events burn the roll before the climax | In M1 as W5 authoring (EXECUTION_PLAN §5): one roll and no reload already give it teeth. A timed reload comes with multiple rolls: 8 s power rewind plus handling, far longer by hand |

## 7. Catalysts and staging — Knox's call

The handoff's lit cigarette, shout and flash make subjects react, which reverses BUILD_PLAN §1 ("they affect nothing") and §2 ("cannot interfere"). So they can't just be added.

**The version worth having:** make interference the editorial axis. The history in §8 is full of it: bodies moved, flags re-raised, bursts montaged in, a watch retouched. The player *can* light the cigarette or call out, the frame gets the eye contact, the sim marks it `staged`, and the desk doesn't care until the day someone does. "Truth versus what runs" becomes something the player does with their hands.

Handoff numbers as a start: lighter gives a 4 s key light on a face, a shout gives 0.8 s of eye contact, direct flash stuns for 2 s and then draws fire. Needs a real marking mechanism: the handoff's `bWasStagedByPlayer` had nothing that set it. **Un-parks when** the campaign is green-lit and Knox reverses §1 and §2.

---

## 8. Reference photographs (corrected)

**Reference only, for Knox's thinking on weights, desk voice and consequence copy.** Never recreated in the game, never a prop, an unlockable or a ship asset. People are named as the public record names them; some were children. Status is the handoff's entry against outside sources, checked 2026-10-30. **OK** holds; **WRONG** corrected here; **DISPUTED** the record disagrees or the handoff overstated; **OPEN** couldn't be settled. Agents couldn't open some primary pages (loc.gov, iwm.org.uk, pulitzer.org); those points rest on secondary or mirrored text. "Me" marks what I re-checked myself.

| # | Photograph | By | What the record supports | Status | Source |
|---|---|---|---|---|---|
| 1 | Cerro Gordo amputation, 1847 | Unidentified | Mexican Army chief surgeon Pedro Vander Linden amputating in the field, captured when US troops took the field hospital. "Earliest" contested by Yale's Saltillo daguerreotypes | WRONG | militaryimagesmagazine.com/?p=372; collections.library.yale.edu/catalog/2001683 |
| 2 | Valley of the Shadow of Death, 1855 | Roger Fenton | Cannonballs in a ravine road; exposures of several seconds. Two plates exist, one with balls on the road. Whether that was staged is argued | OK | albert.rct.uk (Valley of the Shadow of Death) |
| 3 | The dead of Antietam, 1862 | Alexander Gardner, James Gibson, for Brady | The Hagerstown road fence views show infantry. The artillerymen are a separate view. Sold as stereo cards and engraved in Harper's | DISPUTED | paw.princeton.edu Gardner slide show; history.com battle-antietam-photography |
| 4 | Home of a Rebel Sharpshooter, 1863 | Gardner, O'Sullivan | Body moved over 40 yards and a gun added (NARA). The rifle "probably a prop" (Frassanito). "Fraudulently" and "his own" go beyond the record | DISPUTED | archives.gov/press/press-releases/2013/nr13-110.html |
| 5 | The Scourged Back, 1863 | McPherson & Oliver | Baton Rouge, around a Union medical exam. "Peter" by the man's own statement. "Gordon" comes from a Harper's composite, and they may be two men (Silkenat 2014). Recruitment use loosely documented | DISPUTED | pure.ed.ac.uk Silkenat 2014 |
| 6 | USS New Ironsides in action, 1863 | Haas & Peale | "One of the first" combat photographs. Engaging Wagner and Gregg by Kaplan; older captions say Sumter and Moultrie | DISPUTED | kaplancollection.org Haas & Peale |
| 7 | Over the Top, 1916 | Ivor Castle | Staged at a training session near Saint-Pol. Bursts montaged from negatives shot at a trench mortar school. Falsely captioned Courcelette | DISPUTED | canadashistory.ca over-the-top; cefrg.ca Ivor Castle |
| 8 | Chateau Wood, 1917 | Frank Hurley | Five Australian gunners on a duckboard track, 29 Oct 1917 | OK | awm.gov.au/collection/E01220 |
| 9 | The Falling Soldier, 1936 | Robert Capa | Background matched to Espejo, about 50 km from Cerro Muriano (Susperregui 2009). Probably not Borrell. Posed is argued, not proved. No source says "training exercise" | DISPUTED | en.wikipedia.org/wiki/The_Falling_Soldier; albavolunteer.org 2010 |
| 10 | Wait for Me, Daddy, 1940 | Claude Dettloff | New Westminster, Warren "Whitey" Bernard, 5 | OK | collections.library.ubc.ca 2014-02-26 |
| 11 | "The Last Jew in Vinnitsa", 1941 | Unknown | Berdychiv citadel, probably 28 Jul 1941, Einsatzgruppe C (Matthäus 2023). Shooter identified in 2025 as Jakobus Onnen by AI face match, the author's claim. No source names the pistol | WRONG | en.wikipedia.org/wiki/The_Last_Jew_in_Vinnitsa; jns.org AI facial recognition |
| 12 | Grief, 1942 | Dmitri Baltermants | Kerch, 2 Jan 1942. Mostly Kerch Jews shot at the Bagerovo ditch in Dec 1941, under occupation, not in a retreat. Clouds from another negative | DISPUTED | en.wikipedia.org/wiki/Grief_(photograph); collections.yadvashem.org Bagerovo |
| 13 | Kombat, 1942 | Max Alpert | Yeryomenko, 12 Jul 1942, near Khorosheye. Accepted, not certain. Killed minutes later, not seconds. "Kombat" is a misnomer | DISPUTED | en.wikipedia.org/wiki/Kombat_(photograph) |
| 14 | Warsaw Ghetto boy, 1943 | Konrad or a Propaganda Company member, unproven | Blösche holds an MP 28, pointed down toward the boy. The boy is unidentified | WRONG | pov.imv.au.dk/Issue_15/section_1/artc2A.html |
| 15 | Into the Jaws of Death, 1944 | Robert Sargent | Chief Photographer's Mate on a Coast Guard LCVP, not the coxswain. Company E, 16th Inf by NARA | WRONG | archives.gov/research/still-pictures/highlights/into-the-jaws-of-death |
| 16 | The Magnificent Eleven, 1944 | Robert Capa | Riley the best candidate, not confirmed, and the sector is contested. Coleman and Baughman argue about 11 frames on one roll; Morris later conceded the melted-rolls story may be false. "Impossible" overstates it | DISPUTED | historynet.com Face in the Surf; nearbycafe.com photocritic p=21251 |
| 17 | The "thousand-yard stare", 1944 | Ray Platnick | Pvt Theodore J. Miller, 22nd Marines, off Engebi, Feb 1944. A rival ID exists. Not Smith, not "Weaver" (me) | WRONG | historynet.com the-haunted-eyes-of-pvt-miller-at-eniwetok-atoll |
| 18 | Saipan baby, 1944 | W. Eugene Smith | Infant found alive in a cave and freed by troops. Survival unknown. No source ties this cave to grenade suicides | DISPUTED | time.com/4353825/eugene-smith-battle-of-saipan |
| 19 | Raymond Bowman, 1945 | Robert Capa | Leipzig balcony, 18 Apr 1945. 20 days before V-E Day. "Last man to die" is LIFE's caption | OK | en.wikipedia.org/wiki/Raymond_J._Bowman |
| 20 | Buchenwald bunks, 1945 | Pvt Harry Miller | Signal Corps, 16 Apr 1945, Elie Wiesel in the second row. Bourke-White shot other frames | WRONG | encyclopedia.ushmm.org Elie Wiesel photographs |
| 21 | Raising the Flag on Iwo Jima, 1945 | Joe Rosenthal | Six Marines: Strank, Block, Sousley, Hayes, Schultz, Keller. No corpsman (USMC 2016, 2019) | WRONG | marinecorpstimes.com 2016-06-23 |
| 22 | USS Bunker Hill, 1945 | US Navy | 11 May 1945, two Zeros 30 s apart | OK | en.wikipedia.org/wiki/USS_Bunker_Hill_(CV-17) |
| 23 | Flag over the Reichstag, 1945 | Yevgeny Khaldei | Posed. Flag sewn from tablecloths, second watch retouched, smoke montaged | OK | rferl.org/a/1144539.html |
| 24 | Nagasaki cloud, 1945 | Charles Levy, per NARA series | Getty calls the individual unknown. Height 60,000 ft (NARA) or about 52,500 ft (Nagasaki museum) | DISPUTED | ahf.nuclearmuseum.org charles-levy; getty.edu ib_nagasaki |
| 25 | V-J Day in Times Square, 1945 | Alfred Eisenstaedt | Leica IIIa. The sailor's identity is contested | OK | en.wikipedia.org/wiki/V-J_Day_in_Times_Square |
| 26 | Vienna homecoming, 1947 | Ernst Haas | Südbahnhof, a woman holds up a photo to a returning POW. "Mother", "missing", "faded" unconfirmed | OPEN | blogs.fcdo.gov.uk viennamemories-4 |
| 27 | The Ink Flag, 1949 | Micha Perry | Adan is on the pole. Flag drawn in ink on a sheet | WRONG | ynetnews.com L-4635640 |
| 28 | Grief in Korea, 1950 | Al Chang | 28 Aug 1950, Haktong-ni | OK | prologue.blogs.archives.gov/?p=12263 |
| 29 | Capt. Ike Fenton, 1950 | David Douglas Duncan | Naktong River, Pusan Perimeter, summer, rain. Not Chosin | WRONG | art.nelson-atkins.org objects/51001; time.com/3667583 |
| 30 | The Burning Monk, 1963 | Malcolm Browne | Saigon, 11 Jun 1963 | OK | en.wikipedia.org/wiki/Malcolm_Browne |
| 31 | Yankee Papa 13, 1965 | Larry Burrows | The dying man is 1st Lt James Magel, co-pilot of YP-3. Farley crew chief, 21 | WRONG | historynet.com one-wild-ride-destiny; time.com/3879815 |
| 32 | Flight to Safety, 1965 | Kyoichi Sawada | Loc Thuong, Binh Dinh, Sep 1965. No source for "Locust River" | OPEN | worldpressphoto.org 1965 kyoichi-sawada-sn |
| 33 | Reaching Out, 1966 | Larry Burrows | Hill 484, 5 Oct 1966, during Operation Prairie | OK | spencerart.ku.edu object 15581 |
| 34 | Medic Thomas Cole, 1966 | Henri Huet | 30 Jan 1966, An Thi, treating a 1st Cav soldier. Inside Masher by date, not Irving | WRONG | en.wikipedia.org/wiki/Operation_Irving; en.wikipedia.org/wiki/Operation_Masher |
| 35 | Flower Power, 1967 | Bernie Boston | Regular Army MPs of the 503rd by the Pulitzer wording. Some museums say National Guard | DISPUTED | rit.edu/pulitzers/entries/bernie-boston-1967-finalist |
| 36 | Saigon Execution, 1968 | Eddie Adams | Loan and the revolver hold. The rank and identity of the man shot are contested | DISPUTED | en.wikipedia.org/wiki/Saigon_Execution |
| 37 | Shell-Shocked Marine, 1968 | Don McCullin | Hue, Feb 1968. Rifle model and grip not in text sources; name unknown | OPEN | tate.org.uk McCullin AR01201 |
| 38 | My Lai, 1968 | Ronald Haeberle | Army Leica for B&W, personal Nikon for colour | WRONG | time.com/5200422; pbs.org mylai-massacre-evidence |
| 39 | Kent State, 1970 | John Filo | 4 May 1970 | OK | en.wikipedia.org/wiki/Mary_Ann_Vecchio |
| 40 | The Terror of War, 1972 | Credit disputed | World Press Photo suspended attribution to Nick Út on 16 May 2025 after *The Stringer*, naming Nguyễn Thành Nghệ as a possibility; AP keeps Út's credit. Litigation reported (me on the suspension) | DISPUTED | worldpressphoto.org/news/2025/authorship-attribution-suspended-for-the-terror-of-war; theconversation.com 267440 |
| 41 | Burst of Joy, 1973 | Sal Veder | Travis AFB. The family ran from a car | WRONG | en.wikipedia.org/wiki/Burst_of_Joy |
| 42 | Fall of Saigon, 1975 | Hubert van Es | From a balcony of the UPI office on a 300 mm. 22 Gia Long, Air America UH-1. Ladder material not in sources | WRONG | upi.com 2015-04-28; en.wikipedia.org/wiki/22_Gia_Long_Street |
| 43 | Firing Squad in Iran, 1979 | Jahangir Razmi | Sanandaj airport, 27 Aug 1979. Nine of the eleven were Kurds, two Shah-era police. "Revolutionary Guards" unconfirmed | DISPUTED | joshuaprager.com a-chilling-photographs-hidden-history |
| 44 | Afghan Girl, 1984 | Steve McCurry | Nasir Bagh. Gula's own later account contradicts "orphan". Camera and film rest on an infobox | DISPUTED | nationalgeographic.com afghan-girl-revealed; en.wikipedia.org/wiki/Sharbat_Gula |
| 45 | Tank Man, 1989 | Jeff Widener | Beijing Hotel, Nikon FE2, 400 mm + TC-301 | OK | globalnews.ca 1371784 |
| 46 | Grief on a chopper, 1991 | David Turnley | 27 Feb 1991, Kozakiewicz. Alaniz was Pvt or Spc by source; Black Hawk and MASH unconfirmed | DISPUTED | worldpressphoto.org 1992 david-turnley; fallenheroesproject.org andy-alaniz |
| 47 | Highway 80, 1991 | Kenneth Jarecke | 28 Feb 1991 | OK | marble.nd.edu/item/2004.007 |
| 48 | The Marlboro Marine, 2004 | Luis Sinco | Fallujah, Nov 2004, James Blake Miller. "12 hours" and camouflage paint not in sources | OPEN | en.wikipedia.org/wiki/James_Blake_Miller |
| 49 | The Hooded Man, 2003 | SSgt Ivan Frederick | Abdou Hussain Saad Faleh. **Not Ali Shallal al-Qaisi:** NYT correction, March 2006 | WRONG | nbcnews.com wbna11892241; en.wikipedia.org/wiki/The_Hooded_Man |
| 50 | Tal Afar, 2005 | Chris Hondros | 18 Jan 2005, Samar Hassan, 5. Hondros's own account says an evening patrol around 6 pm, not a checkpoint; many outlets say checkpoint | DISPUTED | democracynow.org 2007-04-05 |

---

## 9. Hardware sources

Primary where one could be opened. [snippet] rests on search-result text; [secondary] on a forum, retailer or hobbyist page.

- **Nikon F4, F4s:** en.wikipedia.org/wiki/Nikon_F4; imaging.nikon.com/imaging/information/chronicle/rhnc01f4-e/. Power rewind about 8 s: scribd.com/doc/306840346 [snippet].
- **Canon EOS-1N:** global.canon/en/c-museum/product/film175.html.
- **Nikon F3:** eecs.yorku.ca/~oz/nikon/bodylens/F3.htm. **FM2:** en.wikipedia.org/wiki/Nikon_FM2; imaging.nikon.com/imaging/information/chronicle/cousins13-e/.
- **Leica M6:** en.wikipedia.org/wiki/Leica_M6; lens-db.com/camera/leica-m6-1984.
- **Film:** en.wikipedia.org/wiki/Kodak_Tri-X; l-camera-forum.com topic 258925 [secondary]; en.wikipedia.org/wiki/Velvia; bluemooncamera.com exhibit 214; petapixel.com 2024-09-24 (HP5 Plus); en.wikipedia.org/wiki/Fujifilm_Superia.
- **Filters:** en.wikipedia.org/wiki/Filter_factor; dofmaster.com/bw_filters.html; ifolor.ch colour-filters-in-black-and-white-photos; tanotis.com Tiffen #56.
- **Process:** en.wikipedia.org/wiki/C-41_process; en.wikipedia.org/wiki/E-6_process; ilfordphoto.com film processing chart; photrio.com threads [secondary].
- **Scanners, laptops:** imaging.nikon.com/imaging/information/products_history/1990/; apimagesblogtemp.squarespace.com AP at 175 part 7; en.wikipedia.org/wiki/PowerBook_100_series; nextgov.com 1996/04 (US military in Bosnia, 1996).
- **Inmarsat:** ethw.org/Milestones:MTI_Portable_Satellite_Communication_Terminals,_1987-1995; wavecom.ch systems table; kddi.com 1996 release; ewh.ieee.org/r10/tokyo/aps/jp/imghis/137.pdf.
- **Locating satphones:** rferl.org/a/marie_colvin_death_concerns_about_safe_use_satelite_phones/24495230.html. No source for 1990s direction-finding of an uplink.
- **Sarajevo:** sarajevo.travel holiday-hotel; archive.spectator.co.uk 1993-08-28 and 1993-10-16; dmu.ac.uk 2021 *Reporting the Siege of Sarajevo*.
- **Bijeljina, 1992 (the source the handoff's minigame misdescribes; not for use in the game):** theglobeandmail.com article25016202; encyclopedia.com pictorial-guide-hell; aljazeera.com 2015/5/14; detektor.ba 2015-10-20.
- **UNPROFOR VABs:** en.wikipedia.org/wiki/Battle_of_Vrbanja_Bridge; foreignlegion.info 2019-08-20.
- **Reload cost:** popphoto.com 2012/06.
- **Exposure:** en.wikipedia.org/wiki/Exposure_value; en.wikipedia.org/wiki/Sunny_16_rule.
