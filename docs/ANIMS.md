# STRINGER — animation sourcing (D19)

L2, 2026-10-23 (overnight lane B). Desk research only: nothing was downloaded. Every claim below comes from the linked page. Anything marked *unverified* has to be checked in the asset before we rely on it.

**2026-10-30 (D40): see "Owned packs and shortlist" at the end of this file. It's newer than the research below.**

**What we need.** D10 says the engine's Manny/Quinn template covers walk, idle, jog, deaths, hit reacts and rifle. Five clips are still missing. Each maps to a `data/anims/manifest.json` entry:

| Need | Manifest anim | Sim use |
|---|---|---|
| flee-run | `run_flee` | civilians at dispersal, 420 cm/s |
| crouch-cower | `crouch_cower` | `freeze` hold |
| hands-up | `hands_up` | detainees, `detained` hold (the G2 subject) |
| kneel | `kneel` | detainees after window_end |
| drag/carry a body | `drag_carry` | medics in the aftermath |

`crouch_cower`, `hands_up` and `kneel` are sim *holds*. The puppet stands still, so a looping idle-in-pose works for each. `run_flee` and `drag_carry` are locomotion and need root-motion-free loops at the sim's speed.

## Candidates

### 1. Quaternius — Universal Animation Library 2 (UAL2)
- **License:** CC0 1.0 ("Free to use in personal, educational and commercial projects"). Commercial use is fine and no credit is required.
- **Tiers:** Standard is free (the itch caption says 42 animations; the 80.lv/DP coverage puts it at about 70% of the set). Source, at $14.99+ on itch, adds the full 130+ clips and the .blend. Both tiers are CC0.
- **Format:** Standard ships per-engine exports. The Unreal export is **.glb** ("Unreal 5 or later" to import), plus FBX/glTF. Source adds .blend. Each clip comes in a root-motion and a no-root-motion version.
- **Skeleton:** Quaternius' own "universal humanoid rig", which the page says works with Mixamo-style rigs. No bone list is published. DigitalProduction quotes the author: "no guarantees … drop-in compatibility" with the UE mannequin.
- **Coverage, from the free-tier names shown on itch** (IDLE_CARRY, WALK_CARRY, LAYFACEUP, KNOCKBACK, COUGHING, WAVE, ZOMBIE_*, SWORD_*, …):
  - flee-run: **no** (UAL2 is combat, parkour, farming and zombie; base locomotion is in UAL1)
  - crouch-cower: **no** in the listed names
  - hands-up: **no** in the listed names (IDLE_POSE_ARMS is *unverified*)
  - kneel: **no** in the listed names (HARVEST / PLANT_SEED may include a crouch or kneel, *unverified*)
  - drag/carry: **partial**. IDLE_CARRY / WALK_CARRY is an object held in front, not a body. LAYFACEUP could serve as the carried or dragged person's pose.
- **Download:** https://opengameart.org/sites/default/files/universal_animation_library_2standard.zip (10.3 MB, OGA mirror) · https://quaternius.itch.io/universal-animation-library-2
- **Clip list:** the web viewer at https://quaternius.com/animviewer.html (a Godot WASM app; open it in a browser to list every clip). No page publishes the full names as text.

### 2. Quaternius — Universal Animation Library 1 (UAL1)
- **License:** CC0 1.0, same terms as UAL2. Same rig, so one IK Rig covers both.
- **Tiers:** Standard is free (45 clips). Pro is $9.99+ (120+ clips, game-ready exports). Source is $14.99+ (.blend).
- **Format:** GLB for Unreal (v2.0 moved off FBX and fixed a "double root" on Unreal). FBX and GLB for the others. v3.0 added root motion to locomotion, and every 8-direction step now starts on the left foot.
- **Coverage, from the category text** ("8-direction locomotion, jog, sprint, push, crawling, swimming, sitting, death, combat and gun, emotes"):
  - flee-run: **partial**. Sprint is a generic sprint, not a panicked flee with the arms over the head.
  - crouch-cower: *unverified* (crouch locomotion is likely; a cower is not listed)
  - hands-up, kneel: *unverified*, not in the category list
  - drag/carry: **no** ("push" is listed; drag is not)
