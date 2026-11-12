# Knox's Fab library, mapped to STRINGER

2026-10-30, D41. Read from each listing's description, tags and flags in Knox's library at fab.com: 140 of the 144 items showing at the time (he was still adding). "In the project so far" is what the assets themselves hold. Everything after it is what the seller says, corrected where an asset has since disagreed. Engine versions were checked only for Slice SkeletalMesh.

**Terms, from fab.com/eula.** Most items offer a free Personal tier, open while you've made under $100,000 in the last 12 months in the digital content industry. "NoAI" means no use in datasets for generative AI, in developing it, or as training input. The EULA says tools that only arrange existing content without creating new content aren't generative AI programs, so my reading is that importing, retargeting and placing these is fine, and that sending frames to the grader isn't training. That's my reading of the text, not legal advice. Three items are flagged AI-generated and are skipped.

## The live library, 2026-11-12: 333 items

Read in Knox's Chrome with his say-so ("use chrome for live"), from the library page's own listing data: every title, type and format, and the description of each item named below. The library was 144 items when the map further down was made. It is 333 now: 61 added later on 10-30 that the first read missed, 49 between 11-03 and 11-08, and 79 on 11-12. Nothing here has been downloaded or opened. `~` marks an item with no Unreal format: it comes as FBX, OBJ, glTF or a Blender file and has to be imported by hand.

**Worth adding to the project, by what the game lacks:**

| The game lacks | Item | What the listing says | Catch |
|---|---|---|---|
| A truck, any vehicle | **City Sample Vehicles** (Epic) | 13 driveable vehicles: sedan, coupe, SUV, hatchback, sports car, pickup, semi, garbage truck, taxi, bus, delivery van | Present-day models in a 1990s war. The pickup, van and bus are the least wrong. Large |
| Gunshot recordings | **Modern Pistols SFX**, **50 Free Game Sounds Pack** | Layered pistol shots; 50 sounds including guns and explosions, with WAVs | Pistols, not rifles. Both were in the library on 10-30 and never added |
| A checkpoint that looks like one | **Railway Barrier Industrial Rigged Prop** ~, **Roadside Construction** | A boom barrier; 70 road signs, warning lights and construction pieces | The barrier needs importing by hand. Check the signs aren't American |
| Sandbags and wire | **Military Trenches Sheet Metal Corrugated 01** ~ (Megascans) | One piece of the Military Trenches set, whose listing names logs, sandbags, planks and barbed wire | Only the sheet metal is in the library. The sandbag and wire pieces are separate free Megascans items he hasn't claimed |
| Fences, skips, yard clutter | **Junkyard**, **Chain Link Fence** ~, **Dumpster** ~, **Rigged Cargo Container** ~, **Lowpoly Large Garbage Container** | Scrap, fencing, containers | Junkyard is Unreal format; the rest are by hand |
| Roofs and facades that aren't bare | **ventilation and roof components - 165 items** ~, **Electrical Boxes** ~, **Electric meter** ~, **External Classic Light** ~ and the wall lights | Roof plant, meter boxes, lamps | By hand. The listing for the 165 items says nothing but its title |
| A crowd that isn't ten people | **City Sample Crowds** (Epic) | Crowd characters adapted from MetaHumans: heads, bodies, and a wardrobe of tops, bottoms and shoes fitted to six body types, mixed by a Blueprint | The biggest lever on the list and the biggest job: a second character pipeline beside `/Game/Cast` |
| Clothes beyond one shirt and jeans | **Shirt's pack for Metahuman/UE5 skel**, **Shirt with rolled sleeves**, **CUSTOM T-SHIRT**, **Henley TShirt**, **Crew Neck T-Shirt** ~, **men's caro flannel shirt** ~, **Jeans Denim Jacket** ~, **Free Women's Pleats Skirt** ~ | Five shirts rigged to the MetaHuman skeleton; a shirt as a MetaHuman package; the rest loose meshes | The shirts pack fits two body shapes only (tall, normal width, male and female) |
| More faces | **Dean** preset | One more editable MetaHuman | |
| People standing and talking | **MoCap Online Free Animation Pack** | A sampler: idles, talking, basic movement, a death. Loops | On their own skeleton; their retargeter to Manny is included. This is the vendor `docs/ANIMS.md` shortlisted |
| Rifle movement | **Pistol and Rifle Locomotion Animations 1700** ~ | 1,700 clips with turns and pivots, on the UEFN mannequin | FBX only, with its own import guide ("do not add to project"). CAGED already has a UEFN-to-MetaHuman rig |
| A militia fighter's kit | **Middle Eastern Armed Fighter** ~, **soldier uniform** ~ | A full fighter character; a low-poly uniform with a tactical vest and pouches | Neither is on the MetaHuman skeleton. The vest might ride a body as a static part; the fighter pins the war to one region, which the setting avoids |
| Weapons | **MAC-10 (FREE)**, **Rifle Case Box** ~, **Weapon case** ~ | A submachine gun with a suppressor; cases | Period-correct, but the game has the AK already |
| A ruined city to copy from | **Postwar City - Exterior Scene** ~ | A Blender scene inspired by The Last of Us | Blender file only. Reference, or a slow conversion |
| Market stalls for Market Road | **Hollywood Movie Props VOL.3** | Dekogon props, Unreal format | Listing doesn't say what the props are |

