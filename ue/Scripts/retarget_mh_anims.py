"""The mannequin's rifle clip retargeted onto the MetaHuman skeleton, with CAGED's retargeter (RTG_ActMannyToMH).
Writes /Game/Anims/MH/MH_<clip>. Walk and idle already exist under /Game/CAGED/Act/Anims.

    UnrealEditor-Cmd.exe Stringer.uproject -run=pythonscript -script=".../retarget_mh_anims.py" -unattended -nullrhi
"""
import unreal

EAL = unreal.EditorAssetLibrary
OUT = "/Game/Anims/MH"
SOURCES = ["/Game/Characters/Mannequins/Anims/Rifle/MF_Rifle_Idle_ADS"]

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