- **Known issue:** a Godot store review says the UpperChest bends too much in most clips. Check this on Manny after retargeting.
- **Download:** https://quaternius.itch.io/universal-animation-library · https://quaternius.com/packs/universalanimationlibrary.html

### 3. CMU Graphics Lab Motion Capture Database
- **License:** not a named licence. CMU's terms say: free to use, modify and share; "you may include this data in commercially-sold products, but you may not resell this data directly, even in converted form". The acknowledgment line "The data used in this project was obtained from mocap.cs.cmu.edu" is requested. That is commercial-OK in a shipped game. Not CC0, but the restriction only bars reselling the raw data.
- **Format:** ASF/AMC and C3D at the source (http://mocap.cs.cmu.edu). An FBX conversion of the whole database is at 4TU (https://doi.org/10.4121/0448aab2-3332-449f-a8e2-d208cb58c7df.v1), and the cgspeed BVH conversions are well known.
- **Skeleton:** the CMU ASF skeleton (31 joints, hip-rooted). FBX/BVH → IK Rig with manual chains.
- **Coverage** (trial ids from the database search, each with a rendered .avi preview on the site):
  - flee-run: **yes, raw**. `16_*` run/jog with veers and sudden stops; `79_73` "scared"; `91_32` "ScaredWalk"; `142_16` "Scared"
  - crouch-cower: **partial**. `139_09` "Ducking", `77_09` "duck to avoid flying object", `136_09` "Walk Crouched"
  - hands-up: **no** match for hands/arms up, surrender or arrest
  - kneel: **partial**. `22_03` "B kneels, comforts A" (a two-person take; use subject B's kneel-down and hold)
  - drag/carry: **partial**. `81_08` "drag heavy object" (the dragger only), `70_*` / `111_36` carry suitcase or object
- **Cost:** raw mocap has to be trimmed, looped and cleaned for foot sliding, so expect an hour or more per clip in Blender.

### 4. Mixamo (Adobe), for comparison
- **License:** Adobe's Mixamo FAQ (community.adobe.com, 2022) says it is free for "unlimited commercial or non commercial use", video games included. The one thing you can't do is "distribute the raw character and animation files" outside the team. The FAQ ties this to a "technology preview" and is undated beyond 2022, so re-read Adobe's terms before shipping. Requires an Adobe login.
- **Format:** FBX (with or without skin, at 30 fps), Mixamo skeleton (`mixamorig:*`). UE 5.4+ IK Retargeter auto-maps Mixamo to Manny well.
- **Coverage:** the big library almost certainly has panicked runs, cowers, surrender poses and kneels. Exact clip names are *unverified* from here; search Mixamo for "surrender", "terrified", "kneel", "drag".
- **Download:** https://www.mixamo.com. This is the lane that D10 already planned on.

### Also looked at, not recommended
- **Rokoko free Motion Library / 263-asset pack:** "commercial use" is stated, FBX is pre-exported for UE5 and Mixamo, and a sign-up is required. The themed packs are magic, dance, superhero and TV, with no listing of the five we need. Fall back to it only if Mixamo fails.
- **Motion-Cast "Various attitudes" (Godot store):** "Royalty Free", 16 emotes (cough, exhausted, looks around). None of the five.
- **Mocap Online "Mobility Starter" (Fab):** UE4 skeleton retargeted to Manny, locomotion only. No licence or price on the page.
- **Bandai-Namco Research motion dataset, AMASS:** non-commercial licences, so excluded.

## Retarget path to UE5 Manny (all candidates)
1. Import. Quaternius: the Unreal **.glb** (Interchange glTF, UE 5+), no-root-motion variant (the sim drives position). CMU: the 4TU FBX, or BVH→Blender→FBX. Mixamo: FBX without skin plus one skinned FBX for the skeleton.
2. **IK Rig** for the source skeleton. UE 5.4+ "Auto Create IK Rig" / auto-retarget chains handles the Mixamo-style naming. CMU needs its chains set by hand (spine, neck/head, both arms, both legs, root = hip). Make one IK Rig per source rig: UAL1 and UAL2 share one.
3. **IK Retargeter** source rig → `IK_Mannequin` (Manny, from the template's Characters/Mannequins). Fix the retarget pose (A/T-pose mismatch) once, then batch-export the clips onto `SK_Mannequin`.
4. Put the results in `ue/Content/Anims/<Source>/` (L2) and map them to the manifest names in the puppet AnimBP. The manifest's `height_cm` stays the sim truth: check the retargeted cower/kneel heights against 110/120 cm and the hands-up height against 195 cm. Report any big difference so the capsule data can follow.

## Recommendation
- **Holds (`hands_up`, `kneel`, `crouch_cower`): author them on Manny in UE** (Control Rig / Sequencer → a pose asset with a few seconds of breathing loop). They are static holds in the sim, they are the subject of the G2 photograph, and making them ourselves gives zero licence risk plus full control of the silhouette the scorer reads. CMU `22_03` (kneel-down) and `139_09` / `142_16` (duck, scared) are free reference or base layers if hand-keying looks stiff.
- **`run_flee`:** start from **UAL1 Standard** sprint (CC0, GLB for UE) and add a panic upper-body override (arms up, hunched) as an additive layer. If that reads too clean, use CMU `79_73` / `91_32`.
- **`drag_carry`:** **Mixamo** (search "drag"). Nothing CC0 here covers a two-person body drag. CMU `81_08` gives a usable dragger, and the dragged side is a LAYFACEUP-style pose (UAL2) or a physics-blended ragdoll attached at the wrists.
- **What still needs Mixamo:** `drag_carry` for sure, plus `run_flee` / `crouch_cower` if the CC0 or hand-authored versions fail Knox's eye. If Knox would rather not hand-key, Mixamo covers all five in one sitting, the plan D10 already had.
- **Before downloading:** open the UAL viewer and confirm the clip names marked *unverified* above. If UAL1 Pro turns out to have a kneel or hands-up, $9.99 beats hand-keying.

## Sources
- https://opengameart.org/content/universal-animation-library-2
- https://quaternius.itch.io/universal-animation-library-2
- https://quaternius.itch.io/universal-animation-library
- https://quaternius.com/packs/universalanimationlibrary.html · https://quaternius.com/packs/universalanimationlibrary2.html · https://quaternius.com/animviewer.html
- https://digitalproduction.com/2026/02/10/130-animations-one-rig-zero-drama/
- https://80.lv/articles/get-your-hands-on-over-120-ready-to-use-game-animations
- https://store.godotengine.org/asset/quaternius/universal-animation-library/
- http://mocap.cs.cmu.edu/search.php (trial ids above) · https://data.4tu.nl/datasets/0448aab2-3332-449f-a8e2-d208cb58c7df/1
- https://community.adobe.com/questions-696/mixamo-faq-licensing-royalties-ownership-eula-and-tos-589400
- https://www.rokoko.com/resources/download-263-rokoko-motion-capture-assets · https://www.cgchannel.com/2020/03/get-150-free-mocap-moves-from-rokokos-motion-library
- https://store.godotengine.org/asset/motion-cast/various-attitudes-animations-motion-cast-free01/

## Owned packs and shortlist (D40, 2026-10-30)

**In `ue/Content`, none retargeted yet.** `FreeAnimationLibrary` and `DeadBodies_Poses_nikoff` use a private UE5 `SK_Mannequin`; `AnimStarterPack` uses the UE4 skeleton and needs its own IK rig for the retargeter. Elsewhere and not copied: CC0 radio, siren, boots and body-hit sounds in `C:\Users\KNX\CAGED\audio\sfx_src` (`provenance.csv`); intact vehicles in SwingShift's `VehicleVarietyPack` (1.4 GB, possible wreck bases); SwingShift's `Roll\Sfx` gunfire, whose origin is undetermined.

**Also in `ue/Content` since 2026-10-31, none retargeted: `DramaticDeath`, `FreeAnimsMixPack`, `FreeAnimationsPack2`, `DynamicFalling`, `Free_Crawl_Animation` (UE5 Manny) and `RamsterZ_FreeAnims_Volume1` (UE4 skeleton). Clip lists are in `docs/FAB_LIBRARY.md`.**

**Closed: Knox isn't buying (D41). `docs/FAB_LIBRARY.md` maps what he already has. Kept for reference only.**

**To get, Knox's call.** Fab blocked page fetches, so Fab prices and terms come from search snippets and may be stale. MoCap Online's were read on its pages on 2026-10-30.

| Item | Price | Fills | Licence and notes |
|---|---|---|---|
| [Scared](https://mocaponline.com/products/scared), MoCap Online | $24.99 to 10-31, then $54.99 | Hands up at gunpoint, kneeling, begging, running away, hiding. 60 clips, no clip named as a cower | See the warning below. UE4 skeleton |
| [Death](https://mocaponline.com/products/death), MoCap Online | $9.99 to 10-31, then $19.99 | 16 deaths including gut spills, crawling and bleedouts | See the warning below. UE4 skeleton. [On Fab](https://www.fab.com/listings/2b00697b-9ec7-4962-a996-8f097d4a5898) at about $19.99 |
| [Rifle Pro](https://mocaponline.com/products/rifle), MoCap Online | $74.99 to 10-31, then $149.99 | 390 rifle clips | See the warning below. UE4 skeleton |
| [DBNO Set](https://www.fab.com/listings/558ddaf4-13c5-4c29-bd1a-f122ce15c201), Fab | Unseen | 96 clips on UE5 Manny: injury styles, eight-way crawl, knockdown, death, revive | Unread |
| [MC Danger](https://www.fab.com/listings/f067ffa2-30f2-491e-9a8a-10faf313b373), Fab | About $79.99 | 250+ clips on UE5 Manny: surrender, cower, brace, grief, captivity, hiding | Unread |
| [Weapon Pack Vol.1](https://www.fab.com/listings/1b96954d-e214-48c5-86cb-5ffab060841c), Fab | About $99.99 | 18 modular guns: AK-47, AKMS, AK-74s, SVD, Mosin, pistols, with rigs and animations | Unread |
| [Makarov Pistol](https://www.fab.com/listings/105a1def-da56-49da-ac93-49fced6a229a), Fab | Free | Period sidearm, rigged | Unread |
| [PKM Machinegun](https://www.fab.com/listings/34aad9b0-e053-41bb-b763-8cc40292a7d8), Fab | About $19.99 | Separated parts, six animations, 41k tris | Unread |
| [Military Outfit for MetaHuman](https://www.fab.com/listings/414ec628-5d6b-45d6-b73c-25eb9bbc2676), Fab | About $20.99 | Parametric uniform for the soldiers. Skip its multicam, which is anachronistic. No helmet | Unread |
| [Military Props](https://www.fab.com/listings/78fdd794-99c2-41fc-8ca9-0987161be5cc), Fab | About $14.99 | 52 meshes: sandbags, barbed wire, barriers | LODs unconfirmed |
| [War Background Ambience](https://www.fab.com/listings/b0f673d5-b992-486c-aeba-b6157a4f934a), Fab | About $24.99 | 47 sounds: distant artillery, mortars, firefights | Unread |
| [Free Firearm Sound Library](https://opengameart.org/content/the-free-firearm-sound-library) | Free, CC0 | Base gunfire layer | Weapon list unconfirmed |
| [Sonniss GDC archive](https://sonniss.com/gameaudiogdc/) | Free | 200 GB+ royalty-free sound; no AI training, no resale | War and crowd content unconfirmed |

**Warning on MoCap Online's licence.** Its [licence](https://mocaponline.com/pages/license) section 3 says any use of its assets "in connection with" AI applications needs prior written permission, whether commercial or personal, and doesn't say whether an AI coding assistant importing or retargeting the files counts. Get an answer from mocap@motusdigital.com before an agent handles these files. It also caps the standard licence at 1M end users or $1M revenue.

**Not found:** a G3 or FAL on Fab, a body drag or carry pack, battlefield medic clips, wrecked period vehicles, and period webbing.
