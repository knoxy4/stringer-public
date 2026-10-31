# Knox's Fab library, mapped to STRINGER

2026-10-30, D41. Read from each listing's description, tags and flags in Knox's library at fab.com: 140 of the 144 items showing at the time (he was still adding). **Nothing is downloaded or opened yet**, so every line below is what the seller says, not what I've seen. Engine versions were checked only for Slice SkeletalMesh.

**Terms, from fab.com/eula.** Most items offer a free Personal tier, open while you've made under $100,000 in the last 12 months in the digital content industry. "NoAI" means no use in datasets for generative AI, in developing it, or as training input. The EULA says tools that only arrange existing content without creating new content aren't generative AI programs, so my reading is that importing, retargeting and placing these is fine, and that sending frames to the grader isn't training. That's my reading of the text, not legal advice. Three items are flagged AI-generated and are skipped.

## In the project so far (2026-10-30, 21:30)

All of it loaded in a commandlet (a sample of each type per folder), and the selftest and bench still pass. Nothing is used yet.

- **On the first list:** Blood Decals (`BloodDecals`: splatter, trail and pool-footprint sets), Military Hat (`Military_Hat`), Debris Large 01 E (`NeonGrid`, with an `_L` non-Nanite mesh).
- **Useful, from further down:** Modular Courtyard (`ModularCourtyard`: 104 meshes including concrete panels, arches, cornices, wires, dumpsters, 1.9 GB), Industry Props 6 (barrels, crates, carton garbage), Traffic Sign Pack (cones and drums for checkpoints), M5 VFX Vol 2 (110 Niagara fires, plus burning building, car and oil-tank meshes), Starter Content (explosion, collapse and fire sounds), Stylized Rocks, Horror Skins, Half T-Shirt Outfit, the Seo and Hannah presets, Auto Step Detection.
- **No use here, harmless unless opened:** Commercial Plane, Item Destruction FX (stylized), Ground Fire (2.5 GB for one volume texture).

The rest of the first list isn't in yet, including Dramatic Death, the outfits, the guns, the trench sample and Slice SkeletalMesh.

## Get these first

| Fills | Item | What it is | Watch for |
|---|---|---|---|
| Wounded and dying | **FREE Dramatic Death** (Darkania Works) | Mocap performances of 8-45 s: scared idle, pleading for life, shot, crawling wounded, gasping on the ground, slowly dying, multiple wounds. Long takes to cut into many clips | CC-BY: needs a credit line. Skeleton not stated |
| Blood | **Blood Decals, 3 free** (Weasel Whistle) | 4K arterial splatter, drips and a pool, generated from bloodstain physics | Personal tier |
| Blood, fire, smoke | **Realistic Starter VFX Pack Vol 2** (FX Cat UA) | 56 Niagara effects: blood, hits, explosions, fire, molotov, smoke, sparks. Rated 4.7 from 149 reviews | Personal tier |
| Screams | **Male Character Vocalizations LITE** (Hove Audio) | Combat, emotional, health and physical voice sounds | Male voices only; the set's length isn't stated |
| Limb loss | **Slice SkeletalMesh** (SHINGEUNSU) | Runtime plugin: cuts a skeletal mesh into two fully skinned meshes with sealed caps, each able to animate or ragdoll, callable from Blueprint | **Lists UE 5.6 only, and we're on 5.8.** It has to compile here. A MetaHuman is many meshes (body, face, each garment), so a cut means slicing each one. Test first |
| Exposed bone | **Human Skeleton** | Modular, rigged human skeleton | Added while I was reading; one-line listing seen. Possible stump and wound inserts |
| Militia | **Survivor Outfit for MetaHuman** (polycornStudio) | Parametric T-shirt, coat, pants and boots | Check it looks 1990 |
| Refugees | **Poor man Outfit** (NOETA) | Parametric full-body tattered clothes, desert-worn | Check the style isn't too historical |
| Soldiers | **Tactical Soldier Outfit for MetaHuman** (RMDavid) | Parametric outfit, UE 5.6+, 4K | Tags say modern and techno, so it may be too recent. Fallback below |
| Soldiers, fallback | Epic's **Cargo Pants**, **Tucked T Shirt Variants**, **T Shirt Variants**, **Boots** | Parametric garments that resize to any body | Period-neutral. We already use Epic's Boots |
| Headgear | **Military Hat** (DTry), **Cap** (Manuel Vargas) | Real meshes to replace my sphere. The hat is 21,700 tris, heavy for a hat. Cap is FBX only | Static, so they ride on the head bone. No military helmet in the library |
| Soldiers' hair | **FREE MetaHuman Groom: Buzzcut Skin Fade** | Strand groom | |
| Guns | **FPS Weapon Bundle** (Deadghost) | 7 rigged weapons, 4 attachments, alternate textures. Rated 4.7 from 511 reviews | **The listing doesn't name the guns**, so check for an AK-type after download. UE Marketplace licence. Built for first person |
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
- **Modular Insurgent 2** and **Modern Insurgent 7** (Janxo3D), **Survivalist** (Slayver), **Quantum Modular Character**: low-poly soldiers on the UE4 or Epic skeleton, with chest rigs, scarves, balaclavas, a pakol. They won't fit a MetaHuman, but far-off figures could use them to save budget. Their weapons aren't included.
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

Hands-up, kneeling, fleeing, cowering and body drag or carry clips, beyond Dramatic Death's scared idle and pleading; a military helmet; webbing and vests that fit a MetaHuman; wrecked period vehicles; a confirmed AK. Women's pain voices.
