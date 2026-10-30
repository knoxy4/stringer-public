"""Shared greybox helpers for STRINGER level builders (editor Python). Flat two-tone materials, boxes, lights."""
import unreal

MAT_DIR = "/Game/World/Mat"
EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
tools = unreal.AssetToolsHelpers.get_asset_tools()
CUBE = unreal.load_asset("/Engine/BasicShapes/Cube")
CYL = unreal.load_asset("/Engine/BasicShapes/Cylinder")

TONES = {                       # linear base colour (value is what survives into B&W)
    "concrete": (0.42, 0.40, 0.37),
    "concrete_dk": (0.24, 0.23, 0.22),
    "asphalt": (0.10, 0.10, 0.10),
    "dust": (0.33, 0.31, 0.28),
    "window": (0.03, 0.03, 0.03),
    "cloth": (0.26, 0.25, 0.24),
    "uniform": (0.12, 0.13, 0.11),
    "accent": (0.55, 0.04, 0.03),
}


def fresh_level(path):
    """Open `path` empty: a commandlet can't delete a map asset and re-create it (new_level fails, then the save has
    no filename), so an existing level is loaded and cleared instead."""
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if EAL.does_asset_exist(path):
        if not les.load_level(path):
            raise RuntimeError("could not load " + path)
        actors = eas.get_all_level_actors()
        if actors:
            eas.destroy_actors(actors)
    elif not les.new_level(path):
        raise RuntimeError("could not create " + path)
    return les


def log(msg):
    unreal.log("STRINGER greybox: " + msg)


def materials():
    """M_Flat + one instance per tone. Reuses existing assets so levels built earlier keep their references."""
    path = MAT_DIR + "/M_Flat"
    mat = EAL.load_asset(path) if EAL.does_asset_exist(path) else None
    if not mat:
        mat = tools.create_asset("M_Flat", MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
        base = MEL.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -400, 0)
        base.set_editor_property("parameter_name", "Base")
        MEL.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
        rough = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -400, 200)
        rough.set_editor_property("r", 1.0)
        MEL.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
        spec = MEL.create_material_expression(mat, unreal.MaterialExpressionConstant, -400, 300)
        spec.set_editor_property("r", 0.1)
        MEL.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
        MEL.recompile_material(mat)
        EAL.save_loaded_asset(mat)
    # Without the usage flag a -game run can't compile M_Flat for skinned meshes and silently swaps in the engine's
    # checker material (S3). Set it on every run so levels built before the fix heal too.
    mat.set_editor_property("used_with_skeletal_mesh", True)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    out = {}
    for name, rgb in TONES.items():
        p = f"{MAT_DIR}/MI_{name}"
        mi = EAL.load_asset(p) if EAL.does_asset_exist(p) else None
        if not mi:
            mi = tools.create_asset(f"MI_{name}", MAT_DIR, unreal.MaterialInstanceConstant,
                                    unreal.MaterialInstanceConstantFactoryNew())
            MEL.set_material_instance_parent(mi, mat)
        MEL.set_material_instance_vector_parameter_value(mi, "Base", unreal.LinearColor(*rgb, 1.0))
        EAL.save_loaded_asset(mi)
        out[name] = mi
    return out


def box(mats, tone, center, size, yaw=0.0, mesh=None, label=None):
    """size in cm (x, y, z); center is the box centre."""
    a = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*center), unreal.Rotator(0, 0, yaw))
    c = a.static_mesh_component
    c.set_static_mesh(mesh or CUBE)
    c.set_material(0, mats[tone])
    a.set_actor_scale3d(unreal.Vector(size[0] / 100.0, size[1] / 100.0, size[2] / 100.0))
    if label:
        a.set_actor_label(label)
    return a


def lights(sun_pitch=-24.0, sun_yaw=215.0, sun_lux=9.0, center=(0, 0)):
    cx, cy = center
    sun = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(cx, cy, 3000),
                                     unreal.Rotator(0, sun_pitch, sun_yaw))
    sc = sun.get_component_by_class(unreal.DirectionalLightComponent)
    sc.set_mobility(unreal.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", sun_lux)
    sc.set_editor_property("atmosphere_sun_light", True)
    eas.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(cx, cy, 0))
    sky = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(cx, cy, 500))
    kc = sky.get_component_by_class(unreal.SkyLightComponent)
    kc.set_mobility(unreal.ComponentMobility.MOVABLE)
    kc.set_editor_property("real_time_capture", True)
    kc.set_editor_property("intensity", 0.7)
    fog = eas.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(cx, cy, 0))
    fc = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    fc.set_editor_property("fog_density", 0.035)
    fc.set_editor_property("fog_height_falloff", 0.35)
    fc.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.55, 0.52, 0.48, 1))
