"""Builds /Game/World/L_LookTest: the G0 street, dressed (D33). Re-runnable: rebuilds the map from nothing.

A civilian walks +X down a street toward an army checkpoint (concrete barriers, sandbags, three soldiers aiming), past a
four-storey block on the north side (roof deck at 1390 cm, where the high look cameras sit), bystanders on the sidewalks,
rubble in the road. Late-afternoon raking sun, dust in the air. Same layout and cameras as the greybox street it replaced,
minus the body at the kerb until there's a lying pose that holds up. Signs are placeholder copy.

    UnrealEditor-Cmd.exe Stringer.uproject -run=pythonscript -script=".../build_greybox.py" -unattended -nullrhi
(tools/run_stringer.ps1 greybox does this under the editor lease.)
"""
import importlib
import os
import sys
import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dressed_lib as D
import greybox_lib
importlib.reload(D)
importlib.reload(greybox_lib)

LEVEL = "/Game/World/L_LookTest"
EAL = unreal.EditorAssetLibrary
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
WALK = unreal.load_asset("/Game/CAGED/Act/Anims/Act_MF_Unarmed_Walk_Fwd")
IDLE = unreal.load_asset("/Game/CAGED/Act/Anims/Act_MM_Idle")
AIM = unreal.load_asset("/Game/Anims/MH/MH_MF_Rifle_Idle_ADS")
RNG = D.RNG
SHIRT_DIR = "/Game/Fab/MetaHuman/Shirt_04"

# ---- dials ----
SUBJECT_START_X = -1200.0
SUBJECT_SPEED = 150.0          # cm/s: matches the walk closely enough for G0
SUN_PITCH, SUN_YAW = -24.0, 215.0


def log(msg):
    unreal.log("STRINGER street: " + str(msg))


def tinted_mesh(name, source, mat):
    """A copy of a mesh with every slot on one material."""
    path = f"{D.DIR}/{name}"
    mesh = EAL.load_asset(path) if EAL.does_asset_exist(path) else EAL.duplicate_asset(source, path)
    for i in range(len(mesh.get_editor_property("static_materials"))):
        mesh.set_material(i, mat)
    EAL.save_loaded_asset(mesh)
    return mesh


