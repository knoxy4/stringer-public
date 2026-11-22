"""Builds one cast member: Epic's preset MetaHuman, its body set to a period-normal height and build, dressed for a role
(D70): /Game/Cast/Built/<Name>/BP_<Name>, where <Name> is the preset and the role, e.g. MateoArmy. The face and hair are the
preset's own. Merrick stays out of this: he's the player. One build per editor session, because a build leaks commit and
hangs on quit (tools/build_cast.ps1 runs the chain). Progress lines go to _scratch/cast/<Name>.txt.

    UnrealEditor.exe Stringer.uproject /Engine/Maps/Entry -ExecCmds="py .../build_cast.py Mateo:Army:168:medium"
"""
import os
import re
import sys
import time
import traceback
import unreal

EAL = unreal.EditorAssetLibrary
sub = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
CHARACTERS = "/Game/Cast/Characters"
BUILT = "/Game/Cast/Built"
COMMON = "/Game/CAGED/MetaHumans/Common"
WI = "/Game/Fab/MetaHuman/WI_"
# Garments that refit to any body. The plaid Shirt_04 is gone: it fits two body shapes and ballooned on the rest (D70).
OUTFITS = {
    "Army": (WI + "OA_Shirt_02", WI + "OA_Jeans", WI + "OA_Boots"),          # fatigue shirt and trousers, olive at spawn
    "Militia": (WI + "T-Shirt", WI + "OA_Jeans", WI + "OA_Boots"),
    "Civ": (WI + "AAA_Henley_Shirt", WI + "OA_Jeans", WI + "OA_Boots"),
    "CivShirt": (WI + "OA_Shirt_02", WI + "OA_Jeans", WI + "OA_Boots"),
    "CivTee": (WI + "Crew_Neck_T-Shirt", WI + "OA_Jeans", WI + "OA_Boots"),
    "Medic": (WI + "T-Shirt", WI + "OA_Jeans", WI + "OA_Boots"),
    "Press": (WI + "OA_Shirt_02", WI + "OA_Jeans", WI + "OA_Boots"),
}
FLATS = WI + "OA_Flats"     # civilian women: Epic's flats in place of the boots
# Garments whose built mesh comes out on the engine's grid material (the build drops their own), and what goes on instead.
# Shirt_02 ships as a plaid: it wears a plain copy of itself (plain_shirt), coloured at spawn.
OWN_MATERIAL = {WI + "OA_Shirt_02": "/Game/World/Dressed/MI_Shirt_02_Plain"}
PLAIN_FROM = "/Game/Fab/MetaHuman/Shirt_02/Materials/MI_Shirt_02"
# The tops, whose masters get loose_hem: each garment is fitted to the body alone, so the jeans' waist pokes through.
TOPS = ("/Game/Fab/MetaHuman/Shirt_02/Materials/MI_Shirt_02", "/Game/Fab/MetaHuman/T-Shirt/Materials/MI_T-Shirt",
        "/Game/Fab/MetaHuman/AAA_Henley_Shirt/Material/MI_Henley_Shirt_Parametric",
        "/Game/Fab/MetaHuman/Crew_Neck_T-Shirt/Material/MI_Fabric_valvet_01")
# Girths in cm by build, (chest, waist, hip): a 1980 Central American street, not a gym (D70).
BUILDS = {
    "m": {"slim": (90, 76, 92), "medium": (96, 82, 96), "stocky": (102, 90, 100)},
    "f": {"slim": (84, 68, 92), "medium": (88, 72, 96), "full": (94, 80, 102)},
}
# One argument, preset:role:height_cm:build, or "fixup" to redo the material fixes on every build without rebuilding.
# ExecCmds hands the rest of its line over as one quoted word, so split it here.
SPEC = " ".join(sys.argv[1:]).strip("'\" ").replace(" ", ":")
FIXUP = SPEC == "fixup"
preset, role, height_cm, build_name = ("fixup", "Civ", "0", "medium") if FIXUP else SPEC.split(":")
height_cm = float(height_cm)
NAME = "fixup" if FIXUP else re.sub("[^A-Za-z0-9]", "", preset) + role      # Sook-ja -> SookjaCivShirt
OUTFIT = OUTFITS.get(role)
# Builds whose preset hair has no cards for part or all of it: the scenes draw hair as cards, so those heads came out bald
# (D72). Each wears a wardrobe hairstyle with cards for every group instead.
HAIR_ITEMS = "/MetaHumanCharacter/Optional/Grooms/Bindings/Hair/WI_"
HAIR_FOR = {
    "SunitaCivShirt": "Hair_L_StraightBangs",    # Hair_S_LowPonytail: no cards on the top of the head
    "EttaCivShirt": "Hair_S_AfroFade",           # Hair_S_CoilBuzzCut: no cards
    "SookjaCivShirt": "Hair_S_BobLayered",       # Hair_S_BuzzCut: no cards
    "IsaiahCivTee": "Hair_S_CurlyFade",          # Hair_S_360Waves: no cards
    "DominicArmy": "Hair_S_BrushCut",            # Hair_S_PulledBack: no cards on the top
    "MikelMilitia": "Hair_S_CurlyFade",          # Hair_S_CoilBuzzCut: no cards
    "OrlandoMilitia": "Hair_S_Casual",           # Hair_S_SweptUp: no cards on the top
}
HAIR = HAIR_FOR.get(NAME)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "_scratch", "cast", NAME + ".txt")
os.makedirs(os.path.dirname(OUT), exist_ok=True)


