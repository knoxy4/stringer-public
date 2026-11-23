"""The mannequin's rifle, jog and rifle-walk clips retargeted onto the MetaHuman skeleton, with CAGED's retargeter (RTG_ActMannyToMH).
Writes /Game/Anims/MH/MH_<clip>. Walk and idle already exist under /Game/CAGED/Act/Anims.

    UnrealEditor-Cmd.exe Stringer.uproject -run=pythonscript -script=".../retarget_mh_anims.py" -unattended -nullrhi
"""
import unreal

EAL = unreal.EditorAssetLibrary
OUT = "/Game/Anims/MH"
SOURCES = [
    "/Game/Characters/Mannequins/Anims/Rifle/MF_Rifle_Idle_ADS",
    "/Game/Characters/Mannequins/Anims/Rifle/Walk/MF_Rifle_Walk_Fwd",
    "/Game/Characters/Mannequins/Anims/Rifle/Jog/MF_Rifle_Jog_Fwd",
    "/Game/Characters/Mannequins/Anims/Unarmed/Jog/MF_Unarmed_Jog_Fwd",
    "/Game/Characters/Mannequins/Anims/Death/MM_Death_Front_01",
]

if not EAL.does_directory_exist(OUT):
    EAL.make_directory(OUT)
inp = unreal.IKRetargetBatchOperationInputs()
inp.set_editor_property("assets_to_retarget", [EAL.find_asset_data(p) for p in SOURCES])
inp.set_editor_property("source_mesh", unreal.load_asset("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"))
inp.set_editor_property("target_mesh", unreal.load_asset("/Game/CAGED/MetaHumans/Built/Merrick/Body/SKM_Merrick_BodyMesh"))
inp.set_editor_property("ik_retarget_asset", unreal.load_asset("/Game/CAGED/Act/Rig/RTG_ActMannyToMH"))
inp.set_editor_property("prefix", "MH_")
inp.set_editor_property("target_path", OUT)
inp.set_editor_property("use_source_path", False)
inp.set_editor_property("include_referenced_assets", False)
inp.set_editor_property("overwrite_existing_files", True)
made = unreal.IKRetargetBatchOperation.run_batch_retarget(inp)
for a in made:
    EAL.save_asset(str(a.package_name), only_if_is_dirty=False)
    unreal.log(f"STRINGER retarget: {a.package_name}")
if len(made) != len(SOURCES):
    raise RuntimeError(f"retargeted {len(made)} of {len(SOURCES)} clips")


# The starter pack's hip-carry rifle idle is on the UE4 skeleton (no spine_04/05, neck_02 or metacarpals), so it gets its
# own source rig: CAGED's Manny rig on the UE4 mannequin, missing bones folded onto their neighbours, metacarpal chains
# onto the finger roots. Writes /Game/Anims/MH/MH_Idle_Rifle_Hip, the rifle idle StringerPuppetSync plays (D70).
UE4 = unreal.load_asset("/Game/AnimStarterPack/UE4_Mannequin/Mesh/SK_Mannequin")
UE4_RIG, UE4_RTG = f"{OUT}/IK_UE4Manny", f"{OUT}/RTG_UE4MannyToMH"
UE4_FOLD = {"spine_05": "spine_03", "spine_04": "spine_03", "neck_02": "neck_01"}
for p in (UE4_RIG, UE4_RTG):
    if EAL.does_asset_exist(p):
        EAL.delete_asset(p)
rig = EAL.duplicate_asset("/Game/CAGED/Act/Rig/IK_ActManny", UE4_RIG)
rc = unreal.IKRigController.get_controller(rig)
rc.set_skeletal_mesh(UE4)
for ch in rc.get_retarget_chains():
    n = ch.get_editor_property("chain_name")
    for get, put in ((rc.get_retarget_chain_start_bone, rc.set_retarget_chain_start_bone), (rc.get_retarget_chain_end_bone, rc.set_retarget_chain_end_bone)):
        b = str(get(n))
        if "_metacarpal_" in b:
            put(n, b.replace("_metacarpal_", "_01_"))
        elif b in UE4_FOLD:
            put(n, UE4_FOLD[b])
EAL.save_loaded_asset(rig)
rtg = EAL.duplicate_asset("/Game/CAGED/Act/Rig/RTG_ActMannyToMH", UE4_RTG)
tc = unreal.IKRetargeterController.get_controller(rtg)
tc.set_ik_rig(unreal.RetargetSourceOrTarget.SOURCE, rig)
tc.set_preview_mesh(unreal.RetargetSourceOrTarget.SOURCE, UE4)
EAL.save_loaded_asset(rtg)
inp.set_editor_property("assets_to_retarget", [EAL.find_asset_data("/Game/AnimStarterPack/Idle_Rifle_Hip")])
inp.set_editor_property("source_mesh", UE4)
inp.set_editor_property("ik_retarget_asset", rtg)
made = unreal.IKRetargetBatchOperation.run_batch_retarget(inp)
for a in made:
    EAL.save_asset(str(a.package_name), only_if_is_dirty=False)
    unreal.log(f"STRINGER retarget: {a.package_name}")
if len(made) != 1:
    raise RuntimeError("the hip-carry rifle idle did not retarget")


# Epic's Game Animation Sample (D75): mocap on the UEFN mannequin, copied from the launcher's cache into
# /Game/Characters/UEFN_Mannequin and /Game/MetaHumans/Common/Common/Rigs, retargeted with its own UEFN-to-MetaHuman rig.
# Relaxed and neutral stand idles with their twelve breaks, walks and runs: the puppets pick one per person.
GASP = "/Game/Characters/UEFN_Mannequin/Animations"
GASP_CLIPS = ([f"{GASP}/Idle/M_{s}_Stand_Idle_Loop" for s in ("Relaxed", "Neutral")]
              + [f"{GASP}/Idle/M_Relaxed_Stand_Idle_Break_v{i:02d}" for i in range(1, 13)]
              + [f"{GASP}/Idle/M_Neutral_Stand_Idle_Break_v{i:02d}" for i in range(1, 7)]
              + [f"{GASP}/{g}/M_{s}_{g}_Loop_F" for g in ("Walk", "Run") for s in ("Relaxed", "Neutral")])
inp.set_editor_property("assets_to_retarget", [EAL.find_asset_data(p) for p in GASP_CLIPS])
inp.set_editor_property("source_mesh", unreal.load_asset("/Game/Characters/UEFN_Mannequin/Meshes/SKM_UEFN_Mannequin"))
inp.set_editor_property("ik_retarget_asset", unreal.load_asset("/Game/MetaHumans/Common/Common/Rigs/RTG_UEFN_to_Metahuman_nrw"))
made = unreal.IKRetargetBatchOperation.run_batch_retarget(inp)
for a in made:
    EAL.save_asset(str(a.package_name), only_if_is_dirty=False)
    unreal.log(f"STRINGER retarget: {a.package_name}")
if len(made) != len(GASP_CLIPS):
    raise RuntimeError(f"retargeted {len(made)} of {len(GASP_CLIPS)} Game Animation Sample clips")