def shirt_variant(n):
    """The premade shirt in one of its own colourways."""
    path = f"{D.DIR}/MI_Shirt_var{n}"
    mi = EAL.load_asset(path) if EAL.does_asset_exist(path) else None
    if not mi:
        mi = D.tools.create_asset(f"MI_Shirt_var{n}", D.DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    D.MEL.set_material_instance_parent(mi, unreal.load_asset(f"{SHIRT_DIR}/Materials/MI_Shirt_04"))
    D.MEL.set_material_instance_texture_parameter_value(mi, "BaseColor", unreal.load_asset(f"{SHIRT_DIR}/Textures/Main/T_Shirt_04_BaseColor_var{n}"))
    EAL.save_loaded_asset(mi)
    return mi


def ground(M):
    D.box(M["dirt"], (0, 0, -60), (30000, 16000, 100))
    D.box(M["asphalt"], (0, 0, -10), (30000, 1200, 20))
    for s in (1, -1):
        D.box(M["pave"], (0, s * 760, 0), (30000, 320, 28))
        D.box(M["old"], (0, s * 607, 1), (30000, 16, 30))
    for k in range(16):         # worn centre line, most of it gone
        if RNG.random() < 0.7:
            D.box(M["pave"], (-6000 + k * 800, RNG.uniform(-3, 3), 0.3), (RNG.uniform(90, 240), 9, 0.9))
    for x, y in ((-500, 260), (1100, -300), (-2100, -180)):     # iron covers, a shade off the road
        D.place(D.CYL, M["rust"], (x, y, 0.1), (0.72, 0.72, 0.008))
    for s in (1, -1):           # pavement slab joints, or the sunlit run reads as a blank strip
        x = -4000
        while x < 4000:
            D.box(M["asphalt"], (x, s * 760, 14.1), (2.5, 320, 0.4))
            x += RNG.uniform(150, 210)
        D.box(M["asphalt"], (0, s * 690, 14.1), (8000, 2.5, 0.4))


def signed(M, yw, n, xc, text):
    D.wbox(M["board"], xc, yw + n * 3, 345, 330, 5, 52)
    D.sign(yw, n, xc, 325, text, 40)    # the letters stand up from here, inside the board


def street_fronts(M):
    # north: the four-storey block (deck 1390, no parapet: the roof cameras look over its edge) and its neighbours
    D.facade(M, M["rough"], 900, -1, -1300, 1700, 1390, shops=("shut", "shop", "dark", "shut"), balconies=True, depth=1500, parapet=False)
    D.facade(M, M["block"], 900, -1, 1850, 2900, 1060, shops=("shop", "shut"), depth=1100)
    D.facade(M, M["paint"], 900, -1, -2800, -1450, 730, shops=("dark", "shop", "shut"), depth=1300)
    D.facade(M, M["cinder"], 900, -1, 3050, 7000, 1390, bay=400, depth=1400)
    D.facade(M, M["block"], 900, -1, -7000, -2950, 1060, bay=400, depth=1400)
    for xc, text in ((-700, "TAILOR"), (1050, "HOTEL"), (-2150, "BAKERY")):
        signed(M, 900, -1, xc, text)
    # south: a broken run, with the alley across from the block
    text_left = ["GARAGE", "PHARMACY"]
    x = -7000
    while x < 7000:
        w = RNG.choice((700, 900, 1200, 1500))
        if x + w < -200 or x > 300:
            near = abs(x) < 4000
            D.facade(M, M[RNG.choice(("rough", "block", "paint", "cinder"))], -900, 1, x, x + w, RNG.choice((730, 1060, 1390, 1720)),
                     bay=340 if near else 400, shops=("shut", "shop", "dark") if near else ("dark", "shut"),
                     balconies=near and RNG.random() < 0.5, depth=RNG.choice((900, 1300)))
            if -2600 < x < 1800 and text_left:      # a sign in the middle of the front, so it can't hang off the corner
                signed(M, -900, 1, x + w / 2, text_left.pop())
        x += w + RNG.choice((150, 250, 400))
    # the alley
    D.facade(M, M["block"], -2150, 1, -1900, 1900, 1060, bay=380, shops=("dark", "shut"), depth=900)
    D.rubble_pile(M, 40, -950, 190, 18)     # spilling over the pavement's edge
    D.rubble_pile(M, -60, -1800, 170, 12)
    D.shrubs(-180, 280, -2100, -1000, 6)
    D.weeds(-200, 300, -2100, -950, 8)
    # the far ends: a wall across the street with windows, left to the fog, so the road doesn't run into the void
    for sx in (1, -1):
        D.box(M["block"], (sx * 9200, 0, 550), (500, 3400, 1100))
        for z in (200, 500, 800):
            for y in range(-1500, 1600, 300):
                if RNG.random() < 0.72:
                    D.box(M["dark"], (sx * 8945, y + RNG.uniform(-30, 30), z + RNG.uniform(-18, 18)), (12, RNG.uniform(100, 170), RNG.uniform(130, 190)))
        D.box(M["block"], (sx * 8900, RNG.uniform(1300, 2100), 900), (420, 1300, 1800))
        D.box(M["old"], (sx * 8700, -RNG.uniform(1500, 2100), 450), (380, 1100, 900))
    # the far rooflines, left to the fog
    for sx in (1, -1):
        for _ in range(16):
            cy = RNG.choice((-1, 1)) * RNG.uniform(1100, 5200)
            w, h = RNG.uniform(500, 1400), RNG.uniform(280, 980)
            D.box(M[RNG.choice(("old", "rough", "block"))], (sx * RNG.uniform(8200, 13000), cy, h / 2), (RNG.uniform(500, 1200), w, h))


def checkpoint(M):
    for i, y in enumerate((-480, -160, 160, 480)):
        if i != 2:              # a gap to walk through
            D.box(M["old"], (1800 + RNG.uniform(-14, 14), y, 42), (58, 270, 84), yaw=RNG.uniform(-6, 6))
    for y0 in (-640, 480):      # sandbags either side of the road
        for row in range(4):
            for k in range(6 - row):
                D.place(D.SPHERE, M["dirt"], (1950, y0 + k * 56 + row * 28, 12 + row * 19), (0.36, 0.62, 0.21), yaw=RNG.uniform(-7, 7), roll=RNG.uniform(-4, 4))
    D.rod(M["old"], (2000, 620, 0), (2000, 620, 600), 14)


def clutter(M):
    D.rubble_pile(M, -620, -430, 130, 18)       # clear of 07_ground's camera, which stands at about (230, -480)
    for x, y, r, n in ((-1500, -540, 90, 9), (-90, 500, 70, 6), (800, 560, 110, 10), (-1280, -710, 70, 6), (1250, -560, 90, 8)):
        D.rubble_pile(M, x, y, r, n)
    for _ in range(40):         # small broken stones, nothing big and flat
        s = RNG.uniform(3, 11)
        y = RNG.choice((-1, 1)) * RNG.uniform(120, 880)
        D.box(M["asphalt"], (RNG.uniform(-2500, 2500), y, 16 if abs(y) > 610 else 2), (s, s * RNG.uniform(0.6, 1.3), s * 0.6),
              pitch=RNG.uniform(-40, 40), yaw=RNG.uniform(0, 360), roll=RNG.uniform(-40, 40))
    poles = [(x, -690) for x in (-3400, -2300, -1150, -20, 1100, 2300, 3400)]
    for x, y in poles:
        D.pole(M, x, y)
    D.wires(M, poles)
    for x, dx, z in ((-1150, 60, 760), (1100, 20, 780), (-20, -40, 740)):   # drops across the road to the north block
        D.rod(M["wire"], (x, -690, 880), (x + dx, 900, z), 1.4)


def figures(M):
    steel = tinted_mesh("SM_Helmet", "/Engine/BasicShapes/Sphere", M["steel"])
    rifle = tinted_mesh("SM_RifleDark", "/Game/Weapons/Rifle/Meshes/SM_Rifle", M["steel"])
    D.figure("Victor", (SUBJECT_START_X, -80, 0), 0.0, WALK, speed=SUBJECT_SPEED, tags=("LookSubject",), shirt=shirt_variant(4))
    for name, x, y in (("Bruce", 1900, -260), ("Jorge", 1940, 40), ("Kelvin", 1980, 330)):
        D.figure(name, (x, y, 0), 180.0, AIM, start=RNG.uniform(0, 2),
                 shirt=M["olive_top"], trousers=M["olive_legs"], shaved=True, head_mesh=steel, head_offset=D.HELMET_OFFSET, rifle=rifle)
    D.figure("Ada", (-400, 780, 14), 200.0, IDLE, start=0.7, shirt=shirt_variant(2))
    D.figure("Mateo", (150, 820, 14), 250.0, IDLE, start=1.9, shirt=shirt_variant(3))
    D.figure("Asha", (900, -800, 14), 120.0, IDLE, start=0.3, shirt=shirt_variant(2))
    D.figure("Orlando", (-900, -760, 14), 80.0, IDLE, start=2.6, shirt=shirt_variant(3))


def main():
    greybox_lib.fresh_level(LEVEL)
    M = D.materials()
    log("materials ok")
    ground(M)
    street_fronts(M)
    checkpoint(M)
    clutter(M)
    log("world ok")
    figures(M)
    log("figures ok")
    # The game mode's default pawn is a sphere; start it under the ground, out of every frame.
    eas.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(0, 0, -3000))
    D.lights(SUN_PITCH, SUN_YAW)
    les.save_current_level()
    EAL.save_directory(D.DIR)
    log("saved " + LEVEL)


main()