def log(msg):
    print("STRINGER cast:", msg)
    with open(OUT, "a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%H:%M:%S')} {msg}\n")


def safe(fn, *a, **k):
    # UE Python raises on any error logged during a call, even unrelated ControlRig noise
    try:
        return fn(*a, **k)
    except Exception as e:
        log(f"WARN {fn.__name__} {str(e).splitlines()[0][:200]}")


def dress(ch):
    col = ch.internal_collection
    inst = col.default_instance
    keys = [col.try_add_item_from_wardrobe_item("Outfits", unreal.load_asset(p)) for p in outfit_for(ch)]
    inst.set_single_slot_selection("Outfits", keys[0])
    for k in keys[1:]:
        sel = unreal.MetaHumanPipelineSlotSelection()
        sel.set_editor_property("slot_name", "Outfits")
        sel.set_editor_property("selected_item", k)
        if not inst.try_add_slot_selection(sel):
            raise RuntimeError("could not select a garment")
    if HAIR:
        item = unreal.load_asset(HAIR_ITEMS + HAIR)
        if item is None:
            raise RuntimeError("no hair wardrobe item " + HAIR_ITEMS + HAIR)
        key = col.try_add_item_from_wardrobe_item("Hair", item)
        inst.set_single_slot_selection("Hair", key)
        log(f"hair {HAIR} slots={[str(n) for n in col.get_slot_names()]}")


def shape(ch):
    """Height and girths as active constraints; everything else follows the preset. The fit runs on set, the commit saves it."""
    cons = sub.get_body_constraints(ch)
    global FEMALE
    FEMALE = next(c for c in cons if c.name == "Masculine/Feminine").target_measurement > 0
    sex = "f" if FEMALE else "m"
    want = dict(zip(("Chest", "Waist", "Hip"), BUILDS[sex][build_name]), Height=height_cm)
    edited = []
    for c in cons:     # each element is a copy: change it and pass the copies back
        n = str(c.name)     # an unreal.Name: equal to a str, but it doesn't hash like one
        c.set_editor_property("is_active", n in want)
        if n in want:
            c.set_editor_property("target_measurement", max(c.min_measurement, min(c.max_measurement, want[n])))
        edited.append(c)
    sub.set_body_constraints(ch, edited)
    sub.commit_body_state(ch)
    got = {str(c.name): round(c.target_measurement, 1) for c in sub.get_body_constraints(ch) if str(c.name) in want}
    log(f"body {sex} {build_name} want={want} got={got}")


FEMALE = None      # read off the preset before shape() moves it: a refit can push a lean man's dial past 0


def outfit_for(ch):
    female = FEMALE
    return tuple(FLATS if female and role.startswith("Civ") and p.endswith("OA_Boots") else p for p in OUTFIT)


def plain_shirt():
    """MI_Shirt_02_Plain: the work shirt with every base-colour texture flat white and its panel colours white, so the
    colour set at spawn is the shirt's colour. It keeps its normals, so the cloth keeps its weave and folds."""
    import dressed_lib
    MEL = unreal.MaterialEditingLibrary
    src = unreal.load_asset(PLAIN_FROM)
    base = src.get_base_material()
    path = OWN_MATERIAL[WI + "OA_Shirt_02"]
    d, n = path.rsplit("/", 1)
    mi = EAL.load_asset(path) if EAL.does_asset_exist(path) else unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        n, d, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, src)
    white = dressed_lib.flat_texture("T_Cloth_White", dressed_lib.CLOTH["White"])
    for p in MEL.get_texture_parameter_names(base):
        t = MEL.get_material_default_texture_parameter_value(base, p)
        if t and "BaseColor" in t.get_name():
            MEL.set_material_instance_texture_parameter_value(mi, p, white)
            log(f"plain shirt: {p} ({t.get_name()}) -> white")
    for p in MEL.get_vector_parameter_names(base):
        if str(p).startswith("Color_"):
            MEL.set_material_instance_vector_parameter_value(mi, p, unreal.LinearColor(1, 1, 1, 1))
    EAL.save_loaded_asset(mi)


def tops_usage(m):
    """Every use a built garment puts its material to. A use the material lacks renders the engine's grid instead."""
    U = unreal.MaterialUsage
    for u in (U.MATUSAGE_SKELETAL_MESH, U.MATUSAGE_MORPH_TARGETS, U.MATUSAGE_CLOTHING, U.MATUSAGE_NANITE):
        unreal.MaterialEditingLibrary.set_base_material_usage(m, u, True)
    log(f"usage {m.get_name()}: skel={m.get_editor_property('used_with_skeletal_mesh')} morph={m.get_editor_property('used_with_morph_targets')}")


