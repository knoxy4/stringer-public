"""Builds /Game/World/L_LookTest: the G0 street. Re-runnable: rebuilds the map and its materials from nothing.

A civilian walks +X down a street toward an army checkpoint (concrete barriers, three soldiers aiming), past a
four-storey block on the north side (roof at 1300 cm, where the high look cameras sit), bystanders on the
sidewalks, one body at the kerb. Flat two-tone materials, one red accent (a flag). Late-afternoon raking sun,
dust in the air. Everything here is greybox on purpose: the look comes from the lens.

    UnrealEditor-Cmd.exe Stringer.uproject -run=pythonscript -script=".../build_greybox.py" -unattended -nullrhi
(tools/run_stringer.ps1 greybox does this under the editor lease.)
"""
import random
import unreal

LEVEL = "/Game/World/L_LookTest"
MAT_DIR = "/Game/World/Mat"
CHARS = "/Game/Characters/Mannequins"
EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
tools = unreal.AssetToolsHelpers.get_asset_tools()
CUBE = unreal.load_asset("/Engine/BasicShapes/Cube")
CYL = unreal.load_asset("/Engine/BasicShapes/Cylinder")
WALKER = unreal.load_class(None, "/Script/StringerWorld.StringerLookWalker")
RNG = random.Random(1968)

# ---- dials ----
SUBJECT_START_X = -1200.0
SUBJECT_SPEED = 150.0          # cm/s: matches MF_Unarmed_Walk_Fwd closely enough for G0 [VERIFY foot slide]
SUN_PITCH, SUN_YAW, SUN_LUX = -24.0, 215.0, 9.0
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


def log(msg):
    unreal.log("STRINGER greybox: " + msg)


def flat_material():
    path = MAT_DIR + "/M_Flat"
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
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
    mat.set_editor_property("used_with_skeletal_mesh", True)    # else -game shows the checker material on figures (S3)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return mat


def instances(parent):
    out = {}
    for name, rgb in TONES.items():
        path = f"{MAT_DIR}/MI_{name}"
        if EAL.does_asset_exist(path):
            EAL.delete_asset(path)
        mi = tools.create_asset(f"MI_{name}", MAT_DIR, unreal.MaterialInstanceConstant,
                                unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, parent)
        MEL.set_material_instance_vector_parameter_value(mi, "Base", unreal.LinearColor(*rgb, 1.0))
        EAL.save_loaded_asset(mi)
        out[name] = mi
    return out


def box(mats, tone, center, size, yaw=0.0, mesh=None):
    """size in cm (x, y, z); center is the box centre."""
    a = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*center), unreal.Rotator(0, 0, yaw))
    c = a.static_mesh_component
    c.set_static_mesh(mesh or CUBE)
    c.set_material(0, mats[tone])
    a.set_actor_scale3d(unreal.Vector(size[0] / 100.0, size[1] / 100.0, size[2] / 100.0))
    return a


def building(mats, x0, x1, y0, y1, h, tone="concrete", floors=None):
    box(mats, tone, ((x0 + x1) / 2, (y0 + y1) / 2, h / 2), (x1 - x0, y1 - y0, h))
    box(mats, "concrete_dk", ((x0 + x1) / 2, (y0 + y1) / 2, h + 45), (x1 - x0, y1 - y0, 90))   # parapet band
    face_y = y0 if abs(y0) < abs(y1) else y1               # the street-facing wall
    out = -1 if face_y > 0 else 1
    floors = floors or max(1, int(h // 330))
    for f in range(floors):
        z = 160 + f * 330
        x = x0 + 120
        while x + 140 < x1 - 80:
            if RNG.random() > 0.12:                         # a few bricked-up gaps
                box(mats, "window", (x + 70, face_y + out * 6, z), (140, 14, 170))
            x += RNG.choice((260, 300, 340))


def figure(mesh, anim, mats, tone, loc, yaw, speed=0.0, start=0.0, loop=True, tags=()):
    a = eas.spawn_actor_from_class(WALKER, unreal.Vector(*loc), unreal.Rotator(0, 0, yaw))
    a.set_editor_property("mesh_asset", unreal.load_asset(f"{CHARS}/Meshes/{mesh}"))
    a.set_editor_property("anim", unreal.load_asset(f"{CHARS}/Anims/{anim}"))
    a.set_editor_property("flat_material", mats[tone])
    a.set_editor_property("speed", speed)
    a.set_editor_property("start_time", start)
    a.set_editor_property("loop", loop)   # UE Python drops the b prefix
    if tags:
        a.set_editor_property("tags", [unreal.Name(t) for t in tags])
    return a


def lights():
    sun = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 3000),
                                     unreal.Rotator(0, SUN_PITCH, SUN_YAW))
    sc = sun.get_component_by_class(unreal.DirectionalLightComponent)
    sc.set_mobility(unreal.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", SUN_LUX)
    sc.set_editor_property("atmosphere_sun_light", True)
    eas.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0))
    sky = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 500))
    kc = sky.get_component_by_class(unreal.SkyLightComponent)
    kc.set_mobility(unreal.ComponentMobility.MOVABLE)
    kc.set_editor_property("real_time_capture", True)
    kc.set_editor_property("intensity", 0.7)
    fog = eas.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0))
    fc = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    fc.set_editor_property("fog_density", 0.035)
    fc.set_editor_property("fog_height_falloff", 0.35)
    fc.set_editor_property("fog_inscattering_luminance", unreal.LinearColor(0.55, 0.52, 0.48, 1))


