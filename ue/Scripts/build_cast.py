"""Builds Epic's preset MetaHumans in the premade shirt, jeans and boots (D34): /Game/Cast/Built/<Preset>/BP_<Preset>. The faces and
hair are the presets' own. Merrick stays out of this: he's the player. One build per editor session, because a build leaks
commit and hangs on quit (tools/build_cast.ps1 runs the chain). Progress lines go to _scratch/cast/<Preset>.txt.

    UnrealEditor.exe Stringer.uproject /Engine/Maps/Entry -ExecCmds="py .../build_cast.py Bruce"
"""
import os
import sys
import time
import traceback
import unreal

EAL = unreal.EditorAssetLibrary
sub = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
CHARACTERS = "/Game/Cast/Characters"
BUILT = "/Game/Cast/Built"
COMMON = "/Game/CAGED/MetaHumans/Common"
OUTFIT = ("/Game/Fab/MetaHuman/WI_OA_Shirt_04", "/Game/Fab/MetaHuman/WI_OA_Jeans", "/Game/Fab/MetaHuman/WI_OA_Boots")
preset = sys.argv[1]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "_scratch", "cast", preset + ".txt")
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
    keys = [col.try_add_item_from_wardrobe_item("Outfits", unreal.load_asset(p)) for p in OUTFIT]
    inst.set_single_slot_selection("Outfits", keys[0])
    for k in keys[1:]:
        sel = unreal.MetaHumanPipelineSlotSelection()
        sel.set_editor_property("slot_name", "Outfits")
        sel.set_editor_property("selected_item", k)
        if not inst.try_add_slot_selection(sel):
            raise RuntimeError("could not select a garment")


def build():
    t0 = time.time()
    dst = f"{CHARACTERS}/{preset}"
    if EAL.does_asset_exist(dst):
        raise RuntimeError(dst + " exists: delete it first, a rebuild over a built character keeps stale parts")
    ch = EAL.duplicate_asset(f"/MetaHumanCharacter/Optional/Presets/{preset}", dst)
    safe(EAL.save_asset, dst)
    if not sub.try_add_object_to_edit(ch):
        raise RuntimeError("cannot edit " + dst)
    try:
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
    made = EAL.does_asset_exist(f"{BUILT}/{preset}/BP_{preset}")
    clothing = [str(p).rsplit(".", 1)[-1] for p in EAL.list_assets(f"{BUILT}/{preset}/Clothing", recursive=True)]
    log(f"{'BUILT' if made else 'FAIL no blueprint'} {preset} {time.time() - t0:.0f}s clothing={clothing}")


try:
    build()
except Exception:
    log("FAIL " + traceback.format_exc().replace("\n", " | ")[-800:])
log("DONE")
unreal.SystemLibrary.quit_editor()