def reseat(name, outfit):
    """Puts a garment's material on where the build left the grid on it."""
    own = [OWN_MATERIAL[p] for p in outfit if p in OWN_MATERIAL]
    if not own:
        return
    mi = unreal.load_asset(own[0])
    for p in EAL.list_assets(f"{BUILT}/{name}/Clothing", recursive=True):
        mesh = unreal.load_asset(p)
        if not isinstance(mesh, unreal.SkeletalMesh):
            continue
        mats = mesh.get_editor_property("materials")
        if not any(m.material_interface and m.material_interface.get_name() in ("WorldGridMaterial", PLAIN_FROM.rsplit("/", 1)[1]) for m in mats):
            continue
        edited = []
        for m in mats:      # each element is a copy, as with the body constraints: change it and pass the copies back
            m.set_editor_property("material_interface", mi)
            edited.append(m)
        mesh.set_editor_property("materials", edited)
        EAL.save_loaded_asset(mesh, only_if_is_dirty=False)
        now = sorted({m.material_interface.get_name() for m in mesh.get_editor_property("materials") if m.material_interface})
        log(f"reseated {name}/{mesh.get_name()}: {now}")


def fixup():
    """The material fixes on every build there is, by the role its name ends in."""
    roles = sorted(OUTFITS, key=len, reverse=True)      # CivShirt before Civ
    for name in sorted({str(p).split("/")[4] for p in EAL.list_assets(BUILT, recursive=True)}):
        r = next((r for r in roles if name.endswith(r)), None)
        if r:
            reseat(name, OUTFITS[r])


def build():
    t0 = time.time()
    dst = f"{CHARACTERS}/{NAME}"
    # A rebuild over a built character keeps stale parts, so an earlier build goes first: the character and its output.
    if EAL.does_asset_exist(dst):
        if not EAL.delete_asset(dst):
            raise RuntimeError("could not delete " + dst)
        log("deleted the earlier " + dst)
    if EAL.does_directory_exist(f"{BUILT}/{NAME}") and not EAL.delete_directory(f"{BUILT}/{NAME}"):
        raise RuntimeError(f"could not delete {BUILT}/{NAME}")
    ch = EAL.duplicate_asset(f"/MetaHumanCharacter/Optional/Presets/{preset}", dst)
    safe(EAL.save_asset, dst)
    if not sub.try_add_object_to_edit(ch):
        raise RuntimeError("cannot edit " + dst)
    try:
        shape(ch)       # before the rig: the face's joints are fitted to the body as it is then
        rig = unreal.MetaHumanCharacterAutoRiggingRequestParams()
        rig.blocking, rig.report_progress, rig.rig_type = True, False, unreal.MetaHumanRigType.JOINTS_ONLY
        sub.request_auto_rigging(ch, rig)
        log(f"rigged {time.time() - t0:.0f}s")
        tex = unreal.MetaHumanCharacterTextureRequestParams()
        tex.blocking, tex.report_progress = True, False
        sub.request_texture_sources(ch, tex)
        log(f"textures {time.time() - t0:.0f}s high_res={ch.has_high_resolution_textures}")
        dress(ch)
        safe(sub.assemble_for_preview, ch)
        safe(EAL.save_asset, dst)
        bp = unreal.MetaHumanCharacterEditorBuildParameters()
        bp.pipeline_type = unreal.MetaHumanDefaultPipelineType.OPTIMIZED
        bp.pipeline_quality = unreal.MetaHumanQualityLevel.HIGH     # keeps groom strands and the full face LOD0
        bp.absolute_build_path = BUILT
        bp.common_folder_path = COMMON
        bp.enable_wardrobe_item_validation = False
        safe(sub.build_meta_human, character=ch, params=bp)
    finally:
        if sub.is_object_added_for_editing(ch):
            sub.remove_object_to_edit(ch)
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(False, True)
    reseat(NAME, OUTFIT)
    made = EAL.does_asset_exist(f"{BUILT}/{NAME}/BP_{NAME}")
    clothing = [str(p).rsplit(".", 1)[-1] for p in EAL.list_assets(f"{BUILT}/{NAME}/Clothing", recursive=True)]
    log(f"{'BUILT' if made else 'FAIL no blueprint'} {NAME} {time.time() - t0:.0f}s clothing={clothing}")


try:
    if OUTFIT is None:
        raise RuntimeError(f"no outfit for role {role}: one of {sorted(OUTFITS)}")
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import dressed_lib
    dressed_lib.cloth_colours()
    plain_shirt()
    for t in TOPS:
        base = unreal.load_asset(t).get_base_material()
        tops_usage(base)
        dressed_lib.loose_hem(base)
    fixup() if FIXUP else build()
except Exception:
    log("FAIL " + traceback.format_exc().replace("\n", " | ")[-800:])
log("DONE")
unreal.SystemLibrary.quit_editor()