def main():
    import importlib, os, sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import greybox_lib
    importlib.reload(greybox_lib)
    greybox_lib.fresh_level(LEVEL)
    mats = greybox_lib.materials()
    log("materials ok")

    # ground: street on y in [-600, 600], kerbs and sidewalks out to +-900, dust beyond
    box(mats, "dust", (0, 0, -60), (16000, 9000, 100))
    box(mats, "asphalt", (0, 0, -9), (16000, 1200, 20))
    for s in (1, -1):
        box(mats, "concrete", (0, s * 750, 7), (16000, 300, 14))

    # north: the four-storey block (roof 1300) + neighbours; south: a broken run with an alley
    building(mats, -1300, 1700, 900, 2400, 1300, floors=4)
    building(mats, 1850, 2900, 900, 2000, 980, tone="concrete_dk")
    building(mats, -2800, -1450, 900, 2200, 700)
    x = -3600
    while x < 4200:
        w = RNG.choice((700, 900, 1200, 1500))
        if not (-200 < x < 300):                            # the alley across from the block
            building(mats, x, x + w, -900 - RNG.choice((900, 1300)), -900, RNG.choice((650, 980, 1300, 1600)),
                     tone=RNG.choice(("concrete", "concrete_dk")))
        x += w + RNG.choice((150, 250, 400))

    # the checkpoint at x = 1800: barriers, sandbags, a pole with the only colour on the street
    for i, y in enumerate((-480, -160, 160, 480)):
        if i != 2:                                          # a gap to walk through
            box(mats, "concrete", (1800, y, 45), (70, 280, 90), yaw=RNG.uniform(-6, 6))
    for y in (-560, 560):
        box(mats, "dust", (1950, y, 30), (120, 160, 60))
    box(mats, "concrete_dk", (2000, 620, 300), (14, 14, 600), mesh=CYL)
    box(mats, "accent", (2000, 680, 520), (4, 110, 70))

    # debris and a burnt car shell
    box(mats, "concrete_dk", (300, -420, 55), (420, 180, 110), yaw=12)
    box(mats, "concrete_dk", (280, -420, 140), (230, 160, 70), yaw=12)
    for _ in range(26):
        box(mats, RNG.choice(("concrete", "concrete_dk", "dust")),
            (RNG.uniform(-2500, 2500), RNG.choice((-1, 1)) * RNG.uniform(500, 880), 10),
            (RNG.uniform(20, 70), RNG.uniform(20, 70), RNG.uniform(10, 30)), yaw=RNG.uniform(0, 90))
    log("geometry ok")

    figure("SKM_Manny_Simple", "Unarmed/Walk/MF_Unarmed_Walk_Fwd", mats, "cloth",
           (SUBJECT_START_X, -80, 0), 0, speed=SUBJECT_SPEED, tags=("LookSubject",))
    for i, y in enumerate((-260, 40, 330)):
        figure("SKM_Manny_Simple", "Rifle/MF_Rifle_Idle_ADS", mats, "uniform", (1900 + 40 * i, y, 0), 180,
               start=RNG.uniform(0, 2))
    for loc, yaw, mesh in (((-400, 780, 14), 200, "SKM_Quinn_Simple"), ((150, 820, 14), 250, "SKM_Manny_Simple"),
                           ((900, -800, 14), 120, "SKM_Quinn_Simple"), ((-900, -760, 14), 80, "SKM_Manny_Simple")):
        figure(mesh, "Unarmed/MM_Idle", mats, "cloth", loc, yaw, start=RNG.uniform(0, 3))
    figure("SKM_Manny_Simple", "Death/MM_Death_Front_01", mats, "cloth", (700, -520, 0), 160, start=99.0, loop=False)
    log("figures ok")

    lights()
    les.save_current_level()
    EAL.save_directory("/Game/World")
    log("saved " + LEVEL)


main()
