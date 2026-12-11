# Content packs the build needs

`ue/Content` isn't in this repo: almost all of it is third-party content that can't be redistributed. To build the game you have to get these packs yourself, from Fab, the Epic launcher or the engine, and put them at the paths below. The folder in the first column is where the code and the build scripts look (`/Game/X` = `ue/Content/X`).

This list comes from every content path that `ue/Source`, `ue/Scripts`, `data` and `tools` load. It hasn't been checked against a clean machine. Where the docs don't give a pack's store name, the name column says so.

## Engine, Epic and MetaHuman

| Folder | Pack | Used for |
|---|---|---|
| `StarterContent` | UE Starter Content (engine) | brick colour and normal under peeled render |
| `Characters/Mannequins` | UE5 mannequin and its rifle clips (`MF_Rifle_*`); which template or sample they came from isn't recorded | rifle idle, walk and jog, retargeted to the cast |
| `Weapons/Rifle` | First Person template (engine) | rifle for the old greybox street |
| `Characters/UEFN_Mannequin` | Epic's **Game Animation Sample** (5.8) | the cast's mocap idles, walks and runs, retargeted to MetaHumans |
| `MetaHumans/Common`, `CAGED/MetaHumans/Common` | MetaHuman common assets (MetaHuman plugin / Creator) | the cast's bodies, rigs and the UEFN-to-MetaHuman retargeter |
| `Cast/Built` | Epic's **MetaHuman presets** | the 20-person cast, rebuilt by `tools/run_stringer.ps1 -Mode cast` (specs in `docs/CAST.md`) |
| `Fab/MetaHuman/Shirt_02`, `T-Shirt`, `Crew_Neck_T-Shirt`, `AAA_Henley_Shirt`, `Jeans`, Epic's Boots and Flats | MetaHuman refitting clothes from Fab (listings in `docs/FAB_LIBRARY.md`) | the cast's outfits |
| `VehicleVarietyPack` | Epic's **Vehicle Variety Pack** | the wrecks and the sim's box truck |

## Environment (Fab and Megascans)

| Folder | Pack | Used for |
|---|---|---|
| `Fab/Megascans/3D/Concrete_Brick_*` | Megascans Concrete Brick | rubble and wall pieces |
| `Fab/Megascans/3D/Electrical_Boxes_*` | Megascans **Electrical Boxes** | meter boxes on the fronts |
| `Fab/Megascans/3D/Military_Trenches_Sheet_Metal_Corrugated_01_*` | Megascans **Military Trenches Sheet Metal Corrugated 01** | corrugated sheets in the debris and the lane |
| `Fab/Megascans/Surfaces/*` | Megascans surfaces: **Rough Concrete Wall**, **Painted Concrete Wall**, **Concrete Block Wall**, **Cinder Blocks Wall**, **Old Concrete**, **Dirty Concrete Floor**, **Cracked Asphalt**, **Gravel Ground**, **Dirt Ground**, **Rusty Painted Metal Sheet** | the block's walls, roads and ground, displaced (`ue/Scripts/dressed_lib.py`) |
| `Fab/Megascans/Plants/*` | Megascans **Dry Grass**, **Dead Shrubs** | weeds at the walls and in the yards |
| `Scene_UnfinishedBuilding` | **Unfinished Building** scene (Megascans) | 3D debris and the leak and grime decals |
| `ModularCourtyard` | **Modular Courtyard** | yard props; its old-brick height map |
| `IndustryPropsPack6` | Industry Props Pack 6 (store name not confirmed) | barrels and industrial props |
| `TrafficSignPackVOL1` | Traffic Sign Pack Vol. 1 (store name not confirmed) | drums and road signs |
| `Construction_VOL1` | Construction Vol. 1 (store name not confirmed) | the checkpoint's roadblocks, barrier, cones, pallets |
| `FreeWastelandProps_Meshingun` | **Free Wasteland Props** by Meshingun | street junk |
| `Fab/Rigged_Cargo_Container_Red_PBR` | **Rigged Cargo Container** | the container in the lane |
| `M5VFXVOL2` | M5 VFX Vol. 2 (store name not confirmed) | brazier and firewood |
| `Realistic_Starter_VFX_Pack_Vol2` | **Realistic Starter VFX Pack Vol 2** | fire and smoke |

## Characters' kit and animation

| Folder | Pack | Used for |
|---|---|---|
| `FPS_Weapon_Bundle` | **FPS Weapon Bundle** | the AK-type rifle (`Ka47`) the army and militia carry |
| `Military_Hat` | **Military Hat** | the army's field cap |
| `AnimStarterPack` | **Animation Starter Pack** | the hip-carry rifle idle |
| `Anims/MH` | made from the packs above by `ue/Scripts/retarget_mh_anims.py` | the cast's clips, MetaHuman skeleton |
| `Fab/Retargeted/DramaticDeath` | **Dramatic Death**, retargeted to the MetaHuman skeleton | falls |
| `Fab/Retargeted/Animcast/FreeLib` | a free animation library from Animcast (store name not confirmed), retargeted | crouch and cower |
| `CAGED/Act/Anims`, `CAGED/Act/Rig` | clips and rigs retargeted in the author's other project; no public source | walk clip for the cast test and old greybox street only |

## Sound

| Folder | Pack | Used for |
|---|---|---|
| `MW_Pistol_SK` | **Modern Pistols SFX** | gunfire, pitched down |
| `Free_Sounds_Pack` | **50 Free Game Sounds Pack** | the wind loop |
| `MaleCharVocLITE` | Male Character Vocalizations LITE (store name not confirmed) | cries when the shooting starts |
| `Audio/Foley` | foley set from the author's other project (source pack not recorded) | footsteps |

## Built by the project's own scripts

`World` (the block, its materials and the dressed props: `ue/Scripts/build_block01.py`, `dressed_lib.py`), `Cast` (`build_cast.py`), `Anims/MH` (`retarget_mh_anims.py`), and the Lens materials. These need the packs above, then the scripts recreate them.

Many free Fab items have a Personal tier for creators earning under $100,000 a year, and some carry NoAI terms. Check each listing's license before you ship anything built from it.