**Skipped, flagged AI-generated** (same rule as below): Neighborhood Market Kit, Motifect Combat Motion Pack. **AI Game Developer** is a tool and wasn't opened.

**Not for this game, from the new 189:** the lamps, prison doors and stairs, panels, tools, trays, locks and bunks (CAGED's prison); Old West volumes 2 to 7 and the Saloon; cabins, foliage, the cow, Namaqualand; the automotive scenes; the FPV drone (wrong decade); the platformer bundle, the stats plugin, Advanced Locomotion System, Audio2Face, the sci-fi bull; Paragon's 5,300 hero-game clips; Free Animation Pack (Animaster: 15 medieval idles); swimsuit, underwear, school uniform and tie; the lab instruments; the syringe. The 20-odd Megascans surfaces repeat what `dressed_lib` already uses.

**Still not in the library at all:** a military helmet, rifle gunshots, a crowd's murmur, women's voices, clips for carrying or treating a casualty.

## On disk and unused, by what the game lacks today (2026-11-12)

Knox: "check my entire fab library and look for things we can import to this poroject". The live library at fab.com needs his Epic sign-in, which Spec can't do, so this pass is the disk: `ue\Content` here, CAGED's `ue\Content` (the source D33 already copies from), and the launcher's cache (22 listings, all MetaHuman clothes, grooms and presets already mapped below, plus Game Animation Sample and a stats plugin). Anything he added to the library after 10-30 and hasn't downloaded isn't in it. Names and counts are read from the files; no clip was watched and no sound was heard.

| The game lacks | On disk | Where | Catch |
|---|---|---|---|
| Hands up, pleading, kneeling, the wounded | Dramatic Death, all 11 takes, **already retargeted to the MetaHuman skeleton** | CAGED `Fab/Retargeted/DramaticDeath` | Long takes named by number; the take table below says which is which. Take 04 is standing fear, 08 opens on one knee, 06 pleads then drops. CC-BY credit line |
| Kneel | `kneel_down_and_dead_v1`, retargeted | CAGED `Fab/Retargeted/Shopee` | One clip: kneels, then dies. The kneel is the first part |
| Fleeing | `run_like_hell`, `sprinting_forward`, retargeted | CAGED `Fab/Retargeted/Shopee` | Replaces the jog the crowd flees on now |
| Dead and dying | `dying_2`, `lying_on_the_floor`, `stabbed`, `Downed_Idle_R`, retargeted | CAGED `Fab/Retargeted/Shopee`, `Animcast/FreeLib` | Unseen |
| Cower | `Crouch_Idle`, retargeted | CAGED `Fab/Retargeted/Animcast/FreeLib` | A crouch, not a flinch |
| Wounded walking | `Unarmed_Injured_Idle_01`, `Unarmed_Injured_Walk_F_Loop`, retargeted | CAGED `Fab/Retargeted/Animcast/SampleAnim` | This is the Gamma Studio pack D42 listed as left out: CAGED has it |
| The detention itself | `soldier_interrogate_someone`, retargeted | CAGED `Fab/Retargeted/Shopee` | Unseen; may be a two-person scene with one side missing |
| Footsteps | 224 sneaker-on-concrete steps, 13 hand, 9 body falls, with MetaSound presets | CAGED `Audio/Foley` (12 MB) | Epic's Game Animation Sample foley |
| Fire sound | 6 fire loops | CAGED `Vefects/Free_Fire/Shared/Audio` | Comes with the Perfect Fire effects D42 listed as left out |
| Explosions | 24 Starter Content sounds | here, `StarterContent/Audio` | Already in the project, unused |
| A checkpoint that looks like one | Roadblocks (5), a traffic barrier, a construction fence, pylons, a freight container, a dumpster, concrete pipes, cinder stacks, tarps | CAGED `Construction_VOL1` (596 MB) | Modern construction site; pick the plain ones |
| Barriers and war litter | Concrete barriers (3), anti-tank hedgehogs (2), barrels, gas tanks, garbage piles, hanging cloth and rope, bunks | CAGED `FreeWastelandProps_Meshingun` (3.0 GB) | Copy only the meshes used |
| War-damaged buildings | Unfinished Building: 381 assets | CAGED `Scene_UnfinishedBuilding` (3.1 GB) | D42 listed it as left out: CAGED has it. Could replace solid boxes with shells you can see into |
| A rifle that is one | `SM_KA47`, `SM_KA74U` | here, `FPS_Weapon_Bundle` | Static versions exist, so they can ride the hand like the stand-in does |
| Headgear | `SM_MilitaryHat` | here, `Military_Hat` | A hat, 21,700 tris. Still no helmet anywhere |
| Barrels, crates, cones | Industry Props 6, Traffic Sign Pack | here | Already in the project, unused |
| Blood on the ground | Blood Decals, Realistic Starter VFX (blood splat, surface hits) | here | Waits on the gore system |

**Still nowhere on disk:** a military helmet, a truck or any period vehicle, sandbags and barbed wire, gunshot recordings, a crowd's murmur, women's voices, carrying or dragging a body, treating a casualty.

## In the project so far (2026-10-31, 05:40)

All of it loaded in a commandlet (a sample of each type per folder), and the selftest and bench still pass. Nothing is used yet. No clip has been retargeted, no outfit has been tried on a preset, and nobody has watched a clip.

**Second batch, 2026-10-31 05:27 to 05:31:**

| Folder | What's in it | What that means |
|---|---|---|
| `DramaticDeath` | 11 takes of 5.5 to 37.3 s, 158 s in all, on the UE5 `SK_Mannequin`, named only by number (`SK_DramaticDeath_00` to `_10`) | They have to be watched to learn which take is which, then cut. Needs the CC-BY credit line |
| `Realistic_Starter_VFX_Pack_Vol2` | 56 Cascade particle systems, not Niagara: 1 blood (`P_Blood_Splat_Cone`), 11 surface hits (asphalt, brick, concrete, wood and others, none flesh), 8 destruction, 6 explosions including a molotov, 4 fire, 6 smoke, 8 sparks | Good for the street. The gore system still has to make its own blood |
| `FPS_Weapon_Bundle` | 16 rigged meshes for 7 weapons with alternate skins: AR4, **Ka47 (AK-type, 6,813 tris)**, KA74U, KA Val, SMG11 with and without stock, G67 grenade, M9 knife. Shell cases including 7.62x39, scopes, suppressors. No clips | Settles the AK. Nothing here replaces the soldiers' rifle until someone looks at it |
| `M1911` | Rigged pistol, 12,080 tris, plus an unrigged version | Too many tris for a figure at a distance |
| `Fab/MetaHuman/SurvivorOutfit` | `WI_OA_SurvivorOutfit`: T-shirt, coat, pants, boots | Has the wardrobe item `build_cast.py` needs. Ships one body shape (`Bof2`) where Epic's Boots ship four, so fit on our other bodies is unproven |
| `Fab/MetaHuman/PoormanOutfit` | `WI_PoormanOutfit`: clothes 20,450 tris, head cover 7,980 tris, shoes | Same as above |
| `MaleCharVocLITE` | 121 sounds. 24 suit the hurt or afraid: hit 4, death 4, injured 4, coughing 2, gasping 3, moaning 3, scared 4 | A start on screams, not a crowd of them. Male only |
| `FreeAnimsMixPack` | 10 clips on Manny. Useful: `AS_DyingFromWounds` 8.9 s, `AS_TakeOutGunShoot` 14.4 s, `AS_ReachingForward` 13 s. The rest are disco, fencing, swords and serving food | One more wounded clip. The `Manny_*_anim` and `Quinn_*_anim` files are pose helpers, not clips |
| `FreeAnimationsPack2` | 12 clips on Manny. Useful: `AS_TakeDown` 3.3 s, `AS_GraspLying` 1.5 s, `AS_TakesOutGun` 3 s, `AS_FightingIdle`. Also `AS_Crucifixion` 15.8 s, and eating, drinking, a bench conversation, rowing and a levitating fireball | Small but worth keeping |
| `RamsterZ_FreeAnims_Volume1` | 44 clips on the **UE4** skeleton, with both sides of each pair as separate `_Att` and `_Vic` clips: push and shove 1.3 s, standing hug, shaking hug, knife from behind, choke (start, loop, end), neck break, throw, kick, punch | The only paired clips we have. Needs the UE4 IK rig, like `AnimStarterPack` |
| `DynamicFalling` | 8 rolls of 1.2 s and 2 running rolls of 2 s, root motion, on Manny | Rolls only: no falls, despite the name |
| `Free_Crawl_Animation` | 10 clips on Manny: prone idle, start, loop, stop, stand to prone and back | Same set by name as the prone clips in `FreeAnimationLibrary` |
| `Insurgent_2` | Own skeleton, 33,203 tris as one figure, 6 locomotion clips. Parts: chest rig, backpack, pakol, scarf, tracksuit pants, long shirt, boots | Not low-poly. The pakol reads as one real region. Whether the chest rig can follow a MetaHuman is untested, and it's the nearest thing to the webbing we lack |
| `Modern_Insurgent_7` | Own skeleton, 40,373 tris as one figure, 6 locomotion clips. Parts: body armor, balaclava, beret, holster, military pants, sweater, shoes | Same test for the armor and holster |

**Dramatic Death, take by take.** Read from bone motion (head height, hands, pelvis travel, one stick figure per second), not watched on a body, so what each take means is my reading. No take has both hands above the head, so `hands_up` stays open. None really crawls: the most any of them ends up from its start is 79 cm.

| Take | Length | What happens | Use |
|---|---|---|---|
| `_00` | 8.1 s | Staggers with arms out, one knee at 4 s, on the back and still by 6 s | Death |
| `_01` | 6.5 s | Arms out, sways, collapses at 5 s, on the back by 6 s | Death |
| `_02` | 15.4 s | Hunched over the belly from 1 s, folds at 4 s, sinks at 7 s, sits propped on one arm 10-14 s, lies back at 15 s | Gut wound, slow |
| `_03` | 20.9 s | Jerks at 2 s with hands to the chest, one knee at 6 s holding the chest to 12 s, reaches out 13-17 s, collapses at 20 s | Chest wound, slow |
| `_04` | 13.6 s | Never falls: hunched, arms out front, shifting feet, ends 1 cm from its start | Standing fear or pleading. May loop |
| `_05` | 37.3 s | Hunched and holding the body 3-16 s, down at 17 s, half-lying propped on one arm 20-29 s, struggles up to the knees 30-35 s, collapses at 37 s | The long one: cut it into several |
| `_06` | 10.2 s | Stands with arms out for 6 s, arms fly wide at 7 s, drops at 8 s, on the back at 9 s | Pleading, then shot |
| `_07` | 5.5 s | Stands relaxed, hit at 2 s, on the back by 4 s | Fast death |
| `_08` | 7.5 s | On one knee with arms out for 4 s, rocks back at 5 s, crumples at 6 s | Kneeling and pleading, then shot. The first 4 s might serve as the `kneel` hold (head at 103-109 cm, manifest 120) |
| `_09` | 7.1 s | Stands relaxed to 2 s, hit at 3 s, on the back by 5 s | Fast death |
| `_10` | 26.8 s | Arms out to 6 s, hand to the chest at 7 s, one knee at 9 s, on hands and knees 14-21 s, down with one arm raised 22-26 s | Wounded on the ground |

By head height alone, `AS_DyingFromWounds` goes from standing to the ground in 8.9 s, `AS_TakeDown` ends standing, so it's the attacker's side, and `AS_GraspLying` is a 1.5 s hold on the ground.

`DramaticDeath`'s demo `ABP_Manny_PostProcess` logs 14 compile errors whenever its mesh loads, so a commandlet that touches it exits 1 even when its work succeeded. Don't load the packs' demo mannequins: retarget from the clips.

**First batch, 2026-10-30, 20:44 to 20:56:**

- **On the first list:** Blood Decals (`BloodDecals`: splatter, trail and pool-footprint sets), Military Hat (`Military_Hat`), Debris Large 01 E (`NeonGrid`, with an `_L` non-Nanite mesh).
- **Useful, from further down:** Modular Courtyard (`ModularCourtyard`: 104 meshes including concrete panels, arches, cornices, wires, dumpsters, 1.9 GB), Industry Props 6 (barrels, crates, carton garbage), Traffic Sign Pack (cones and drums for checkpoints), M5 VFX Vol 2 (110 Niagara fires, plus burning building, car and oil-tank meshes), Starter Content (explosion, collapse and fire sounds), Stylized Rocks, Horror Skins, Half T-Shirt Outfit, the Seo and Hannah presets, Auto Step Detection.
- **No use here, harmless unless opened:** Commercial Plane, Item Destruction FX (stylized), Ground Fire (2.5 GB for one volume texture).

**Intake closed (D42). Left out of "Get these first":** Tactical Soldier Outfit, Military Trench Sample, Free Animation Pack (Gamma Studio), Slice SkeletalMesh, Human Skeleton, Epic's Cargo Pants and both T Shirt sets, Cap, Buzzcut groom, AR70, Unfinished Building, Debris 14 A, Realistic Fire & Explosion Vol.1, Perfect Fire, MetaHuman Crowd Sample, 50 Free Game Sounds.

## Get these first

| Fills | Item | What it is | Watch for |
|---|---|---|---|
| Wounded and dying | **FREE Dramatic Death** (Darkania Works) | Mocap performances of 5.5-37 s: scared idle, pleading for life, shot, crawling wounded, gasping on the ground, slowly dying, multiple wounds. Long takes to cut into many clips | CC-BY: needs a credit line. On UE5 Manny |
| Blood | **Blood Decals, 3 free** (Weasel Whistle) | 4K arterial splatter, drips and a pool, generated from bloodstain physics | Personal tier |
| Blood, fire, smoke | **Realistic Starter VFX Pack Vol 2** (FX Cat UA) | 56 Cascade effects: one blood, surface hits, explosions, fire, molotov, smoke, sparks. Rated 4.7 from 149 reviews | Personal tier |
| Screams | **Male Character Vocalizations LITE** (Hove Audio) | Combat, emotional, health and physical voice sounds | Male voices only; 121 sounds |
| Limb loss | **Slice SkeletalMesh** (SHINGEUNSU) | Runtime plugin: cuts a skeletal mesh into two fully skinned meshes with sealed caps, each able to animate or ragdoll, callable from Blueprint | **Lists UE 5.6 only, and we're on 5.8.** It has to compile here. A MetaHuman is many meshes (body, face, each garment), so a cut means slicing each one. Test first |
| Exposed bone | **Human Skeleton** | Modular, rigged human skeleton | Added while I was reading; one-line listing seen. Possible stump and wound inserts |
| Militia | **Survivor Outfit for MetaHuman** (polycornStudio) | Parametric T-shirt, coat, pants and boots | Check it looks 1990 |
| Refugees | **Poor man Outfit** (NOETA) | Parametric full-body tattered clothes, desert-worn | Check the style isn't too historical |
| Soldiers | **Tactical Soldier Outfit for MetaHuman** (RMDavid) | Parametric outfit, UE 5.6+, 4K | Tags say modern and techno, so it may be too recent. Fallback below |
| Soldiers, fallback | Epic's **Cargo Pants**, **Tucked T Shirt Variants**, **T Shirt Variants**, **Boots** | Parametric garments that resize to any body | Period-neutral. We already use Epic's Boots |
| Headgear | **Military Hat** (DTry), **Cap** (Manuel Vargas) | Real meshes to replace my sphere. The hat is 21,700 tris, heavy for a hat. Cap is FBX only | Static, so they ride on the head bone. No military helmet in the library |
| Soldiers' hair | **FREE MetaHuman Groom: Buzzcut Skin Fade** | Strand groom | |
| Guns | **FPS Weapon Bundle** (Deadghost) | 7 rigged weapons, 4 attachments, alternate textures. Rated 4.7 from 511 reviews | The Ka47 is the AK-type. UE Marketplace licence. Built for first person |
| Guns | **AR70** (DzenGame), **M1911 FREE** (Xeradev) | A 1970s Italian rifle at 4K, and a pistol with a round | AR70 is static as far as the listing says |
| Sandbags, wire | **Military Trench Megascans Sample** (Quixel) | Sample project: sandbags, barbed wire, logs, planks, earthworks | Very large. Copy only what we use. Replaces my ellipsoid sandbags |
| War damage | **Unfinished Building** (Quixel) | 78 assets: skeletal frames, weathered walls, broken windows, debris. Scene file 5.4-5.6 | Rated 4.1 from 49 reviews |
| Rubble ground | **Debris Large 01 E**, **Debris 14 A** (Neon Grid) | 8K scanned debris surfaces, with LOD0 geometry as well as Nanite | Nanite stays off, so use LOD0 |
| Fire | **Realistic Fire & Explosion Vol.1 FREE** (DeepBlues), **Perfect Fire VFX** (Vefects) | 10 Niagara fire and explosion effects; fire systems with looping sound | |
| Crowd cost | **MetaHuman Crowd Sample** (Epic) | Thousands of distinct MetaHumans: collections, instances, scalability down to mobile | Study it before `StringerPuppetSync` goes MetaHuman. It could change the crowd's whole approach |
| Sound | **50 Free Game Sounds** (PlaceHolder Inc) | Guns, explosions, combat, environment, with WAVs | Small |
| Clips | **Free Animation Pack** (Gamma Studio) | 24 clips at 120 fps on UE5 Manny: male injured idle and walk, female rifle idle and aim-down-sights with walks, male walks | |
| Clips | **Free Animations Pack 2** (SoerGame), **Dynamic Falling & Rolling** (DZTFIX KATSU), **RamsterZ Vol 1** | NPC and shooter clips, list unseen; 8 dives and rolls; 44 clips with 10 paired | RamsterZ is mostly melee and silly gestures; check the paired ones for grabs |

## Worth a look later

- **Modular Courtyard 1.0** (Dan4eZ): 110 meshes for a residential courtyard, Russian-language listing, built for 4.27 and 5.1. Could suit a post-federation city.
- **Dusty Urban Alley Corner** (MICROBACKLOT): 8K scanned alley in 4 sections. Set up with Nanite, so check how it holds without it.
- **Modular Building Set** (PurePolygons): well-rated modular buildings, 4.7 from 275 reviews. **Modular Old Power Plant** (Nimikko): 65 abandoned industrial assets. **Warehouse**, **Derelict Corridor Sample**, **African Slate Quarry**, **Bazaar** (Quixel): environments. Bazaar's market stalls would read as a specific region.
- **Wasteland Props Free** (Meshingun), **Industry Props Pack 6**, **Construction Site Vol 1 and 2** (Dekogon), **Old Furniture Pack**, **Apartment Tech Props**: street and interior clutter.
- **KCISA T-34-85**, **KCISA M4A3E8 Sherman**: historical tanks. A T-34-85 could plausibly sit in an old federal army's reserves. **Military Radio** (DTry): a prop.
- **Modular Insurgent 2** and **Modern Insurgent 7** (Janxo3D), **Survivalist** (Slayver), **Quantum Modular Character**: soldiers on the UE4 or Epic skeleton, with chest rigs, scarves, balaclavas, a pakol. They won't fit a MetaHuman as they are, and the two now in the project are 33,000 and 40,000 tris, so they'd only save budget with their own LODs. Their weapons aren't included.
- **MetaHuman presets:** **Seo**, **Hannah**, **Mason**, and **Ultimate Metahuman Body**, for more faces and bodies. **Half T-Shirt Outfit**, **Hoodie**, **T Shirt Variants**, **Slim Jeans**, **Casual Sneakers**, **Flats**, **Hightops**, **Running Shoes**, **Basic Sweatpants**, **Sleeveless Shirt**, **MetaOutfits Casual**, **Tactical Boots**: civilian variety; check each for period. Grooms: **Medium Layered**, **Male 11**, **Parted Mustache**.
- **Horror Skins** (Weasel Whistle: sutured flesh, claw-ravaged, rotting skin) and **Organic Surface Material**: possible reference or layers for wounds.
- **Camouflage Texture Pack** (100+ patterns): for uniforms, picking something period. **Advanced Glass Material Pack**: dirty and cracked glass. **Fog Area**: local fog and shafts. **Free Anims Mix**: one death scene and one shooting clip among dance and capoeira. **Modern Pistols SFX**. **M5 VFX Vol2 Fire** and **Cinematic Ground Fire**: more fire; the second uses heavy volume textures. **Rock Environment Pack**, **Stylized Rocks**: rubble at a push. **Auto Step Detection**: an editor tool that finds footsteps in clips. **Handy Action Base**: a character-action plugin, more framework than we need. **First Person Rifle Animation**: 16 first-person clips on UE5 Manny with a rigged rifle, useful for the rifle if nothing else.

## Not for this game

- **GoreSystem Extra Nodes:** only works with the separate UE5 GoreSystems asset, which isn't in the library.
- **Flag Props Package:** 250+ flags, but real flags break the fictional setting. Could be retextured.
- **AI-generated, skipped:** Crowd Runner Army Men (a mobile runner game), HumanOkGeneratorMesh and Infinite Characters (AI character generators).
- **Wrong world:** Old West Vol 1 and Vol 6, Stylized NYC Street Props, Traffic Sign Pack (US signs), Rural Australia, Temperate Grass Library, Coastal Landscape, Commercial Long-Range Aircraft, Police car, Low Poly cars, Drivable Low Poly Cars, Offroad Truck Wheel, Military FREE Low Poly (stylized), Modular Post Apocalyptic Desert, Stylized Brick Materials, Horror Notes, Detective Office, Item Destruction FX (stylized), MetaRoad, Mudra Samples (anime), Whoosh SFX, IAF Pilot, Modern Female Character (low poly), Lens Camera Manager, Heat Haze, Racing Helmet, Nomad Wave Undercut, Broccoli Fade, MopTop.
- **Tools, samples or already in use:** ML Deformer Sample, Broadcast Sample, Fashion Starter Kit, Groom Starter Kit, Clothing Construction Presets, Conform Topology, MetaHuman Plugin (5.5 and earlier), Techwear Outfit, Free Male Body, Gym Equipment, Barbell, Sport Gym animations. Already here: Animation Starter Pack, Dead Bodies Poses, Free Animation Library (also holds the Free Crawl Animation's prone set), Shirt with pockets, Jeans, Pencil Mustache. In CAGED or the vault: Vehicle Variety Packs 1 and 2 (no wrecks, but bases for them).

## Still missing after all of this

Hands-up, kneeling, fleeing, cowering and body drag or carry clips, beyond Dramatic Death's scared idle and pleading; a military helmet; webbing and vests that fit a MetaHuman; wrecked period vehicles. Women's pain voices. With the intake closed (D42), also real sandbags and barbed wire, a way to cut a limb, exposed bone, and a male injured idle or walk.
