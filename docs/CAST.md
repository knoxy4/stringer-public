# The cast (D70)

Who plays each side, what they wear and how they're built. `tools\run_stringer.ps1 -Mode cast -Only <specs>` builds them
(`ue/Scripts/build_cast.py`, one editor session each, about 5 min). `StringerPuppetSync` picks from these pools by agent id,
so the same agent is the same person every day. No face plays two sides.

A spec is `preset:role:height_cm:build`. The build lands at `/Game/Cast/Built/<preset><role>`. Height and the girths of the
build (chest, waist, hip) are set as active body constraints before rigging; everything else is the preset's own. Builds:
men slim 90/76/92, medium 96/82/96, stocky 102/90/100; women slim 84/68/92, medium 88/72/96, full 94/80/102 (cm).

Heights follow a Central American street around 1980, not Epic's presets (whose men run 180 to 194 cm): men 160 to 175,
women 148 to 162. Faces were cast by skin tone from the presets' own face textures: mostly mestizo browns, a few darker
for the Atlantic coast, and the palest preset is the foreign photographer.

## Outfits

Every garment refits to the body it's built on. The plaid Shirt_04 is gone: it ships two body shapes and ballooned on the rest.

| Role | Garments | Colour at spawn |
|---|---|---|
| Army | Shirt_02 (rolled sleeves), Jeans, Boots | olive top and trousers; field cap, AK |
| Militia | T-Shirt, Jeans, Boots | drab top (olive, drab, black, khaki, grey); olive, drab or blue trousers; AK |
| Civ | Henley, Jeans, Boots | civilian palette below |
| CivShirt | Shirt_02, Jeans, Boots | civilian palette |
| CivTee | Crew neck T-shirt, Jeans, Boots | civilian palette |
| Medic | T-Shirt, Jeans, Boots | white top, olive trousers |
| Press | Shirt_02, Jeans, Boots | as built |

Civilian tops: white, cream, pale blue, faded red, brown, grey, mustard, rust, sage. Civilian trousers: blue jeans as built,
khaki, brown, grey, black. Colours are flat textures (`dressed_lib.CLOTH`) set as each garment's own base colour, so the
cloth keeps its weave, folds and normals. The henley takes its colour as a parameter over its own weave instead. The work shirt (Shirt_02) ships as a plaid, and the build leaves the engine grid on it; `build_cast.py` puts a plain copy of it on (`/Game/World/Dressed/MI_Shirt_02_Plain`, base colour flat white) after each build, and `build_cast.py fixup` redoes that on every build without rebuilding. Every top's master gets `dressed_lib.loose_hem`, so the jeans' waist stays under the hem.

## Specs

| Pool | Specs |
|---|---|
| Army | `Mateo:Army:168:slim`, `Trey:Army:171:medium`, `Dominic:Army:166:medium` |
| Militia | `Jorge:Militia:169:medium`, `Orlando:Militia:174:slim`, `Mikel:Militia:172:slim` |
| Crowd, men | `Lorenzo:Civ:165:slim`, `Kelvin:CivShirt:170:medium`, `Walter:CivShirt:163:medium`, `Isaiah:CivTee:172:stocky`, `Bo:Civ:167:stocky` |
| Crowd, women | `Etta:CivShirt:158:medium`, `Lani:CivTee:152:full`, `Sunita:CivShirt:156:slim`, `Tuya:CivTee:150:medium`, `Ada:CivShirt:160:medium`, `Sook-ja:CivShirt:149:slim` |
| Medics | `Omari:Medic:173:medium`, `Celeste:Medic:162:slim` |
| Press (the photographer's shadow) | `Victor:Press:178:medium` |

## Animations (D75)
Idles, walks and runs come from Epic's Game Animation Sample, retargeted by `ue/Scripts/retarget_mh_anims.py` (GASP block) with `RTG_UEFN_to_Metahuman_nrw` into `/Game/Anims/MH/MH_M_*`. `StringerPuppetSync::PoolFor` lists the clips for each sim anim; `ClipFor` picks one per person id and `StartFor` offsets where a loop starts. To add clips: copy them from the vault cache into `/Game/Characters/UEFN_Mannequin/Animations/...`, add them to `GASP_CLIPS`, run the retarget as an editor job, then add the `MH_M_` names to `PoolFor`.

## Hair (D72)
Scenes draw hair as groom cards (`AStringerLookWalker`), so a hairstyle needs cards for every one of its groups. Some of Epic's don't (low ponytail, pulled back, swept up, the buzz cuts, 360 waves): a build with one goes in `HAIR_FOR` in `build_cast.py` with a replacement from `/MetaHumanCharacter/Optional/Grooms/Bindings/Hair/WI_*`.

## Hair on the head (D73)
D72's card theory was wrong: captures draw strands, not cards. Puppet grooms drop their binding and ride the face's `head` bone rigidly, offset by the inverse of that bone's reference-pose transform, because the bodies are shorter than the presets the grooms were bound to. A new cast member needs nothing extra, unless its preset wears one of Epic's buzz cuts: those draw nothing on these heads, so list the build in `HAIR_FOR` with a short cut (D76).
