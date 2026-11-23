"""Builds /Game/World/L_Block01 from data/map/block01.grid.json: the world the sim simulates, rendered.

The sim owns the map. This script only turns its rects into boxes, in the same cm and axes (UE world, origin at the
map's SW corner), so a sim pose drops straight onto this level. Re-runnable: rebuilds the level from nothing.
Facades get flush window panels per floor (not protruding boxes: G0 note N3); roofs get a parapet RING of the map's
parapet_cm (the sim's LOS uses that height), not a slab. Zones are placed as labelled TargetPoints for debugging.
Dressed (D48, D51): every building keeps the sim's footprint and height. Its four walls are dressed_lib's street fronts:
shutters, doors and shop glass at the ground, cut-in windows above, some with balconies. Buildings get pavements; walls
get rubble, weeds, poles and wires, and the streets get trash, debris and stain decals (D52).
None of the dressing is in the sim: people walk through a rubble pile. The red pads and frames stay flat red.

    UnrealEditor-Cmd.exe Stringer.uproject -run=pythonscript -script=".../build_block01.py" -unattended -nullrhi
(tools/run_stringer.ps1 block01 does this under the editor lease.)
"""
import importlib
import json
import os
import random
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import greybox_lib as G  # noqa: E402
import dressed_lib as D  # noqa: E402
import math  # noqa: E402
importlib.reload(G)        # the editor's Python keeps modules between runs
importlib.reload(D)

LEVEL = "/Game/World/L_Block01"
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
MAP = os.path.join(REPO, "data", "map", "block01.grid.json")
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
DRESS = random.Random(1991)     # this script's own draws; dressed_lib's fronts and litter use its RNG
WALL_T = 30                             # parapet ring thickness, cm


WALLS = ("paint", "rough", "block", "cinder")
SURFACE = {"concrete_dk": "old", "asphalt": "asphalt", "dust": "dirt", "concrete": "pave"}    # greybox tone -> dressed surface


def dbox(M, surf, center, size, label=None):
    a = D.box(M[surf], center, size)
    if label:
        a.set_actor_label(label)
    return a


def rect_box(M, tone, r, z0, z1, label=None):
    x0, y0, x1, y1 = r
    return dbox(M, SURFACE.get(tone, tone), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), label=label)


INSET = 88      # dressed_lib.facade: a 40 cm wall, then the rooms' dark backing 48 cm behind it


def fronts(mats, b, wall):
    """The building's four walls as street fronts, each built in its own frame: along the wall, outward on local +Y."""
    x0, y0, x1, y1 = b["rect_cm"]
    h = b["height_cm"]
    busy = b["name"] in ("b1_fourstorey", "sw_block_n", "se_block", "nw_block_e")       # the ones on the crossing
    shops = ("shut", "shop", "dark", "shut") if busy else ("dark", "shut")
    # (origin x, origin y, degrees, length): north, south, east, west
    sides = ((x0, y1, 0.0, x1 - x0), (x1, y0, 180.0, x1 - x0), (x1, y1, -90.0, y1 - y0), (x0, y0, 90.0, y1 - y0))
    holes = breaches_for(b)
    rooms = []
    for k, (ox, oy, deg, length) in enumerate(sides):
        D.FRAME = (ox, oy, deg)
        D.facade(mats, mats[wall], 0, 1, 0, length, h, bay=340 if busy else 400, shops=shops, balconies=h >= 900, depth=1,
                 exact=True, roof=False, breaches=[br[:6] + (br[8] if len(br) > 8 else ROOM_W, br[6], br[7]) for br in holes.get(k, [])])
        P = frame(ox, oy, deg)
        for br in holes.get(k, []):         # the room behind it, in this wall's frame, and its place in the world for core()
            HOLES.append(P(br[0], 0, 0)[:2] + (br[1], br[2]))
            if len(br) > 8:                 # one of the blown corner's two holes: they share a room, built below
                continue
            room(mats, br)
            ax, ay = P(br[0] - ROOM_W / 2, -INSET, 0)[:2]
            bx, by = P(br[0] + ROOM_W / 2, -(INSET + ROOM_D), 0)[:2]
            rooms.append((min(ax, bx), min(ay, by), max(ax, bx), max(ay, by), br[6], br[7]))
    D.FRAME = None
    if b["name"] == CORNER[0]:
        rooms.append(corner_room(mats, b))
    core(mats, wall, b, rooms)


def parapet(mats, r, h, ph):
    x0, y0, x1, y1 = r
    z0, z1 = h, h + ph
    rect_box(mats, "concrete_dk", (x0, y0, x1, y0 + WALL_T), z0, z1)
    rect_box(mats, "concrete_dk", (x0, y1 - WALL_T, x1, y1), z0, z1)
    rect_box(mats, "concrete_dk", (x0, y0 + WALL_T, x0 + WALL_T, y1 - WALL_T), z0, z1)
    rect_box(mats, "concrete_dk", (x1 - WALL_T, y0 + WALL_T, x1, y1 - WALL_T), z0, z1)


def pad(mats, p, half, z, label=None):
    G.box(mats, "accent", (p[0], p[1], z + 2), (half * 2, half * 2, 4), label=label)


def markers(mats, m):
    """Where the sim's keys work: each pad is that key's radius (sim.rs EXTRACT_RADIUS_CM, LINK_RADIUS_CM)."""
    z_of = {l["id"]: l["z_cm"] for l in m["levels"]}
    x, y = m["zones"]["safehouse"]
    pad(mats, (x, y), 300, 0, label="safehouse_pad")
    # A gantry on the pad's west edge, facing the walk home, tall enough to read from the crossing.
    for dy in (-300, 300):
        G.box(mats, "accent", (x - 300, y + dy, 400), (30, 30, 800))
    G.box(mats, "accent", (x - 300, y, 800), (30, 630, 30), label="safehouse_gantry")
    for l in m["links"]:
        pad(mats, l["a_pos"], 150, z_of[l["a"]], label=f"link_{l['kind']}")
        pad(mats, l["b_pos"], 150, z_of[l["b"]], label=f"link_{l['kind']}")
        if l["kind"] == "door":
            bx, by = l["a_pos"]
            face = next(b for b in m["buildings"] if b["id"] == next(v["building"] for v in m["levels"] if v["id"] == l["b"]))["rect_cm"][1]
            for dx in (-110, 110):
                G.box(mats, "accent", (bx + dx, face - 6, 130), (20, 12, 260))
            G.box(mats, "accent", (bx, face - 6, 270), (240, 12, 20), label="door_frame")


def floors(mats, m):
    """Slabs for the floors a player can stand on. Inset from the walls, which they'd z-fight; hidden from outside."""
    by_id = {b["id"]: b for b in m["buildings"]}
    for l in m["levels"]:
        b = by_id.get(l["building"])
        if b and 0 < l["z_cm"] < b["height_cm"]:
            x0, y0, x1, y1 = b["rect_cm"]
            rect_box(mats, "concrete_dk", (x0 + 10, y0 + 10, x1 - 10, y1 - 10), l["z_cm"] - 6, l["z_cm"], label=l["name"])


def litter(M, m):
    """Rubble against the walls, weeds along their feet, poles and wires down the main street. Visual only."""
    for b in m["buildings"]:
        x0, y0, x1, y1 = b["rect_cm"]
        for _ in range(2):
            if DRESS.random() < 0.6:
                side = DRESS.choice(("s", "n", "w", "e"))
                r = DRESS.uniform(70, 120)
                px = DRESS.uniform(x0 + 200, x1 - 200) if side in "sn" else (x0 - r * 0.6 if side == "w" else x1 + r * 0.6)
                py = DRESS.uniform(y0 + 200, y1 - 200) if side in "we" else (y0 - r * 0.6 if side == "s" else y1 + r * 0.6)
                D.rubble_pile(M, px, py, r, DRESS.randint(8, 14))
        D.weeds(x0, x1, y0 - 45, y0 - 15, max(2, int((x1 - x0) / 900)))
        D.weeds(x0, x1, y1 + 15, y1 + 45, max(2, int((x1 - x0) / 900)))
    for c in m.get("courtyards", []):
        x0, y0, x1, y1 = c["rect_cm"]
        D.shrubs(x0 + 100, x1 - 100, y0 + 100, y1 - 100, 3)
    main_st = next(s for s in m["streets"] if s["name"] == "main_st")["rect_cm"]
    poles = [(x, main_st[3] + 180) for x in range(900, int(main_st[2]), 3200)]
    for x, y in poles:
        D.pole(M, x, y)
    D.wires(M, poles)


IND = "/Game/IndustryPropsPack6/Meshes/SM_"
YARD = "/Game/ModularCourtyard/Meshes/SM_"
PAPER = [IND + n for n in ("Newspaper01", "Newspaper02", "Newspaper03", "CartonGarbage01", "CartonGarbage02", "CartonGarbage03", "CartonGarbage04")]
CRUSHED = [IND + n for n in ("CartonGarbage05", "CartonGarbage06", "CartonGarbage07", "CartonGarbage08")]
CARTONS = [IND + n for n in ("CartonBox01", "CartonBox02", "CartonBox03")]
BAGS = [YARD + "Rubbish_bug_1t", YARD + "Rubbish_bug_2t"]
PACKS = [YARD + f"Pack{i}" for i in range(1, 6)]
DRUMS = [IND + "Barrel01", IND + "Barrel02", IND + "Barrel03", "/Game/TrafficSignPackVOL1/Meshes/SM_Drum_01"]
BLOCK = "/Game/Fab/Megascans/3D/Concrete_Brick_vk2pack/Medium/vk2pack_tier_2/StaticMeshes/vk2pack_tier_2"
# ^ a hollow concrete block, 41 x 20 x 20 cm, whatever the pack calls it
SHEET = "/Game/Fab/Megascans/3D/Military_Trenches_Sheet_Metal_Corrugated_01_yd0lchcga/Raw/SM_yd0lchcga_tier_0/StaticMeshes/SM_yd0lchcga_tier_0"
_MESH = {}
COUNT = {}
# Two packs copied from CAGED (D60): Meshingun's wasteland props and Quixel's unfinished building. Real meshes for what
# was being built out of cubes and spheres.
WL = "/Game/FreeWastelandProps_Meshingun/Environment/Mesh/Prop/SM_"
RM = random.Random(1960)        # the D60 pass's own stream


def ub(name):
    return f"/Game/Scene_UnfinishedBuilding/Assets/Megascans/3D_Assets/{name}/SM_{name}"


CHUNKS = [ub(f"Ind_Rub_Debris_Concrete_Broken_0{k}") for k in range(1, 7)]
BITS = [ub(f"Ind_Rub_Debris_Concrete_S_0{k}") for k in range(1, 4)]
CINDER = [ub("Ind_Rub_Block_Cinder_Concrete_Chipped_02"), ub("Ind_Rub_Block_Cinder_Concrete_Chipped_03")]
BAGS3 = [WL + "Bag_01a", WL + "Bag_01b", WL + "Bag_01c"]


def chunk(x, y, big=1.0, kind="rubble"):
    """One piece of broken concrete, of a size that reads from across a street."""
    return put(RM.choice(CHUNKS), x, y, s=RM.uniform(1.3, 3.2) * big, pitch=RM.uniform(-12, 12), roll=RM.uniform(-12, 12), kind=kind)


def rubble(M, x, y, r, n=14):
    """dressed_lib.rubble_pile, in scanned pieces: a heap where the pile is big enough for one, gravel under it, broken
    slab and small bits thrown round it."""
    if r >= 100:
        put(ub(RM.choice(("Ind_Rub_Pile_Concrete_M_01", "Ind_Rub_Pile_Concrete_M_05"))), x, y, s=min(1.4, r / RM.uniform(170, 210)), kind="rubble heap")
    put(ub("Ind_Con_Pile_Rubble_Gravel_Patch_01"), x + RM.uniform(-20, 20), y + RM.uniform(-20, 20), s=r / 110.0, kind="gravel")
    for _ in range(n):
        a, d = RM.uniform(0, 6.283), r * RM.random() ** 0.5
        chunk(x + math.cos(a) * d, y + math.sin(a) * d)
    for _ in range(n * 2):
        a, d = RM.uniform(0, 6.283), r * 1.3 * RM.random() ** 0.5
        put(RM.choice(BITS + CINDER), x + math.cos(a) * d, y + math.sin(a) * d, s=RM.uniform(1.0, 2.2), pitch=RM.uniform(-20, 20), kind="rubble")


def put(path, x, y, z=3.5, yaw=None, s=1.0, pitch=0.0, roll=0.0, kind="thing"):
    """One mesh at the size it was made (these packs are in cm), turned at random unless told, then lowered or raised
    until its lowest point rests on z: pivots differ, and a leaning thing's low corner isn't where its pivot is."""
    if path not in _MESH:
        _MESH[path] = unreal.load_asset(path)
        if not _MESH[path]:
            G.log("missing " + path)
    if not _MESH[path]:
        return None
    a = D.place(_MESH[path], None, (x, y, z), (s, s, s), pitch=pitch, yaw=DRESS.uniform(0, 360) if yaw is None else yaw, roll=roll)
    org, ext = a.get_actor_bounds(False)
    a.add_actor_world_offset(unreal.Vector(0, 0, z - (org.z - ext.z)), False, False)
    COUNT[kind] = COUNT.get(kind, 0) + 1
    return a


def wall_spots(m, n, off0, off1, margin=150):
    """n random places at the foot of the buildings' walls: (x, y, outward nx, ny), off0..off1 cm out from the wall."""
    sides = []
    for b in m["buildings"]:
        x0, y0, x1, y1 = b["rect_cm"]
        sides += [(x0, y1, x1, y1, 0, 1), (x0, y0, x1, y0, 0, -1), (x1, y0, x1, y1, 1, 0), (x0, y0, x0, y1, -1, 0)]
    sides = [s for s in sides if abs(s[2] - s[0]) + abs(s[3] - s[1]) > 2 * margin + 100]
    lengths = [abs(s[2] - s[0]) + abs(s[3] - s[1]) for s in sides]
    keep = [l["a_pos"] for l in m["links"]] + [l["b_pos"] for l in m["links"]] + [m["zones"]["safehouse"]]
    out = []
    for _ in range(n * 40):
        if len(out) >= n:
            break
        ax, ay, bx, by, nx, ny = DRESS.choices(sides, weights=lengths)[0]
        t = DRESS.uniform(margin, abs(bx - ax) + abs(by - ay) - margin)
        o = DRESS.uniform(off0, off1)
        x, y = ax + (t if bx != ax else 0) + nx * o, ay + (t if by != ay else 0) + ny * o
        # Wings of one building touch, so a wall's foot can be inside the next wing; and the keys' pads stay clear.
        if any(r[0] + 5 < x < r[2] - 5 and r[1] + 5 < y < r[3] - 5 for r in (b["rect_cm"] for b in m["buildings"])):
            continue
        if any(math.hypot(x - k[0], y - k[1]) < 330 for k in keep):
            continue
        out.append((x, y, nx, ny))
    return out


def heap(x, y, nx, ny):
    """Rubbish put out against a wall and never collected: bags, crushed boxes, a carton or two, paper underneath."""
    tx, ty = -ny, nx
    put(DRESS.choice(PAPER[3:]), x + nx * 40, y + ny * 40, kind="paper")
    for k in range(DRESS.randint(2, 6)):
        a, o = DRESS.uniform(-110, 110), DRESS.uniform(-8, 70)
        put(DRESS.choice(BAGS), x + tx * a + nx * o, y + ty * a + ny * o, s=DRESS.uniform(0.85, 1.25), kind="bag")
    for k in range(DRESS.randint(1, 3)):
        a, o = DRESS.uniform(-150, 150), DRESS.uniform(0, 90)
        put(DRESS.choice(CRUSHED + CARTONS), x + tx * a + nx * o, y + ty * a + ny * o, kind="carton")


def clutter(M, m):
    """Trash, debris, dumped things and grime (D52). Visual only. Anything a person could not step over stays within about a
    metre of a wall, where the sim's people rarely walk; the streets get what lies flat."""
    S = D.stains()
    streets = [s["rect_cm"] for s in m["streets"]] + [m["intersection"]["rect_cm"]] + [c["rect_cm"] for c in m.get("courtyards", [])]
    area = [(r[2] - r[0]) * (r[3] - r[1]) for r in streets]

    def on_street():
        x0, y0, x1, y1 = DRESS.choices(streets, weights=area)[0]
        return DRESS.uniform(x0 + 40, x1 - 40), DRESS.uniform(y0 + 40, y1 - 40)

    # Paper and flattened cardboard: blown into the wall feet and the gutters, thinner out on the road.
    for x, y, nx, ny in wall_spots(m, 420, 30, 420, margin=60):
        put(DRESS.choice(PAPER), x, y, s=DRESS.uniform(0.45, 1.0), kind="paper")
    for _ in range(420):
        x, y = on_street()
        put(DRESS.choice(PAPER), x, y, s=DRESS.uniform(0.4, 0.9), kind="paper")
    for _ in range(120):
        x, y = on_street()
        for _ in range(DRESS.randint(2, 5)):
            put(DRESS.choice(PACKS), x + DRESS.uniform(-80, 80), y + DRESS.uniform(-80, 80), s=DRESS.uniform(1.0, 1.6), kind="packet")
    # Small litter: packets in drifts of a few.
    for x, y, nx, ny in wall_spots(m, 90, 10, 460, margin=60):
        for _ in range(DRESS.randint(2, 6)):
            put(DRESS.choice(PACKS), x + DRESS.uniform(-60, 60), y + DRESS.uniform(-60, 60), s=DRESS.uniform(1.0, 1.6), kind="packet")
    # Rubbish heaps, loose bags, cartons and crushed boxes at the wall feet.
    for x, y, nx, ny in wall_spots(m, 70, 45, 75, margin=260):
        heap(x, y, nx, ny)
    for x, y, nx, ny in wall_spots(m, 130, 35, 110):
        put(DRESS.choice(BAGS + CRUSHED + CARTONS), x, y, s=DRESS.uniform(0.85, 1.2), kind="carton")
    for x, y, nx, ny in wall_spots(m, 14, 60, 70, margin=300):          # cartons stacked two or three high
        tx, ty = -ny, nx
        for k in range(DRESS.randint(2, 4)):
            put(IND + "CartonBox03", x + tx * k * 105, y + ty * k * 105, yaw=DRESS.uniform(-8, 8), kind="carton")
            if DRESS.random() < 0.6:
                put(DRESS.choice(CARTONS[:2]), x + tx * k * 105, y + ty * k * 105, z=67, yaw=DRESS.uniform(-25, 25), kind="carton")
    # Drums, pallets, crates, tarps, a water tank: yard things left out.
    for x, y, nx, ny in wall_spots(m, 30, 45, 60, margin=250):
        tx, ty = -ny, nx
        for k in range(DRESS.randint(1, 3)):
            put(DRESS.choice(DRUMS), x + tx * k * 68 + DRESS.uniform(-5, 5), y + ty * k * 68 + DRESS.uniform(-5, 5), kind="drum")
    for x, y, nx, ny in wall_spots(m, 5, 60, 80, margin=250):           # one on its side
        put("/Game/TrafficSignPackVOL1/Meshes/SM_Drum_03", x, y, kind="drum")
    for x, y, nx, ny in wall_spots(m, 22, 75, 95, margin=250):
        yaw = math.degrees(math.atan2(ny, nx)) + DRESS.uniform(-12, 12)
        n = DRESS.randint(1, 4)
        for k in range(n):
            put(DRESS.choice((IND + "Pallet01", YARD + "Palet_a", YARD + "Palet_b")), x, y, z=2 + k * 15, yaw=yaw + DRESS.uniform(-6, 6), kind="pallet")
        if DRESS.random() < 0.4:                                         # and one leaning on the wall beside the stack
            put(YARD + "Palet_a", x - ny * 130 - nx * 45, y + nx * 130 - ny * 45, z=50, yaw=math.degrees(math.atan2(ny, nx)) + 90, roll=74, kind="pallet")
    for x, y, nx, ny in wall_spots(m, 9, 95, 110, margin=400):
        yaw = math.degrees(math.atan2(ny, nx)) + 90 + DRESS.uniform(-6, 6)
        put(DRESS.choice((IND + "Box01", IND + "Box02")), x, y, yaw=yaw, kind="crate")
    for x, y, nx, ny in wall_spots(m, 8, 170, 190, margin=400):
        put(DRESS.choice((IND + "Tarp01", IND + "Tarp02")), x, y, kind="tarp")
    for x, y, nx, ny in wall_spots(m, 4, 85, 95, margin=300):
        put(IND + "WaterTank01", x, y, yaw=math.degrees(math.atan2(ny, nx)), kind="tank")
    for x, y, nx, ny in wall_spots(m, 6, 60, 80, margin=200):
        put(IND + "Hose01", x, y, kind="hose")
    # Debris: more piles, concrete blocks fallen out of them, slabs and sheet metal leaning on walls.
    for x, y, nx, ny in wall_spots(m, 30, 50, 80, margin=250):
        D.rubble_pile(M, x, y, DRESS.uniform(70, 130), DRESS.randint(8, 14))
        COUNT["rubble pile"] = COUNT.get("rubble pile", 0) + 1
        for _ in range(DRESS.randint(8, 18)):
            r, t = DRESS.uniform(60, 330), DRESS.uniform(0, 6.283)
            put(BLOCK, x + math.cos(t) * r + nx * 100, y + math.sin(t) * r + ny * 100, pitch=DRESS.choice((0, 0, 90)),
                roll=DRESS.choice((0, 90)), kind="block")
    for x, y, nx, ny in wall_spots(m, 70, 30, 300, margin=80):
        for _ in range(DRESS.randint(1, 3)):
            put(BLOCK, x + DRESS.uniform(-70, 70), y + DRESS.uniform(-70, 70), roll=DRESS.choice((0, 90)), kind="block")
    for _ in range(35):
        x, y = on_street()
        put(BLOCK, x, y, roll=DRESS.choice((0, 90)), kind="block")
    for x, y, nx, ny in wall_spots(m, 18, 16, 20, margin=200):          # sheet metal: the mesh lies flat, its corner at the pivot
        yaw = math.degrees(math.atan2(ny, nx)) + 90
        put(SHEET, x, y, z=4, yaw=yaw, roll=DRESS.uniform(68, 80), s=DRESS.uniform(1.6, 2.3), kind="sheet")
    for _ in range(10):
        x, y = on_street()
        put(SHEET, x, y, z=5, s=DRESS.uniform(1.4, 2.2), kind="sheet")
    for x, y, nx, ny in wall_spots(m, 10, 20, 26, margin=250):
        put(YARD + "Concrete_panel", x + nx * 20, y + ny * 20, z=95, yaw=math.degrees(math.atan2(ny, nx)) + 90, roll=DRESS.uniform(72, 80), kind="slab")
    # A burnt-out brazier drum by the checkpoint and by the courtyard, each on its soot.
    cx, cy = m["zones"]["checkpoint"]
    c = m["courtyards"][0]["rect_cm"]
    for bx, by in ((cx - 880, cy + 620), (c[0] + 250, c[3] - 250)):      # the courtyard one in its corner, clear of where people are held
        put("/Game/M5VFXVOL2/Props/Meshes/BF_mesh_brazier", bx, by, s=0.75, kind="brazier")
        put("/Game/M5VFXVOL2/Props/Meshes/BF_mesh_firewood", bx + 120, by + 40, s=0.8, kind="brazier")
        # Lit (D53): a small fire in the drum, its smoke, and the light it throws.
        particles("/Game/Realistic_Starter_VFX_Pack_Vol2/Particles/Fire/P_Fire_Small", bx, by, 92, 0.28, label="brazier_fire")
        particles("/Game/Realistic_Starter_VFX_Pack_Vol2/Particles/Smoke/P_Smoke_A", bx, by, 130, 0.5, label="brazier_smoke")
        glow = D.eas.spawn_actor_from_class(unreal.PointLight, unreal.Vector(bx, by, 135))
        gc = glow.get_component_by_class(unreal.PointLightComponent)
        gc.set_mobility(unreal.ComponentMobility.MOVABLE)
        gc.set_editor_property("intensity", 220.0)
        gc.set_editor_property("attenuation_radius", 350.0)
        gc.set_editor_property("light_color", unreal.Color(r=255, g=150, b=70, a=255))
        gc.set_editor_property("cast_shadows", False)
        D.ground_stain(S["soot"], bx, by, 420, 420, DRESS.uniform(0, 360))
    # Grime. On the ground: oil where vehicles stand, damp and soot patches everywhere.
    for _ in range(380):
        x, y = on_street()
        D.ground_stain(S[DRESS.choice(("damp", "damp", "oil", "soot"))], x, y, DRESS.uniform(120, 520), DRESS.uniform(120, 620), DRESS.uniform(0, 360))
    for x, y, nx, ny in wall_spots(m, 300, 20, 400, margin=40):
        D.ground_stain(S[DRESS.choice(("damp", "damp", "soot"))], x, y, DRESS.uniform(150, 450), DRESS.uniform(200, 800), math.degrees(math.atan2(ny, nx)) + 90)
    COUNT["ground stain"] = 680
    # On the walls: dirt thrown up along the foot, runs down from the parapet, and rust or damp runs lower down.
    walls = 0
    for b in m["buildings"]:
        x0, y0, x1, y1 = b["rect_cm"]
        h = b["height_cm"]
        for ax, ay, bx, by, nx, ny in ((x0, y1, x1, y1, 0, 1), (x0, y0, x1, y0, 0, -1), (x1, y0, x1, y1, 1, 0), (x0, y0, x0, y1, -1, 0)):
            length = abs(bx - ax) + abs(by - ay)
            t = DRESS.uniform(0, 300)
            while t < length:
                w = DRESS.uniform(300, 700)
                px, py = ax + (t + w / 2 if bx != ax else 0), ay + (t + w / 2 if by != ay else 0)
                if DRESS.random() < 0.8:
                    hh = DRESS.uniform(90, 230)
                    D.wall_stain(S["splash"], px, py, hh / 2, nx, ny, w, hh)
                    walls += 1
                if DRESS.random() < 0.7:
                    hh = DRESS.uniform(150, min(520, h - 100))
                    D.wall_stain(S["run"], px, py, h + 60 - hh / 2, nx, ny, w, hh)
                    walls += 1
                if DRESS.random() < 0.35:
                    hh, ww = DRESS.uniform(120, 300), DRESS.uniform(60, 200)
                    D.wall_stain(S[DRESS.choice(("rust_run", "run"))], px, py, DRESS.uniform(hh / 2 + 60, h - hh / 2 - 60), nx, ny, ww, hh)
                    walls += 1
                t += w + DRESS.uniform(0, 250)
    COUNT["wall stain"] = walls
    G.log("clutter: " + ", ".join(f"{v} {k}" for k, v in sorted(COUNT.items())))


FX = random.Random(1953)        # the D53 pass draws from its own stream, so the D52 clutter stays where it was


def setp(obj, name, value):
    """Set one editor property, and say so in the log instead of dying if this engine spells it differently."""
    try:
        obj.set_editor_property(name, value)
    except Exception as e:      # noqa: BLE001
        G.log(f"setp {type(obj).__name__}.{name}: {e}")


def particles(path, x, y, z, scale=1.0, label=None):
    ps = unreal.load_asset(path)
    if not ps:
        G.log("missing " + path)
        return None
    a = D.eas.spawn_actor_from_class(unreal.Emitter, unreal.Vector(x, y, z))
    a.get_component_by_class(unreal.ParticleSystemComponent).set_template(ps)
    a.set_actor_scale3d(unreal.Vector(scale, scale, scale))
    if label:
        a.set_actor_label(label)
    return a


def air(m):
    """Light and air (D53). D.lights is shared with the G0 street and stays as it is; this retunes the block's own copies:
    a lower, warmer sun against a weaker sky so shade reads as shade, haze with depth, shafts in it, and contact dark."""
    for a in D.eas.get_all_level_actors():
        if isinstance(a, unreal.DirectionalLight):
            c = a.get_component_by_class(unreal.DirectionalLightComponent)
            if c.get_editor_property("cast_shadows"):
                a.set_actor_rotation(unreal.Rotator(0, -11.0, 215.0), False)     # late afternoon (D74; was -19)
                setp(c, "intensity", 7.4)
                setp(c, "use_temperature", True)
                setp(c, "temperature", 4100.0)
                setp(c, "contact_shadow_length", 0.07)
                setp(c, "volumetric_scattering_intensity", 2.8)
                setp(c, "light_source_angle", 1.2)
                setp(c, "dynamic_shadow_distance_movable_light", 12000.0)
            else:
                setp(c, "intensity", 0.25)     # Lumen bounces the sun now (D61): what is left of the fill only lifts the deepest shade
                setp(c, "light_color", unreal.Color(r=255, g=226, b=190, a=255))
        elif isinstance(a, unreal.SkyLight):
            c = a.get_component_by_class(unreal.SkyLightComponent)
            setp(c, "intensity", 2.3)
            setp(c, "occlusion_max_distance", 1000.0)
            setp(c, "min_occlusion", 0.03)
        elif isinstance(a, unreal.ExponentialHeightFog):
            c = a.get_component_by_class(unreal.ExponentialHeightFogComponent)
            setp(c, "fog_density", 0.013)
            setp(c, "fog_height_falloff", 0.12)
            setp(c, "start_distance", 600.0)
            setp(c, "fog_max_opacity", 0.9)
            setp(c, "fog_inscattering_luminance", unreal.LinearColor(0.60, 0.49, 0.37, 1))
            setp(c, "directional_inscattering_luminance", unreal.LinearColor(1.0, 0.68, 0.40, 1))     # the haze glows toward the sun
            setp(c, "directional_inscattering_exponent", 6.0)
            setp(c, "volumetric_fog_albedo", unreal.Color(r=255, g=232, b=204, a=255))
            setp(c, "enable_volumetric_fog", True)
            setp(c, "volumetric_fog_scattering_distribution", 0.8)
            setp(c, "volumetric_fog_extinction_scale", 1.35)
            setp(c, "volumetric_fog_distance", 9000.0)
    ppv = D.eas.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0))
    setp(ppv, "unbound", True)
    s = ppv.get_editor_property("settings")
    # Lumen is the project's setting now (D61), so nothing here asks for it. The occlusion below still seats small things.
    for name, value in (("ambient_occlusion_intensity", 0.85), ("ambient_occlusion_radius", 160.0), ("ambient_occlusion_power", 2.4)):
        setp(s, "override_" + name, True)
        setp(s, name, value)
    setp(ppv, "settings", s)
    ppv.set_actor_label("air_occlusion")


def backdrop(mats, m, size):
    """The city past the map's edge (D53): the ground and the two through streets run on, blocks line them and fill the
    distance, and three fires smoke on the skyline. Nobody goes there; it is what the streets end in."""
    far = 30000
    # The streets themselves carry on as part of the one road surface (road()).
    keep = [(-far, 8700, size + far, 11300), (8700, -far, 11300, size + far)]       # the through streets stay open

    def clear(r):
        return not any(r[0] < k[2] and r[2] > k[0] and r[1] < k[3] and r[3] > k[1] for k in keep) and \
            not (r[0] < size + 200 and r[2] > -200 and r[1] < size + 200 and r[3] > -200)

    def windows(r, h, wall):
        """Dark panes on a block's faces: enough to read as a building from a street away."""
        x0, y0, x1, y1 = r
        for ax, ay, bx, by, nx, ny in ((x0, y1, x1, y1, 0, 1), (x0, y0, x1, y0, 0, -1), (x1, y0, x1, y1, 1, 0), (x0, y0, x0, y1, -1, 0)):
            length = abs(bx - ax) + abs(by - ay)
            for f in range(max(1, int(h // 330))):
                t = 250.0
                while t < length - 250:
                    if FX.random() < 0.8:
                        px, py = ax + (t if bx != ax else 0) + nx * 2, ay + (t if by != ay else 0) + ny * 2
                        dbox(mats, "dark" if FX.random() < 0.7 else "rust", (px, py, 190 + f * 330), (150 if ny else 5, 5 if ny else 150, 190))
                    t += FX.uniform(380, 520)

    count = near = 0
    # Blocks along the through streets first, with windows; then the fill behind them, plain and left to the haze.
    for lo, hi, horizontal in ((-far, 0, True), (size, size + far, True), (-far, 0, False), (size, size + far, False)):
        for side in (-1, 1):
            t = lo + 300.0
            while t < hi - 800:
                w, d, h = FX.uniform(1400, 4200), FX.uniform(1800, 4200), FX.choice((600, 600, 750, 900, 900, 1200, 1500))
                o = 11500 if side > 0 else 8500 - d
                r = (t, o, t + w, o + d) if horizontal else (o, t, o + d, t + w)
                wall = FX.choice(WALLS)
                rect_box(mats, wall, r, 0, h, label="far_block")
                rect_box(mats, "concrete_dk", (r[0] - 15, r[1] - 15, r[2] + 15, r[3] + 15), h, h + 60)
                if abs(t - (0 if lo < 0 else size)) < 14000 or abs(t + w - (0 if lo < 0 else size)) < 14000:
                    windows(r, h, wall)
                    near += 1
                keep.append((r[0] - 250, r[1] - 250, r[2] + 250, r[3] + 250))
                count += 1
                t += w + FX.choice((0, 0, 300, 900))
    for _ in range(420):
        w, d, h = FX.uniform(1500, 5000), FX.uniform(1500, 5000), FX.choice((500, 600, 750, 900, 1200, 1800, 2400))
        x, y = FX.uniform(-far + 500, size + far - 5500), FX.uniform(-far + 500, size + far - 5500)
        r = (x, y, x + w, y + d)
        if clear(r):
            rect_box(mats, FX.choice(WALLS + ("old",)), r, 0, h, label="far_block")
            keep.append((r[0] - 600, r[1] - 600, r[2] + 600, r[3] + 600))
            count += 1
    for x, y, s in ((size + 16000, 15500, 26.0), (-13000, 3500, 22.0), (6500, size + 19000, 30.0)):
        particles("/Game/Realistic_Starter_VFX_Pack_Vol2/Particles/Smoke/P_Smoke_C", x, y, 300, s, label="far_smoke")
        D.ground_stain(D.stains()["soot"], x, y, 2600, 2600)
    G.log(f"backdrop: {count} blocks, {near} with windows")


def wall_points(m, n, margin=250, names=None, rng=None):
    """n random points on the buildings' outer walls: (x, y, nx, ny, building). rng: whose draws (the D53 stream's unless told)."""
    FX = rng or globals()["FX"]
    sides = []
    for b in m["buildings"]:
        if names and b["name"] not in names:
            continue
        x0, y0, x1, y1 = b["rect_cm"]
        sides += [(x0, y1, x1, y1, 0, 1, b), (x0, y0, x1, y0, 0, -1, b), (x1, y0, x1, y1, 1, 0, b), (x0, y0, x0, y1, -1, 0, b)]
    sides = [s for s in sides if abs(s[2] - s[0]) + abs(s[3] - s[1]) > 2 * margin + 100]
    out = []
    for _ in range(n * 40):
        if len(out) >= n:
            break
        ax, ay, bx, by, nx, ny, b = FX.choices(sides, weights=[abs(s[2] - s[0]) + abs(s[3] - s[1]) for s in sides])[0]
        t = FX.uniform(margin, abs(bx - ax) + abs(by - ay) - margin)
        x, y = ax + (t if bx != ax else 0), ay + (t if by != ay else 0)
        if any(r[0] + 5 < x + nx * 30 < r[2] - 5 and r[1] + 5 < y + ny * 30 < r[3] - 5 for r in (o["rect_cm"] for o in m["buildings"])):
            continue        # this stretch of wall is against the next wing
        out.append((x, y, nx, ny, b))
    return out


def damage(mats, m):
    """What the fighting has done to the buildings, and what people hung on them before it (D53). Visual only: the
    sim's walls and sight lines are untouched."""
    S = D.stains()
    cloth = [D.plain("M_Awning_" + n, rgb, 0.9, 0.15) for n, rgb in (("red", (0.23, 0.06, 0.05)), ("green", (0.07, 0.14, 0.09)),
                                                                      ("blue", (0.07, 0.10, 0.19)), ("sand", (0.33, 0.27, 0.17)), ("grey", (0.2, 0.2, 0.19)))]
    counts = {}

    def note(kind, n=1):
        counts[kind] = counts.get(kind, 0) + n

    def out_yaw(nx, ny):
        return math.degrees(math.atan2(ny, nx))

    # Shell holes: the dark of the hole, the burn round it, what fell out of it.
    for x, y, nx, ny, b in wall_points(m, 16, margin=350):
        h = b["height_cm"]
        z = FX.uniform(230, max(260, h - 180))
        r = FX.uniform(70, 150)
        D.wall_stain(S["scorch"], x, y, z, nx, ny, r * 5.5, r * 5.5)
        SHELLS.append((x, y, nx, ny, z, r))      # a scar, not a hole: the holes that go through are BREACHES (D65)
        D.wall_stain(S["run"], x, y, z - r * 2.2, nx, ny, r * 2.4, r * 3.4)
        D.rubble_pile(mats, x + nx * 90, y + ny * 90, r * 1.2, FX.randint(8, 14))
        D.ground_stain(S["soot"], x + nx * 150, y + ny * 150, r * 5, r * 5)
        for _ in range(FX.randint(5, 12)):
            put(BLOCK, x + nx * FX.uniform(60, 380) - ny * FX.uniform(-260, 260), y + ny * FX.uniform(60, 380) + nx * FX.uniform(-260, 260),
                roll=FX.choice((0, 90)), kind="block")
        note("shell hole")
    # Burnt-out rooms: soot up the wall from an upper window. Bays and floors are worked out the way fronts() lays them.
    for b in m["buildings"]:
        x0, y0, x1, y1 = b["rect_cm"]
        h = b["height_cm"]
        floors_n = int((h - 400) // 300)
        if floors_n < 1:
            continue
        floor_h = (h - 400) / floors_n
        busy = b["name"] in ("b1_fourstorey", "sw_block_n", "se_block", "nw_block_e")
        for ax, ay, bx, by, nx, ny in ((x0, y1, x1, y1, 0, 1), (x0, y0, x1, y0, 0, -1), (x1, y0, x1, y1, 1, 0), (x0, y0, x0, y1, -1, 0)):
            length = abs(bx - ax) + abs(by - ay)
            bays = max(1, int(length // (340 if busy else 400)))
            for i in range(bays):
                if FX.random() < 0.07:
                    t = (i + 0.5) * length / bays
                    f = FX.randrange(floors_n)
                    top = 400 + f * floor_h + 90 + 190
                    hh = min(FX.uniform(220, 420), h + 60 - top + 40)
                    px, py = ax + (t if bx != ax else 0), ay + (t if by != ay else 0)
                    if not any(r[0] + 5 < px + nx * 30 < r[2] - 5 and r[1] + 5 < py + ny * 30 < r[3] - 5 for r in (o["rect_cm"] for o in m["buildings"])):
                        D.wall_stain(S["plume"], px, py, top - 40 + hh / 2, nx, ny, FX.uniform(170, 260), hh)
                        D.wall_stain(S["scorch"], px, py, top - 95, nx, ny, 260, 300)
                        BURNT.append((px, py, nx, ny, top - 95))
                        note("burnt window")
    # Bullet strikes in clusters, where the day's shooting is: the checkpoint, the courtyard, the lane.
    for cx, cy in (m["zones"]["checkpoint"], m["zones"]["site_courtyard"], m["zones"]["site_lane"], m["zones"]["site_b1_front"], m["zones"]["gather"]):
        near = sorted(wall_points(m, 60, margin=100), key=lambda p: math.hypot(p[0] - cx, p[1] - cy))[:7]
        for x, y, nx, ny, b in near:
            z0 = FX.uniform(90, 230)
            for _ in range(FX.randint(5, 14)):
                d = FX.uniform(9, 26)
                D.wall_stain(S["pock"], x - ny * FX.uniform(-130, 130), y + nx * FX.uniform(-130, 130), z0 + FX.uniform(-70, 110), nx, ny, d, d)
                note("bullet strike")
    # Awnings over shopfronts and plain fascia boards above them (no lettering: the words on them are Knox's to write).
    for x, y, nx, ny, b in wall_points(m, 30, margin=300, names=("b1_fourstorey", "sw_block_n", "se_block", "nw_block_e", "ne_warehouse", "court_w_wing")):
        w, reach, yaw = FX.uniform(240, 330), FX.uniform(110, 160), out_yaw(nx, ny)
        mat = FX.choice(cloth)
        torn = FX.random() < 0.3
        D.box(mat, (x + nx * reach / 2, y + ny * reach / 2, 318 - (22 if torn else 0)), (reach + 8, w, 3), pitch=-(18 + (16 if torn else 0)), yaw=yaw)
        for side in (-1, 1):
            D.rod(mats["rust"], (x - ny * side * w / 2, y + nx * side * w / 2, 345), (x + nx * reach - ny * side * w / 2, y + ny * reach + nx * side * w / 2, 296), 2.2)
        note("awning")
    for x, y, nx, ny, b in wall_points(m, 22, margin=300, names=("b1_fourstorey", "sw_block_n", "se_block", "nw_block_e")):
        D.box(FX.choice(cloth), (x + nx * 4, y + ny * 4, 372), (6, FX.uniform(200, 320), FX.uniform(38, 55)), yaw=out_yaw(nx, ny))
        note("fascia board")
    # Air conditioners under upper windows, a few hanging off one bracket; switch cabinets at the ground.
    for x, y, nx, ny, b in wall_points(m, 44, margin=250):
        h = b["height_cm"]
        if h < 700:
            continue
        hung = FX.random() < 0.15
        zz = FX.uniform(420, h - 190)
        if breached(x, y, zz + 30):
            continue
        a = put(YARD + "AC", x + nx * 2, y + ny * 2, z=zz, yaw=out_yaw(nx, ny) + 180, roll=24 if hung else 0, kind="ac unit")      # the mesh hangs off its -X
        if a:
            D.wall_stain(S["rust_run"], x, y, a.get_actor_location().z - 60, nx, ny, 60, 160)
    for x, y, nx, ny, b in wall_points(m, 9, margin=300):
        put("/Game/Fab/Megascans/3D/Electrical_Boxes_vgyiedcaw/Raw/vgyiedcaw_tier_0/StaticMeshes/vgyiedcaw_tier_0", x + nx * 20, y + ny * 20,
            yaw=out_yaw(nx, ny) + 90, kind="switch cabinet")
    # Wires slung across the lane and the passage, sagging.
    lane = next(s for s in m["streets"] if s["name"] == "lane")["rect_cm"]
    for k in range(7):
        x = lane[0] + 900 + k * 1150 + FX.uniform(-200, 200)
        a, b = (x, lane[1] - 500, FX.uniform(520, 580)), (x + FX.uniform(-150, 150), lane[3] + 500, FX.uniform(560, 640))
        pts = [(a[0] + (b[0] - a[0]) * i / 8, a[1] + (b[1] - a[1]) * i / 8, a[2] + (b[2] - a[2]) * i / 8 - 70 * (1 - (2 * i / 8 - 1) ** 2)) for i in range(9)]
        for p, q in zip(pts, pts[1:]):
            D.rod(mats["wire"], p, q, 1.4)
        note("slung wire")
    # One building took it worse: its south-west corner is blown open, with the floors' rubble at its foot.
    hit = next(b for b in m["buildings"] if b["name"] == "nw_block_e")
    hx, hy = hit["rect_cm"][2], hit["rect_cm"][1]
    for nx, ny, dx, dy in ((1, 0, 0, 260), (0, -1, -300, 0)):
        D.wall_stain(S["scorch"], hx + dx, hy + dy, 520, nx, ny, 1100, 900)
        D.wall_stain(S["plume"], hx + dx, hy + dy, 780, nx, ny, 380, 300)
    for k in range(5):
        D.rubble_pile(mats, hx + FX.uniform(40, 300), hy - FX.uniform(40, 300), FX.uniform(110, 190), FX.randint(12, 18))
    D.ground_stain(S["soot"], hx + 200, hy - 200, 1300, 1300)
    for _ in range(40):
        put(BLOCK, hx + FX.uniform(-150, 600), hy - FX.uniform(-150, 600), roll=FX.choice((0, 90)), pitch=FX.choice((0, 0, 90)), kind="block")
    note("blown corner")
    G.log("damage: " + ", ".join(f"{v} {k}" for k, v in sorted(counts.items())))


def wartime(mats, m):
    """Things the reference photographs keep showing that the block lacked (D54, docs/REFERENCES_URBAN_WAR.md): debris
    raked into lines along the kerbs, windows boarded or sheeted, a screen against snipers across a street's end, wires
    down, traffic lights and signs standing dead, hedgehogs and a tyre chicane at the checkpoint, weeds in the road,
    rubbish spilling from the skips. Visual only."""
    S = D.stains()
    ply = D.plain("M_Plywood", (0.30, 0.22, 0.12), 0.85, 0.2)
    sheet = D.plain("M_PlasticSheet2", (0.24, 0.25, 0.24), 0.5, 0.35)
    counts = {}

    def note(kind, n=1):
        counts[kind] = counts.get(kind, 0) + n

    def inside(x, y):
        return any(r[0] + 5 < x < r[2] - 5 and r[1] + 5 < y < r[3] - 5 for r in (o["rect_cm"] for o in m["buildings"]))

    # Raked debris: someone has cleared the road, into strips along the kerb line 4.4 m out from the walls.
    for x, y, nx, ny, b in wall_points(m, 70, margin=300):
        kx, ky = x + nx * FX.uniform(400, 470), y + ny * FX.uniform(400, 470)
        if inside(kx, ky):
            continue
        along = math.degrees(math.atan2(nx, -ny))
        length = FX.uniform(180, 520)
        for k in range(int(length // 55)):
            o = (k - length / 110) * 55 + FX.uniform(-12, 12)
            px, py = kx - ny * o + FX.uniform(-14, 14), ky + nx * o + FX.uniform(-14, 14)
            chunk(px, py)
            if FX.random() < 0.5:
                put(RM.choice(BITS), px + RM.uniform(-30, 30), py + RM.uniform(-30, 30), s=RM.uniform(1.2, 2.4), kind="rubble")
            if FX.random() < 0.4:
                put(BLOCK, px + FX.uniform(-40, 40), py + FX.uniform(-40, 40), roll=FX.choice((0, 90)), kind="block")
        D.ground_stain(S["damp"], kx, ky, 160, length + 120, along)
        note("raked strip")
    # Windows boarded with plywood or closed with plastic sheet. Bays and floors as fronts() lays them out.
    for b in m["buildings"]:
        x0, y0, x1, y1 = b["rect_cm"]
        h = b["height_cm"]
        floors_n = int((h - 400) // 300)
        busy = b["name"] in ("b1_fourstorey", "sw_block_n", "se_block", "nw_block_e")
        for ax, ay, bx, by, nx, ny in ((x0, y1, x1, y1, 0, 1), (x0, y0, x1, y0, 0, -1), (x1, y0, x1, y1, 1, 0), (x0, y0, x0, y1, -1, 0)):
            length = abs(bx - ax) + abs(by - ay)
            bays = max(1, int(length // (340 if busy else 400)))
            for i in range(bays):
                t = (i + 0.5) * length / bays
                px, py = ax + (t if bx != ax else 0), ay + (t if by != ay else 0)
                if inside(px + nx * 30, py + ny * 30):
                    continue
                for f in range(floors_n):
                    r = FX.random()
                    if r < 0.2 and not breached(px, py, 400 + f * (h - 400) / floors_n + 185):
                        floor_h = (h - 400) / floors_n
                        zc = 400 + f * floor_h + 90 + 95
                        mat = ply if r < 0.08 else sheet
                        D.box(mat, (px - nx * 9, py - ny * 9, zc), (3, 139, 192) if nx else (139, 3, 192), yaw=FX.uniform(-1.5, 1.5))
                        note("boarded window" if mat is ply else "sheeted window")
    # A screen against snipers across the lane's east end: a container, a second on top, sheet panels leaning in the gap.
    lane = next(s for s in m["streets"] if s["name"] == "lane")["rect_cm"]
    crate = "/Game/Fab/Rigged_Cargo_Container_Red_PBR/rigged_cargo_container"
    sx = lane[2] - 700
    fit(crate, sx, lane[1] + 330, 90, 610, label="sniper_screen")
    fit(crate, sx + 12, lane[1] + 350, 92, 610, z=262, label="sniper_screen")
    for k in range(4):
        put(SHEET, sx - 40, lane[1] + 680 + k * 85, z=3.5, yaw=0, roll=FX.uniform(70, 78), s=3.2, kind="sheet")
    note("sniper screen")
    # Wires down: a loop hanging from most poles, and from some of those a line to the road.
    main_st = next(s for s in m["streets"] if s["name"] == "main_st")["rect_cm"]
    for x in range(900, int(main_st[2]), 3200):
        y = main_st[3] + 180
        if FX.random() < 0.7:
            a, c = (x + 20, y - 100, 930), (x + FX.uniform(500, 1100), y - FX.uniform(100, 300), FX.uniform(380, 620))
            pts = [(a[0] + (c[0] - a[0]) * i / 7, a[1] + (c[1] - a[1]) * i / 7, a[2] + (c[2] - a[2]) * (i / 7) ** 0.6 - 60 * (1 - (2 * i / 7 - 1) ** 2)) for i in range(8)]
            for p, q in zip(pts, pts[1:]):
                D.rod(mats["wire"], p, q, 1.6)
            if FX.random() < 0.5:
                D.rod(mats["wire"], pts[-1], (c[0] + FX.uniform(-60, 60), c[1] + FX.uniform(-60, 60), 3), 1.6)
            note("wire down")
    # Dead street furniture at the crossing and along the streets: signals dark, signs knocked askew.
    ix = m["intersection"]["rect_cm"]
    T = "/Game/TrafficSignPackVOL1/Meshes/SM_"
    for (x, y), yaw in zip(((ix[0] - 120, ix[1] - 120), (ix[2] + 120, ix[1] - 120), (ix[2] + 120, ix[3] + 120), (ix[0] - 120, ix[3] + 120)), (45, 135, 225, 315)):
        put(T + FX.choice(("TrafficLight01", "TrafficLight02", "TrafficLight03")), x, y, yaw=yaw, roll=FX.choice((0, 0, 7)), kind="traffic light")
    for x, y, nx, ny, b in wall_points(m, 12, margin=400):
        px, py = x + nx * 380, y + ny * 380
        if not inside(px, py):
            put(T + FX.choice(("Sign_NoEnter01", "Sign_NoParking", "Sign_Stop01", "Sign_SpeedLimit", "Sign_NoReturn01", "Hydrant")), px, py,
                yaw=math.degrees(math.atan2(ny, nx)) + FX.uniform(-30, 30), roll=FX.choice((0, 0, 9, -14)), kind="road sign")
    # The checkpoint's own hardware: steel hedgehogs on the flanks, and tyres laid as a chicane on the way in.
    cx, cy = m["zones"]["checkpoint"]

    def hedgehog(x, y):
        put(WL + "Anti_Tank_Hedge_01b", x, y, yaw=FX.uniform(0, 360), kind="hedgehog")
        note("hedgehog")

    for dx, dy in ((-1250, -520), (-1250, 540), (1250, -540), (1250, 520), (-1400, 0), (1400, 60), (-300, 1250), (320, -1250)):
        hedgehog(cx + dx + FX.uniform(-40, 40), cy + dy + FX.uniform(-40, 40))
    tyre = unreal.load_asset("/Game/World/Dressed/M_Tyre")
    for dx, dy in ((-1650, -330), (-1650, -250), (-1900, 280), (-1900, 360), (1650, 330), (1650, 250), (1900, -280), (1900, -360)):
        for k in range(FX.randint(1, 3)):
            put(WL + FX.choice(("Tire_with_disk_01a", "Tire_with_disk_01b", "Tire_Empty_01b")), cx + dx + FX.uniform(-6, 6), cy + dy + FX.uniform(-6, 6),
                z=3.5 + k * 27, yaw=FX.uniform(0, 90), kind="tyre")
        note("tyre stack")
    # Weeds up through the road, most along its edges where nobody drives.
    streets = [s["rect_cm"] for s in m["streets"]]
    for _ in range(140):
        x0, y0, x1, y1 = FX.choice(streets)
        x, y = FX.uniform(x0, x1), FX.uniform(y0, y1)
        edge = min(x - x0, x1 - x) if (x1 - x0) < (y1 - y0) else min(y - y0, y1 - y)
        if edge < 330 or FX.random() < 0.25:
            D.weeds(x - 40, x + 40, y - 40, y + 40, FX.randint(1, 3))
            note("weeds")
    # Rubbish nobody collects: it has spilled out round the two skips in the lane.
    for sx2, sy2 in ((lane[0] + 900, lane[3] + 120), (lane[0] + 2600, lane[3] + 130)):
        for k in range(3):
            heap(sx2 + FX.uniform(-220, 220), sy2 - FX.uniform(60, 200), 0, -1)
        put(WL + "Garbage_Pile_large_01c", sx2 + RM.uniform(-60, 60), sy2 - 170, kind="garbage pile")
        put(WL + "Garbage_Pile_Small_01a", sx2 + RM.uniform(120, 260), sy2 - 260, kind="garbage pile")
        note("skip spill")
    G.log("wartime: " + ", ".join(f"{v} {k}" for k, v in sorted(counts.items())))


RF = random.Random(1956)        # the D56 pass draws from its own stream, so everything before it stays where it was
SHELLS = []                     # damage() notes its shell holes and burnt windows here, for aftermath()
BURNT = []
# Things aftermath() stands in the street that people must walk round. data/map/block01.grid.json carries the same
# places as "props" (D55): move one here and move it there.
WRECKS = (      # x, y, yaw, paint, burnt, on its side
    (2700, 9140, 4, "white", True, False),
    (7300, 10860, 183, "white", False, False),
    (13900, 9150, -6, "red", False, True),
    (17600, 10880, 172, "blue", True, False),
    (9140, 6200, 92, "blue", False, False),
    (10860, 14200, -86, "red", True, False),
)
KIOSKS = ((6200, 11270, 180), (16600, 8740, 0))             # x, y, yaw; the hatch is on its own +Y
STALLS = ((8730, 5000, -90, False), (8730, 5480, -90, False), (8730, 7000, -90, True), (8730, 7480, -90, False))


def frame(ox, oy, deg):
    """Local to world for something built at (ox, oy) and turned deg."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return lambda x, y, z: (ox + x * c - y * s, oy + x * s + y * c, z)


def wreck(mats, paint, tyre, x, y, yaw, burnt=False, side=False):
    """A saloon from plain shapes (no car mesh is on disk): sills, boot, pillars, roof, what is left of the seats and
    wheels. Burnt = rust all over, on its rims. side = lying on its left side."""
    P = frame(x, y, yaw)
    if side:
        def T(px, py, pz):
            return P(px, 70 - pz, py + 83)

        def Z(sx, sy, sz):
            return (sx, sz, sy)
    else:
        T = P

        def Z(sx, sy, sz):
            return (sx, sy, sz)
    body = mats["rust"] if burnt else paint
    inner = mats["rust"] if burnt else mats["dark"]

    def b(mat, c, size):
        return D.box(mat, T(*c), Z(*size), yaw=yaw)

    def r(a, c, dia=6.5):
        return D.rod(body, T(*a), T(*c), dia)

    b(body, (0, 0, 45), (425, 164, 40))
    b(body, (-166, 0, 71), (92, 158, 13))
    # The underside, which is what a car on its side shows the street: a dark pan, two axles, the exhaust.
    b(mats["dark"], (0, 0, 24), (415, 156, 2.5))
    for wx in (138, -130):
        D.rod(mats["rust"], T(wx, -74, 21), T(wx, 74, 21), 7)
    D.rod(mats["rust"], T(120, 28, 20), T(-205, 34, 20), 5)
    b(mats["rust"], (-150, 34, 19), (55, 16, 9))
    if burnt or RF.random() < 0.6:      # bonnet gone, the engine bay open and black
        b(mats["dark"], (152, 0, 66.5), (104, 138, 4))
        for sy in (-1, 1):
            b(body, (152, sy * 76, 70), (118, 10, 12))
    else:
        b(body, (152, 0, 71), (120, 158, 13))
    b(mats["dark"], (-18, 0, 66.5), (150, 140, 4))
    b(inner, (-72, 0, 86), (14, 132, 36))
    for sy in (-1, 1):
        b(inner, (8, sy * 38, 84), (13, 48, 34))
        r((95, sy * 78, 64), (58, sy * 71, 116))
        r((-18, sy * 79, 64), (-18, sy * 72, 116))
        r((-122, sy * 78, 64), (-92, sy * 71, 116))
    b(body, (-18, 0, 118), (156, 146, 5))
    for wx in (138, -130):
        for sy in (-1, 1):
            if not burnt and RF.random() < 0.3:     # taken, the hub left standing on blocks
                if not side:
                    D.box(mats["block"], P(wx, sy * 66, 13.5), (40, 20, 22), yaw=yaw)
                continue
            rad = 21 if burnt else 29
            D.place(D.CYL, mats["rust"] if burnt else tyre, T(wx, sy * 76, rad), (rad / 50.0, rad / 50.0, 0.17), yaw=yaw, roll=0 if side else 90)
    if not side and RF.random() < 0.7:       # the driver's door left open
        D.box(body, P(88 - 44 * math.cos(math.radians(55)), -82 - 44 * math.sin(math.radians(55)), 62), (88, 4, 46), yaw=yaw + 55)
    St = D.stains()
    D.ground_stain(St["soot" if burnt else "oil"], x, y, 600 if burnt else 260, 600 if burnt else 260)
    for _ in range(12):
        gx, gy = P(RF.uniform(-240, 240), RF.uniform(-130, 130), 0)[:2]
        D.box(mats["glass"], (gx, gy, 3.6), (RF.uniform(5, 16), RF.uniform(4, 12), 0.8), yaw=RF.uniform(0, 180))


def hulk(mats, x, y, yaw, length, width, skirt):
    """A burnt-out bus or tram: floor, sides up to the waist, window pillars, roof, wheels. All rust."""
    P = frame(x, y, yaw)
    R = mats["rust"]
    hw = width / 2.0

    def b(mat, c, size):
        return D.box(mat, P(*c), size, yaw=yaw)

    b(mats["dark"], (0, 0, 52), (length - 6, width - 6, 6))
    n = max(4, int(length // 150))
    for sy in (-1, 1):
        b(R, (0, sy * hw, (skirt + 150) / 2.0), (length, 4, 150 - skirt))
        b(R, (0, sy * hw, 268), (length, 5, 14))
        for i in range(n + 1):
            if 0 < i < n and RF.random() < 0.12:
                continue
            b(R, (-length / 2.0 + i * length / n, sy * hw, 207), (8, 5, 114))
    for sx in (-1, 1):
        b(R, (sx * length / 2.0, 0, (skirt + 150) / 2.0), (4, width, 150 - skirt))
        for sy in (-1, 1):
            b(R, (sx * length / 2.0, sy * (hw - 4), 207), (6, 8, 114))
    b(R, (0, 0, 278), (length + 4, width + 4, 8))
    for wx in (length * 0.33, -length * 0.33):
        for sy in (-1, 1):
            D.place(D.CYL, R, P(wx, sy * (hw - 14), 36), (0.72, 0.72, 0.22), yaw=yaw, roll=90)
    D.ground_stain(D.stains()["soot"], x, y, length + 300, length + 300)


def kiosk(mats, x, y, yaw):
    """A street kiosk, burnt and rusted: sheet walls on a frame, the hatch's shutter half down."""
    P = frame(x, y, yaw)
    R = mats["rust"]

    def b(mat, c, size, pitch=0.0):
        return D.box(mat, P(*c), size, yaw=yaw, pitch=pitch)

    b(mats["old"], (0, 0, 6), (250, 190, 8))
    for sx in (-1, 1):
        for sy in (-1, 1):
            b(R, (sx * 118, sy * 88, 122), (6, 6, 224))
    b(R, (0, -90, 122), (236, 3, 224))
    b(R, (-119, 0, 122), (3, 176, 224))
    b(R, (119, 0, 70), (3, 176, 120))
    b(R, (0, 90, 55), (236, 4, 90))
    b(mats["board"], (0, 100, 102), (240, 30, 4))
    b(R, (0, 90, 198), (236, 3, 72))
    for k in range(5):
        b(R, (0, 92, 166 + k * 14), (236, 3, 2.5))
    b(R, (0, 8, 240), (290, 240, 5), pitch=3)
    St = D.stains()
    D.ground_stain(St["soot"], x, y, 420, 420)
    wx, wy = P(0, 60, 0)[:2]
    D.rubble_pile(mats, wx, wy, 70, 5)


def stall(mats, wood, cloth, x, y, yaw, down=False):
    """A market stall nobody came back to: four poles, a canvas, a trestle table, what was under it."""
    P = frame(x, y, yaw)
    if down:
        D.box(cloth, P(10, 0, 38), (240, 170, 2), yaw=yaw + 12, pitch=11, roll=7)
        for k in range(4):
            a = RF.uniform(0, 360)
            px, py = P(RF.uniform(-90, 90), RF.uniform(-70, 70), 0)[:2]
            D.rod(wood, (px, py, 5), (px + 200 * math.cos(math.radians(a)), py + 200 * math.sin(math.radians(a)), 5 + RF.uniform(0, 30)), 5)
        D.box(wood, P(-20, 30, 36), (200, 4, 72), yaw=yaw + 8)
    else:
        for sx in (-1, 1):
            for sy in (-1, 1):
                D.rod(wood, P(sx * 112, sy * 78, 0), P(sx * 112 + RF.uniform(-5, 5), sy * 78 + RF.uniform(-5, 5), 208), 5)
        D.box(cloth, P(0, 0, 209), (246, 178, 2), yaw=yaw)
        D.box(cloth, P(0, 91, 196), (246, 2, 26), yaw=yaw)
        D.box(wood, P(0, 20, 79), (200, 76, 4), yaw=yaw)
        for sx in (-1, 1):
            for sy in (-1, 1):
                D.rod(wood, P(sx * 90, 20 + sy * 30, 0), P(sx * 90, 20 + sy * 30, 77), 4.5)
    for k in range(RF.randint(2, 5)):
        px, py = P(RF.uniform(-110, 110), RF.uniform(-80, 60), 0)[:2]
        put(RF.choice(CARTONS + CRUSHED), px, py, kind="stall carton")
    px, py = P(RF.choice((-170, 170)), RF.uniform(-30, 30), 0)[:2]
    put("/Game/Construction_VOL1/Meshes/SM_woodenpalette_01", px, py, yaw=yaw + RF.uniform(-20, 20), kind="pallet")


def jerrycan(mat, cap, x, y, yaw, z=3.5, lying=False):
    """A 20 litre water can: a box, a cap, a handle."""
    put(WL + "Gas_Canister_Plastic_01d", x, y, z=z, yaw=yaw, pitch=90 if lying else 0, s=0.8, kind="can")       # the scanned can (D60): mat and cap unused


def aftermath(mats, m, size):
    """The second pass from the reference photographs (D56, docs/REFERENCES_URBAN_WAR.md): wrecked cars, burnt buses
    and a tram, tram rails and their wires, windows with nothing left in them, brick showing at the shell holes, a roof
    burnt to its trusses, aerials and chimneys, water cans, cut street trees, kiosks, market stalls, railings, planters,
    swept glass. Visual only; the wrecks, kiosks and stalls are in the map's props so people walk round them."""
    S = D.stains()
    counts = {}

    def note(kind, n=1):
        counts[kind] = counts.get(kind, 0) + n

    def inside(x, y):
        return any(r[0] + 5 < x < r[2] - 5 and r[1] + 5 < y < r[3] - 5 for r in (o["rect_cm"] for o in m["buildings"]))

    paints = {"white": D.plain("M_CarWhite2", (0.30, 0.30, 0.28), 0.7, 0.3), "red": D.plain("M_CarRed2", (0.10, 0.028, 0.022), 0.7, 0.3),
              "blue": D.plain("M_CarBlue2", (0.035, 0.055, 0.10), 0.7, 0.3)}
    tyre = unreal.load_asset("/Game/World/Dressed/M_Tyre")
    wood = D.plain("M_Plywood", (0.30, 0.22, 0.12), 0.85, 0.2)
    bark = D.plain("M_Bark", (0.045, 0.034, 0.025), 0.95, 0.1)
    cut = D.plain("M_CutWood", (0.42, 0.31, 0.17), 0.85, 0.15)
    char = D.plain("M_Char", (0.012, 0.011, 0.010), 0.95, 0.05)
    brick = D.plain("M_BrickRed2", (0.11, 0.045, 0.03), 0.9, 0.15)
    cloths = [D.plain("M_StallBlue", (0.08, 0.12, 0.20), 0.9, 0.15), D.plain("M_StallTan", (0.36, 0.30, 0.20), 0.9, 0.15),
              D.plain("M_StallStripe", (0.30, 0.10, 0.08), 0.9, 0.15)]
    cans = [D.plain("M_CanWhite", (0.62, 0.62, 0.57), 0.45, 0.4), D.plain("M_CanWhite", (0.62, 0.62, 0.57), 0.45, 0.4),
            D.plain("M_CanBlue", (0.04, 0.10, 0.26), 0.45, 0.4), D.plain("M_CanYellow", (0.50, 0.37, 0.04), 0.45, 0.4)]
    cap = D.plain("M_CanCap", (0.02, 0.02, 0.02), 0.5, 0.4)

    # 1. Wrecks. Six in the block, at the kerbs; four more and two buses and a tram where the streets leave it.
    for k, (x, y, yaw, paint, burnt, side) in enumerate(WRECKS + ((-900, 9160, 8, "white", True, False), (size + 1500, 10850, 170, "red", True, True),
                                                                  (9150, size + 1800, 90, "white", False, False), (10840, -1500, 88, "blue", True, False),
                                                                  (size + 3300, 9600, 30, "white", True, False), (-3600, 10700, -160, "red", True, False))):
        n0 = len(D.PLACED)
        wreck(mats, paints[paint], tyre, x, y, yaw, burnt, side)
        if unreal.EditorAssetLibrary.does_asset_exist(CAR_MESHES[0]):
            # D74: the pack's car in its place. The plain build still runs, so RF's draws stay where they were; only the
            # glass on the road beside it is kept.
            for a in D.PLACED[n0:]:
                if a.get_actor_bounds(False)[1].z > 1.5:
                    a.destroy_actor()
            del D.PLACED[n0:]
            pack_wreck(k, paint, x, y, yaw, burnt, side, mats)
        group(D.PLACED[n0:], x, y)
        note("car wreck")
    for hx, hy, hyaw, hl, hw, hs in ((size + 900, 9520, 84, 1150, 250, 38),     # two buses across the main street's east end, as a screen
                                     (size + 1250, 10560, 108, 1150, 250, 38),
                                     (-1900, 10350, 0, 1400, 225, 12)):          # a tram dead on its rails west of the block
        n0 = len(D.PLACED)
        hulk(mats, hx, hy, hyaw, hl, hw, hs)
        group(D.PLACED[n0:], hx, hy + (0 if hyaw == 0 else 480 * (1 if hy > 10000 else -1)))      # a bus across the crown rests on its gutter end
    D.rod(mats["rust"], (-1900, 10350, 282), (-1840, 10350, 400), 4)
    D.rod(mats["rust"], (-1780, 10350, 282), (-1840, 10350, 400), 4)
    note("bus or tram", 3)

    # 2. Tram rails down the main street, two tracks, and what is left of the wire over them.
    main_st = next(s for s in m["streets"] if s["name"] == "main_st")["rect_cm"]
    tracks = (main_st[1] + 650, main_st[3] - 650)
    for ty in tracks:
        for dy in (-71.5, 71.5):
            for x in range(-9000, int(size) + 9000, 250):       # short lengths: each sits on the crown where it is
                D.box(mats["rust"], (x + 125, ty + dy, 3.2), (252, 7, 2.6))
    spans = (2500, 5700, 8300, 11700, 14300, 16300, 18900)
    for x in spans:
        a, c = (x, main_st[1] - 500, 565), (x, main_st[3] + 500, 565)
        pts = [(x, a[1] + (c[1] - a[1]) * i / 8.0, 565 - 35 * (1 - (2 * i / 8.0 - 1) ** 2)) for i in range(9)]
        for p, q in zip(pts, pts[1:]):
            D.rod(mats["wire"], p, q, 1.5)
    for k, ty in enumerate(tracks):
        for i, (xa, xb) in enumerate(zip(spans, spans[1:])):
            if (k, i) == (0, 5):
                continue                    # this length is gone altogether
            if (k, i) == (1, 2):            # broken over the crossing: one end on the road, the other hanging
                D.rod(mats["wire"], (xa, ty, 532), (xa + 420, ty + 30, 260), 1.5)
                D.rod(mats["wire"], (xa + 420, ty + 30, 260), (xa + 760, ty + 90, 4), 1.5)
                D.rod(mats["wire"], (xa + 760, ty + 90, 4), (xa + 1150, ty + 40, 4), 1.5)
                D.rod(mats["wire"], (xb, ty, 532), (xb - 60, ty - 20, 330), 1.5)
                continue
            pts = [(xa + (xb - xa) * j / 4.0, ty, 532 - 14 * (1 - (2 * j / 4.0 - 1) ** 2)) for j in range(5)]
            for p, q in zip(pts, pts[1:]):
                D.rod(mats["wire"], p, q, 1.5)
    note("tram track", 2)

    # 3. Windows with nothing left in them: the burnt ones damage() sooted, and others that just lost their glass.
    gone = list(BURNT)
    for b in m["buildings"]:
        x0, y0, x1, y1 = b["rect_cm"]
        h = b["height_cm"]
        floors_n = int((h - 400) // 300)
        if floors_n < 1:
            continue
        floor_h = (h - 400) / floors_n
        busy = b["name"] in ("b1_fourstorey", "sw_block_n", "se_block", "nw_block_e")
        for ax, ay, bx, by, nx, ny in ((x0, y1, x1, y1, 0, 1), (x0, y0, x1, y0, 0, -1), (x1, y0, x1, y1, 1, 0), (x0, y0, x0, y1, -1, 0)):
            length = abs(bx - ax) + abs(by - ay)
            bays = max(1, int(length // (340 if busy else 400)))
            for i in range(bays):
                for f in range(floors_n):
                    if RF.random() < 0.07:
                        t = (i + 0.5) * length / bays
                        px, py = ax + (t if bx != ax else 0), ay + (t if by != ay else 0)
                        if not inside(px + nx * 30, py + ny * 30):
                            gone.append((px, py, nx, ny, 400 + f * floor_h + 185))
    for px, py, nx, ny, zc in gone:
        if breached(px, py, zc):
            continue

        def w(a, z, out):
            return (px - ny * a + nx * out, py + nx * a + ny * out, z)
        D.box(mats["dark"], w(0, zc, -13), (2, 139, 192) if nx else (139, 2, 192))
        D.rod(mats["rust"], w(-64, zc - 94, 1), w(-64 + RF.uniform(-6, 22), zc + RF.uniform(-20, 70), 5), 4)        # a stub of frame
        if RF.random() < 0.6:
            a = RF.uniform(-50, 50)
            D.rod(mats["rust"], w(a, zc + 94, 2), w(a + RF.uniform(-30, 30), zc + 94 - RF.uniform(40, 120), RF.uniform(6, 22)), 3.5)   # a sash hanging
        if RF.random() < 0.3:
            a = RF.uniform(-40, 40)
            D.box(mats["curtain"], w(a, zc - 96 - 38, 3), (2, 46, 96) if nx else (46, 2, 96))     # a curtain blown out over the sill
        note("empty window")

    # 4. Brick showing where the render went: a red ring at every shell hole, bricks standing proud of its edge, bricks at its foot.
    for x, y, nx, ny, z, r in ():           # D65: brick shows at the real holes now, as bricks
        a = D.wall_stain(S["brick"], x, y, z, nx, ny, r * 2.7, r * 2.7)
        a.get_component_by_class(unreal.DecalComponent).set_editor_property("sort_order", 1)
        a = D.wall_stain(S["hole"], x, y, z, nx, ny, r * 1.8, r * 1.8)
        a.get_component_by_class(unreal.DecalComponent).set_editor_property("sort_order", 2)
        for k in range(RF.randint(5, 8)):
            ang, rr = RF.uniform(0, 6.283), r * RF.uniform(0.9, 1.15)
            ca, cz = math.cos(ang) * rr, z + math.sin(ang) * rr
            D.box(brick, (x - ny * ca + nx * 1.5, y + nx * ca + ny * 1.5, cz), (5, 24, 8) if nx else (24, 5, 8))
        for k in range(RF.randint(6, 12)):
            D.box(brick, (x + nx * RF.uniform(30, 260) - ny * RF.uniform(-160, 160), y + ny * RF.uniform(30, 260) + nx * RF.uniform(-160, 160), RF.uniform(6, 9)),
                  (22, 10, 7), pitch=RF.uniform(-30, 30), yaw=RF.uniform(0, 180), roll=RF.uniform(-30, 30))
        note("brick edge")

    # 5. Roofs. The warehouse's is burnt to its trusses; the others get the aerials and chimney stacks a skyline has.
    wh = next(b for b in m["buildings"] if b["name"] == "ne_warehouse")
    x0, y0, x1, y1 = wh["rect_cm"]
    base, ym, rise = wh["height_cm"] + m["parapet_cm"], (wh["rect_cm"][1] + wh["rect_cm"][3]) / 2.0, 620
    n = int((x1 - x0) // 375)
    stand = []
    for i in range(n + 1):
        x = x0 + 20 + i * (x1 - x0 - 40) / float(n)
        whole = RF.random() < 0.7
        stand.append((x, whole))
        D.rod(char, (x, y0 + 12, base), (x, y1 - 12, base), 11)
        if whole:
            D.rod(char, (x, y0 + 12, base), (x, ym, base + rise), 12)
            D.rod(char, (x, y1 - 12, base), (x, ym, base + rise), 12)
            D.rod(char, (x, ym, base), (x, ym, base + rise), 9)
        else:
            D.rod(char, (x, y0 + 12, base), (x, y0 + 12 + (ym - y0) * 0.55, base + rise * 0.55), 12)
            D.rod(char, (x + RF.uniform(-80, 80), ym - 500, wh["height_cm"] + 9), (x + RF.uniform(-80, 80), ym + 700, wh["height_cm"] + 9), 12)
    for (xa, wa), (xb, wb) in zip(stand, stand[1:]):
        if wa and wb:
            D.rod(char, (xa, ym, base + rise), (xb, ym, base + rise), 10)
            for f in (0.3, 0.62):
                for ye in (y0 + 12, y1 - 12):
                    if RF.random() < 0.7:
                        yy = ye + (ym - ye) * f
                        D.rod(char, (xa, yy, base + rise * f), (xb, yy, base + rise * f), 7)
    for xe in (x0 + 55, x1 - 55):
        D.box(brick, (xe, ym, wh["height_cm"] + (rise + 240) / 2.0), (75, 110, rise + 240))
    for k in range(7):
        x = x0 + 300 + k * (x1 - x0 - 600) / 6.0
        D.wall_stain(S["plume"], x, y0, wh["height_cm"] - 110, 0, -1, RF.uniform(260, 420), 420)
    D.ground_stain(S["soot"], (x0 + x1) / 2.0, (y0 + y1) / 2.0, (x1 - x0) * 0.9, (y1 - y0) * 0.9, z=wh["height_cm"] + 4)
    note("burnt roof")
    for b in m["buildings"]:
        if b["name"] in ("ne_warehouse", "b1_fourstorey"):      # b1's roof is somewhere people stand
            continue
        x0, y0, x1, y1 = b["rect_cm"]
        h = b["height_cm"] + 3

        def edge():
            d = RF.uniform(70, 230)
            return RF.choice(((RF.uniform(x0 + 100, x1 - 100), y0 + d), (RF.uniform(x0 + 100, x1 - 100), y1 - d),
                              (x0 + d, RF.uniform(y0 + 100, y1 - 100)), (x1 - d, RF.uniform(y0 + 100, y1 - 100))))
        for _ in range(2 + int((x1 - x0) * (y1 - y0) / 6.0e6)):
            x, y = edge()
            top, lean = RF.uniform(230, 380), RF.choice((0, 0, 0, 45))
            tx, ty = x + lean, y + lean * 0.4
            D.rod(mats["steel"], (x, y, h), (tx, ty, h + top), 3.5)
            a = math.radians(RF.uniform(0, 180))
            c, s = math.cos(a), math.sin(a)
            D.rod(mats["steel"], (tx - c * 55, ty - s * 55, h + top - 6), (tx + c * 55, ty + s * 55, h + top - 6), 2.2)
            for j in range(5):
                o, half = -50 + j * 25, 34 - j * 4
                D.rod(mats["steel"], (tx + c * o + s * half, ty + s * o - c * half, h + top - 6), (tx + c * o - s * half, ty + s * o + c * half, h + top - 6), 1.4)
            note("aerial")
        for _ in range(1 + int((x1 - x0) * (y1 - y0) / 1.4e7)):
            x, y = edge()
            turn = RF.choice((0, 90))
            D.box(brick, (x, y, h + 72), (62, 96, 144), yaw=turn)
            D.box(mats["old"], (x, y, h + 147), (74, 108, 6), yaw=turn)
            note("chimney")

    # 6. Water. Cans left in a line to hold places at a standpipe, cans by doorways, two trolleys.
    court = next(c for c in m.get("courtyards", []) if c["name"] == "courtyard")["rect_cm"]
    sx, sy = court[0] + 45, court[3] - 320
    D.rod(mats["rust"], (sx, sy, 0), (sx, sy, 105), 5)
    D.rod(mats["rust"], (sx, sy, 100), (sx + 22, sy, 96), 3)
    D.ground_stain(S["damp"], sx + 80, sy - 60, 420, 520)
    for k in range(14):
        jerrycan(RF.choice(cans), cap, sx + 60 + RF.uniform(-9, 9), sy - 60 - k * 46 + RF.uniform(-8, 8), RF.uniform(-25, 25), lying=RF.random() < 0.12)
        note("water can")
    for x, y, nx, ny, b in wall_points(m, 9, margin=260, rng=RF):
        for k in range(RF.randint(2, 6)):
            jerrycan(RF.choice(cans), cap, x + nx * RF.uniform(35, 120) - ny * RF.uniform(-90, 90), y + ny * RF.uniform(35, 120) + nx * RF.uniform(-90, 90),
                     RF.uniform(0, 180), lying=RF.random() < 0.2)
            note("water can")
    for x, y, yaw in ((sx + 190, sy - 760, 20), (m["zones"]["site_b1_front"][0] - 900, m["zones"]["site_b1_front"][1] + 190, 100)):
        P = frame(x, y, yaw)
        for s in (-1, 1):
            D.place(D.CYL, tyre, P(0, s * 24, 12), (0.24, 0.24, 0.05), yaw=yaw, roll=90)
            D.rod(mats["steel"], P(-8, s * 20, 14), P(-38, s * 20, 98), 2.2)
        D.rod(mats["steel"], P(-38, -20, 98), P(-38, 20, 98), 2.2)
        D.box(mats["steel"], P(14, 0, 13), (46, 40, 2), yaw=yaw)
        for cx_, cz_ in ((4, 14), (20, 14), (4, 45)):
            jerrycan(RF.choice(cans), cap, *P(cx_, 0, 0)[:2], yaw, z=cz_)
            note("water can")
        note("water trolley")

    # 7. Street trees cut for firewood: stumps in their pits along the main street, two trunks still up with the limbs off.
    for side, y in ((-1, main_st[1] - 70), (1, main_st[3] + 70)):
        for x in range(1300, int(size), 1450):
            x += RF.uniform(-150, 150)
            if inside(x, y + side * 500) is False:
                continue                    # no building behind this stretch: it is a street mouth
            D.box(mats["dirt"], (x, y, 3.3), (125, 125, 1.6))
            D.weeds(x - 45, x + 45, y - 45, y + 45, 2)
            r_ = RF.random()
            if r_ < 0.2:
                note("empty tree pit")
                continue
            d = RF.uniform(26, 44)
            if r_ < 0.4:                    # still standing, lopped
                top = (x + RF.uniform(-12, 12), y + RF.uniform(-12, 12), RF.uniform(250, 340))
                D.rod(bark, (x, y, 0), top, d * 0.8)
                D.place(D.CYL, cut, (top[0], top[1], top[2] + 0.6), (d * 0.0076, d * 0.0076, 0.012))
                for k in range(RF.randint(2, 4)):
                    a, z0 = RF.uniform(0, 6.283), RF.uniform(150, top[2] - 20)
                    D.rod(bark, (x, y, z0), (x + math.cos(a) * 45, y + math.sin(a) * 45, z0 + 38), 9)
                note("lopped trunk")
            else:
                hh = RF.uniform(18, 60)
                D.place(D.CYL, bark, (x, y, hh / 2.0), (d / 100.0, d / 100.0, hh / 100.0))
                D.place(D.CYL, cut, (x, y, hh + 0.6), (d * 0.0094, d * 0.0094, 0.012))
                note("stump")
            for k in range(RF.randint(4, 10)):      # chips, and a limb or two nobody carried off
                D.box(cut, (x + RF.uniform(-90, 90), y + RF.uniform(-90, 90), 4.3), (RF.uniform(4, 11), RF.uniform(2, 5), 1), yaw=RF.uniform(0, 180))
            if RF.random() < 0.5:
                a = RF.uniform(0, 6.283)
                bx_, by_ = x + RF.uniform(-80, 80), y + RF.uniform(-80, 80)
                D.rod(bark, (bx_, by_, 7), (bx_ + math.cos(a) * 130, by_ + math.sin(a) * 130, 9), 8)

    # 8. Kiosks and market stalls.
    for x, y, yaw in KIOSKS:
        kiosk(mats, x, y, yaw)
        note("kiosk")
    for x, y, yaw, down in STALLS:
        stall(mats, wood, RF.choice(cloths), x, y, yaw, down)
        note("market stall")

    # 9. Railings at three corners of the crossing, some knocked flat; concrete planters by the walls, their shrubs dead.
    ix = m["intersection"]["rect_cm"]
    for cx_, cy_, dx, dy in ((ix[0] - 60, ix[1] - 60, -1, -1), (ix[2] + 60, ix[1] - 60, 1, -1), (ix[0] - 60, ix[3] + 60, -1, 1)):
        for run in ((dx, 0), (0, dy)):
            for k in range(3):
                ax, ay = cx_ + run[0] * (60 + k * 205), cy_ + run[1] * (60 + k * 205)
                bx_, by_ = ax + run[0] * 195, ay + run[1] * 195
                if RF.random() < (0.9 if dy > 0 else 0.25):     # flat: at the blown corner nearly all of them
                    ox, oy = RF.uniform(-40, 40), RF.uniform(-40, 40)
                    for o in (0, 46):
                        D.rod(mats["steel"], (ax + ox + run[1] * o, ay + oy + run[0] * o, 5), (bx_ + ox + run[1] * o + RF.uniform(-25, 25), by_ + oy + run[0] * o + RF.uniform(-25, 25), 5), 4.5)
                else:
                    for px, py in ((ax, ay), (bx_, by_)):
                        D.rod(mats["steel"], (px, py, 0), (px, py, 100), 4.5)
                    for z in (97, 52):
                        D.rod(mats["steel"], (ax, ay, z), (bx_, by_, z), 4.5)
                note("railing")
    for x, y, nx, ny, b in wall_points(m, 10, margin=300, rng=RF):
        px, py = x + nx * 85, y + ny * 85
        D.place(D.CYL, mats["old"], (px, py, 27), (1.1, 1.1, 0.54))
        D.place(D.CYL, mats["dirt"], (px, py, 54.5), (0.96, 0.96, 0.012))
        if RF.random() < 0.7:
            s = RF.uniform(0.5, 0.9)
            D.place(RF.choice(D.SHRUB), None, (px, py, 54), (s, s, s), yaw=RF.uniform(0, 360))
        note("planter")

    # 10. Glass swept into a bank along two fronts, and scrub taking the streets back past the block.
    for bname, n in (("b1_fourstorey", 70), ("se_block", 60)):
        r = next(b for b in m["buildings"] if b["name"] == bname)["rect_cm"]
        gx0 = RF.uniform(r[0] + 300, r[2] - 1500)
        gy, sgn = (r[1] - 150, -1) if bname == "b1_fourstorey" else (r[3] + 150, 1)
        for k in range(n):
            t = RF.uniform(0, 1100)
            off = RF.gauss(0, 22)
            D.box(mats["glass"], (gx0 + t, gy + off, 4 + max(0.0, 16 - abs(off) * 0.6) * RF.random()), (RF.uniform(8, 30), RF.uniform(6, 20), 0.9),
                  pitch=RF.uniform(-35, 35), yaw=RF.uniform(0, 180), roll=RF.uniform(-35, 35))
        D.ground_stain(S["damp"], gx0 + 550, gy, 140, 1250, 90)
        note("glass bank")
    for x0, x1, y0, y1, k in ((-6000, -2800, 9200, 10800, 10), (size + 2200, size + 6500, 9200, 10800, 12), (9200, 10800, -6000, -1800, 10),
                              (9200, 10800, size + 2300, size + 6500, 10), (size + 150, size + 3000, 15100, 15900, 6)):
        D.shrubs(x0, x1, y0, y1, k)
        D.weeds(x0, x1, y0, y1, k * 3)
        note("scrub patch")
    # 11. Standing water: at the standpipe, along the kerbs, in the low places of the road.
    water = D.puddle_material()
    D.ground_stain(water, sx + 110, sy - 40, 260, 330, RF.uniform(0, 180), z=3.4)
    streets = [s["rect_cm"] for s in m["streets"]]
    for _ in range(22):
        x0, y0, x1, y1 = RF.choice(streets)
        x, y = RF.uniform(x0, x1), RF.uniform(y0, y1)
        if (x1 - x0) > (y1 - y0):       # two in three lie in the gutter
            y = RF.choice((y0 + RF.uniform(40, 220), y1 - RF.uniform(40, 220), y))
        else:
            x = RF.choice((x0 + RF.uniform(40, 220), x1 - RF.uniform(40, 220), x))
        D.ground_stain(water, x, y, RF.uniform(150, 420), RF.uniform(220, 700), RF.uniform(0, 180), z=3.4)
        D.ground_stain(S["damp"], x, y, 700, 800, RF.uniform(0, 180))
        if counts.get("puddle", 0) < 3:
            G.log(f"aftermath, a puddle at ({x:.0f},{y:.0f})")
        note("puddle")
    # 12. Signs with nothing on them: boards on brackets over the pavement, some hanging by one fixing, and two frames
    # on roofs whose letters are gone. What they said is Knox's to write.
    faded = [D.plain("M_SignCream", (0.42, 0.38, 0.28), 0.8, 0.2), D.plain("M_SignGreen", (0.06, 0.13, 0.09), 0.8, 0.2),
             D.plain("M_SignRust", (0.25, 0.09, 0.04), 0.85, 0.2), D.plain("M_SignBlue", (0.07, 0.11, 0.20), 0.8, 0.2)]
    for x, y, nx, ny, b in wall_points(m, 16, margin=300, names=("b1_fourstorey", "sw_block_n", "se_block", "nw_block_e", "court_w_wing", "sw_block_s"), rng=RF):
        z, reach = RF.uniform(330, 380), RF.uniform(80, 110)
        D.rod(mats["rust"], (x, y, z), (x + nx * reach, y + ny * reach, z), 3)
        D.rod(mats["rust"], (x, y, z + 40), (x + nx * reach * 0.8, y + ny * reach * 0.8, z), 2.2)
        wd, ht = reach - 22, RF.uniform(40, 70)
        mx, my = x + nx * (reach / 2.0 + 8), y + ny * (reach / 2.0 + 8)
        if RF.random() < 0.25:          # hanging by one fixing
            D.box(RF.choice(faded), (mx + nx * wd * 0.3, my + ny * wd * 0.3, z - wd / 2.0 - 6), (ht, 3, wd) if nx else (3, ht, wd), yaw=RF.uniform(-12, 12))
        else:
            D.box(RF.choice(faded), (mx, my, z - ht / 2.0 - 5), (wd, 3, ht) if nx else (3, wd, ht))
        note("bracket sign")
    for bname in ("se_block", "nw_block_e"):
        r = next(b for b in m["buildings"] if b["name"] == bname)
        x0, y0, x1, y1 = r["rect_cm"]
        h = r["height_cm"] + m["parapet_cm"]
        ye = y1 - 20 if bname == "se_block" else y0 + 20        # the edge over the main street
        xa = RF.uniform(x0 + 600, x1 - 2200)
        for k in range(7):
            x = xa + k * 220
            D.rod(mats["rust"], (x, ye, h), (x, ye, h + 210), 4)
            D.rod(mats["rust"], (x, ye, h + 150), (x, ye + (-150 if bname == "se_block" else 150), h), 3)
        for z in (h + 40, h + 205):
            D.rod(mats["rust"], (xa, ye, z), (xa + 1320, ye, z), 3.5)
        note("roof sign frame")
    G.log("aftermath: " + ", ".join(f"{v} {k}" for k, v in sorted(counts.items())))
    G.log("aftermath, where to look: shell holes " + " ".join(f"({s[0]:.0f},{s[1]:.0f},{s[4]:.0f} n{s[2]}/{s[3]})" for s in SHELLS[:5])
          + "; empty windows " + " ".join(f"({g[0]:.0f},{g[1]:.0f},{g[4]:.0f} n{g[2]}/{g[3]})" for g in gone[:5]))


RG = random.Random(1957)        # the D57 pass's own stream
KERB = 12                       # cm the pavements and the courtyard stand above the road
RAISED = []                     # their rects, filled by main(); StringerPuppetSync::Lift reads the same boxes off the level
CRATERS = ((3600, 9400, 150), (15000, 10560, 135), (10560, 12800, 140), (9480, 4000, 150), (16800, 15330, 120))     # x, y, rim radius; also map props


ROAD = None                     # the level's AStringerRoad, set by road()


def BANKS_Y(size):
    """Where earth is banked across the market road, past both ends of the block."""
    return (-1100, size + 1150)


def road(mats, m, size):
    """The streets as one crowned, uneven surface (AStringerRoad), carried on past the map's edge the way the boxes were.
    Its height is defined in the actor, once: settle() asks it where things sit, and so does the game for feet."""
    global ROAD
    far = 30000
    rects = []
    for s in m["streets"]:
        x0, y0, x1, y1 = s["rect_cm"]
        if x0 <= 0 and x1 >= size:
            rects.append(unreal.Vector4(-far, y0, size + far, y1))
        elif y0 <= 0 and y1 >= size:
            rects.append(unreal.Vector4(x0, -far, x1, size + far))
        else:
            rects.append(unreal.Vector4(x0, y0, size + 9000 if x1 >= size else x1, y1))
    ROAD = D.eas.spawn_actor_from_class(unreal.load_class(None, "/Script/StringerWorld.StringerRoad"), unreal.Vector(0, 0, 0))
    ROAD.set_actor_label("road")
    ROAD.set_editor_property("rects", rects)
    ROAD.set_editor_property("craters", [unreal.Vector(x, y, r) for x, y, r in CRATERS])
    ROAD.set_editor_property("surface", D.road_material())       # asphalt with the dirt in it (D68)
    ROAD.set_editor_property("earth", mats["dirt"])
    mk = next(s for s in m["streets"] if s["name"] == "market_rd")["rect_cm"]
    ROAD.set_editor_property("banks", [unreal.Vector4(mk[0], y - 230, mk[2], y + 230) for y in BANKS_Y(size)])
    ROAD.rebuild()
    c = m["zones"]["checkpoint"]
    G.log(f"road: {len(rects)} streets; crown at the crossing {ROAD.height_at(c[0], c[1]):.1f} cm, mid main street {ROAD.height_at(4000, c[1]):.1f}, "
          f"its gutter {ROAD.height_at(4000, 9010):.1f}, a crater's middle {ROAD.height_at(CRATERS[0][0], CRATERS[0][1]):.1f}")


def group(actors, x, y):
    """Several parts that are one thing (a car, a bus): settle() moves them together, by where the thing stands."""
    for a in actors:
        a.set_editor_property("tags", [unreal.Name(f"grp:{x:.0f}:{y:.0f}")])


def raised(m, x, y):
    """Is (x, y) on a pavement or in the courtyard, and not under a building?"""
    if any(r[0] - 1 < x < r[2] + 1 and r[1] - 1 < y < r[3] + 1 for r in (b["rect_cm"] for b in m["buildings"])):
        return False
    return any(r[0] <= x <= r[2] and r[1] <= y <= r[3] for r in RAISED)


def pavements(mats, m):
    """Pavements as a ring of slabs round each building, 12 cm above the road, and the courtyard at the same height.
    Tagged, so the game can find them: the sim's street is flat, and feet are lifted onto these when drawn."""
    def slab(r, label):
        a = rect_box(mats, "concrete", r, -6, 3 + KERB, label=label)
        a.set_editor_property("tags", [unreal.Name("StringerGround")])
        RAISED.append(tuple(r))
    for b in m["buildings"]:
        x0, y0, x1, y1 = b["rect_cm"]
        slab((x0 - 440, y1, x1 + 440, y1 + 440), b["name"] + "_pavement_n")
        slab((x0 - 440, y0 - 440, x1 + 440, y0), b["name"] + "_pavement_s")
        slab((x0 - 440, y0, x0, y1), b["name"] + "_pavement_w")
        slab((x1, y0, x1 + 440, y1), b["name"] + "_pavement_e")
    for c in m.get("courtyards", []):
        slab(c["rect_cm"], c["name"])


def kerbs(mats, m):
    """Kerb stones wherever a pavement's edge meets lower ground: a metre and a half each, a few gone, a few lying in the road."""
    n = gone = 0
    for b in m["buildings"]:
        x0, y0, x1, y1 = (b["rect_cm"][0] - 440, b["rect_cm"][1] - 440, b["rect_cm"][2] + 440, b["rect_cm"][3] + 440)
        for ax, ay, bx, by, nx, ny in ((x0, y1, x1, y1, 0, 1), (x0, y0, x1, y0, 0, -1), (x1, y0, x1, y1, 1, 0), (x0, y0, x0, y1, -1, 0)):
            length = abs(bx - ax) + abs(by - ay)
            k = 0
            while k * 150 < length:
                t = min(k * 150 + 75, length - 1)
                k += 1
                px, py = ax + (t if bx != ax else 0), ay + (t if by != ay else 0)
                ox, oy = px + nx * 25, py + ny * 25
                if raised(m, ox, oy) or any(r[0] <= ox <= r[2] and r[1] <= oy <= r[3] for r in (o["rect_cm"] for o in m["buildings"])):
                    continue        # the next pavement carries on from here: no edge
                roll = RG.random()
                if roll < 0.035:
                    gone += 1
                    continue
                size = (148 if ny else 15, 15 if ny else 148, 22)
                if roll < 0.07:     # knocked out, lying in the road
                    a = D.box(mats["old"], (px + nx * RG.uniform(40, 160), py + ny * RG.uniform(40, 160), 9), size, yaw=RG.uniform(-50, 50), roll=RG.uniform(-12, 12))
                else:
                    a = D.box(mats["old"], (px - nx * 7.5, py - ny * 7.5, 5 + KERB), size, yaw=RG.uniform(-0.8, 0.8))
                a.set_editor_property("tags", [unreal.Name("StringerKerb")])
                n += 1
    G.log(f"kerbs: {n} stones, {gone} gaps")


def relief(mats, m, size):
    """What stops a road being a plane (D57): shell craters with thrown-up rims, strips where the asphalt is down to its
    base, worn paint, manholes and drains, dirt drifted against the kerbs, flagstones heaved or missing, earth banks
    across the streets where they leave the block. Visual, except that the craters are in the map's props."""
    S = D.stains()
    water = D.puddle_material()
    counts = {}

    def note(kind, n=1):
        counts[kind] = counts.get(kind, 0) + n

    streets = {s["name"]: s["rect_cm"] for s in m["streets"]}
    main_st, market = streets["main_st"], streets["market_rd"]
    ix = m["intersection"]["rect_cm"]

    def mound(mat, x, y, sx, sy, sz, yaw):
        return D.place(D.SPHERE, mat, (x, y, 2.0), (sx, sy, sz), yaw=yaw)

    # Shell craters: a rim of thrown earth and broken road, a burnt hollow, slabs of asphalt lying where they landed.
    for k, (cx, cy, rr) in enumerate(CRATERS):
        for i in range(RG.randint(40, 55)):
            a = RG.uniform(0, 6.283)
            d = rr * RG.uniform(0.95, 1.45)
            put(RM.choice(BITS + CHUNKS), cx + math.cos(a) * d, cy + math.sin(a) * d, s=RM.uniform(1.0, 2.6), pitch=RM.uniform(-25, 25), kind="crater debris")
        D.ground_stain(S["soot"], cx, cy, rr * 5, rr * 5)
        D.ground_stain(S["oil"], cx, cy, rr * 1.7, rr * 1.7)
        if k % 2 == 0:
            D.ground_stain(water, cx, cy, rr * 1.1, rr * 1.2, RG.uniform(0, 180), z=3.4)
        for i in range(RG.randint(14, 22)):
            a, d = RG.uniform(0, 6.283), rr * RG.uniform(0.9, 3.2)
            chunk(cx + math.cos(a) * d, cy + math.sin(a) * d, big=0.8, kind="crater debris")
        note("crater")
    # Where the top course has gone: ragged strips of the road's base, a finger's depth proud so they catch the light.
    for _ in range(34):
        x0, y0, x1, y1 = RG.choice(list(streets.values()))
        x, y = RG.uniform(x0 + 150, x1 - 150), RG.uniform(y0 + 150, y1 - 150)
        if ix[0] - 100 < x < ix[2] + 100 and ix[1] - 100 < y < ix[3] + 100:
            continue
        for i in range(RG.randint(1, 3)):       # stains, so they lie on the crown whatever its slope
            D.ground_stain(S["base"], x + RG.uniform(-120, 120), y + RG.uniform(-120, 120), RG.uniform(200, 620), RG.uniform(160, 460), RG.uniform(0, 180))
        note("worn patch")
    # Paint: a centre line in dashes and bars at the crossing, most of it worn away.
    def bar(x, y, lx, ly):
        if RG.random() < 0.3:
            return
        D.ground_stain(S["paint"], x, y, lx, ly)      # a stain: the noise in it is the wear, and it follows the crown
        note("paint")
    for x in range(-5800, int(size) + 5800, 900):
        if not ix[0] - 500 < x < ix[2] + 500:
            bar(x, (main_st[1] + main_st[3]) / 2.0, 300, 12)
    for y in range(-5800, int(size) + 5800, 900):
        if not ix[1] - 500 < y < ix[3] + 500:
            bar((market[0] + market[2]) / 2.0, y, 12, 300)
    for k in range(9):
        o = ix[0] + 190 + k * 200
        bar(o, ix[1] - 260, 50, 300)
        bar(o, ix[3] + 260, 50, 300)
        bar(ix[0] - 260, o - ix[0] + ix[1], 300, 50)
        bar(ix[2] + 260, o - ix[0] + ix[1], 300, 50)
    # Ironwork: manhole covers in the road, drain grates at the kerb foot.
    for _ in range(16):
        x0, y0, x1, y1 = RG.choice(list(streets.values()))
        x, y = RG.uniform(x0 + 300, x1 - 300), RG.uniform(y0 + 300, y1 - 300)
        D.place(D.CYL, mats["old"], (x, y, 2.2), (0.86, 0.86, 0.012))
        D.place(D.CYL, mats["rust"], (x, y, 2.5), (0.66, 0.66, 0.014))
        if RG.random() < 0.15:      # the cover gone: a black hole with the lid beside it
            D.place(D.CYL, mats["dark"], (x, y, 2.9), (0.6, 0.6, 0.01))
            D.place(D.CYL, mats["rust"], (x + RG.uniform(60, 110), y + RG.uniform(-60, 60), 6), (0.66, 0.66, 0.04), pitch=RG.uniform(4, 9))
        note("manhole")
    for sname, r in streets.items():
        along_x = (r[2] - r[0]) > (r[3] - r[1])
        t = (r[0] if along_x else r[1]) + 700.0
        while t < (r[2] if along_x else r[3]) - 300:
            for edge in ((r[1], 1), (r[3], -1)) if along_x else ((r[0], 1), (r[2], -1)):
                x, y = (t, edge[0] + edge[1] * 20) if along_x else (edge[0] + edge[1] * 20, t)
                if not (ix[0] < x < ix[2] or ix[1] < y < ix[3]):
                    D.box(mats["dark"], (x, y, 2.4), (52, 30, 0.8) if along_x else (30, 52, 0.8))
                    for j in range(5):
                        D.box(mats["rust"], (x - 22 + j * 11, y, 2.9) if along_x else (x, y - 22 + j * 11, 2.9), (4, 32, 1) if along_x else (32, 4, 1))
                    note("drain")
            t += RG.uniform(2200, 3000)
    # Dirt and sand drifted along the foot of the kerbs, and banked against things left in the road.
    n = 0
    for _ in range(400):
        if n >= 90:
            break
        b = RG.choice(m["buildings"])
        x0, y0, x1, y1 = (b["rect_cm"][0] - 440, b["rect_cm"][1] - 440, b["rect_cm"][2] + 440, b["rect_cm"][3] + 440)
        ax, ay, bx, by, nx, ny = RG.choice(((x0, y1, x1, y1, 0, 1), (x0, y0, x1, y0, 0, -1), (x1, y0, x1, y1, 1, 0), (x0, y0, x0, y1, -1, 0)))
        t = RG.uniform(0, abs(bx - ax) + abs(by - ay))
        px, py = ax + (t if bx != ax else 0) + nx * RG.uniform(15, 45), ay + (t if by != ay else 0) + ny * RG.uniform(15, 45)
        if raised(m, px, py) or any(r[0] <= px <= r[2] and r[1] <= py <= r[3] for r in (o["rect_cm"] for o in m["buildings"])):
            continue
        mound(mats["dirt"], px, py, RG.uniform(1.6, 4.2), RG.uniform(0.5, 1.0), RG.uniform(0.05, 0.13), (0 if ny else 90) + RG.uniform(-6, 6))
        if RG.random() < 0.5:
            D.weeds(px - 60, px + 60, py - 20, py + 20, 1)
        n += 1
    note("kerb drift", n)
    # Flagstones: some heaved up at a corner, some gone to the dirt under them. Built at the old height; settle() lifts them.
    flags = 0
    for x, y, nx, ny, b in wall_points(m, 70, margin=200, rng=RG):
        px, py = x + nx * RG.uniform(70, 370), y + ny * RG.uniform(70, 370)
        if not raised(m, px, py):
            continue
        if RG.random() < 0.45:
            D.box(mats["dirt"], (px, py, 3.3), (RG.uniform(90, 230), RG.uniform(90, 230), 1.4), yaw=RG.choice((0, 0, 90)))
            if RG.random() < 0.6:
                D.weeds(px - 50, px + 50, py - 50, py + 50, 2)
        else:
            D.box(mats["pave"], (px, py, 5.5), (RG.uniform(80, 130), RG.uniform(80, 130), 7), pitch=RG.uniform(-7, 7), roll=RG.uniform(-7, 7), yaw=RG.choice((0, 0, 90)) + RG.uniform(-4, 4))
        flags += 1
    note("flagstone", flags)
    # Earth banks pushed across the market road past both ends of the block: where a street stops being anyone's.
    for by_ in BANKS_Y(size):       # the bank itself is part of the road's surface (road()); this is what lies on it
        D.rubble_pile(mats, (market[0] + market[2]) / 2.0, by_ + (220 if by_ < 0 else -220), 600, 16)
        D.shrubs(market[0], market[2], by_ - 150, by_ + 150, 5)
        note("earth bank")
    G.log("relief: " + ", ".join(f"{v} {k}" for k, v in sorted(counts.items())))


def settle(m):
    """Everything was placed for a flat block. Whatever stands or lies on a pavement or in the courtyard goes up with it."""
    up = on_road = 0
    for a in D.eas.get_all_level_actors():
        if a.actor_has_tag("StringerGround") or a.actor_has_tag("StringerKerb"):
            continue
        if isinstance(a, (unreal.StaticMeshActor, unreal.SkeletalMeshActor)):
            org, ext = a.get_actor_bounds(False)
            if max(ext.x, ext.y) > 1500:
                continue
            x, y, low = org.x, org.y, org.z - ext.z
        elif isinstance(a, (unreal.DecalActor, unreal.Emitter, unreal.PointLight)):
            loc = a.get_actor_location()
            x, y, low = loc.x, loc.y, loc.z - 105       # so the same limits read as 150 and 355 for these
        else:
            continue
        for t in a.tags:
            t = str(t)
            if t.startswith("grp:"):
                x, y = float(t.split(":")[1]), float(t.split(":")[2])
                low = 0
        if raised(m, x, y):
            if low <= 45:       # above that it hangs on a wall, and walls didn't move
                a.add_actor_world_offset(unreal.Vector(0, 0, KERB), False, False)
                up += 1
        elif low <= 250:        # nothing on a road hangs from anything but the wires, which are higher
            h = ROAD.height_at(x, y)
            if abs(h) > 0.05:
                a.add_actor_world_offset(unreal.Vector(0, 0, h), False, False)
                on_road += 1
    G.log(f"settle: {up} things lifted {KERB} cm onto the pavements, {on_road} seated on the road's crown and dips")


RD = random.Random(1959)        # the D59 pass's own stream
BUSY = ("b1_fourstorey", "sw_block_n", "se_block", "nw_block_e")


def walls(m):
    """Every outer wall of every building: (building, ax, ay, bx, by, nx, ny, length, bays)."""
    for b in m["buildings"]:
        x0, y0, x1, y1 = b["rect_cm"]
        for ax, ay, bx, by, nx, ny in ((x0, y1, x1, y1, 0, 1), (x0, y0, x1, y0, 0, -1), (x1, y0, x1, y1, 1, 0), (x0, y0, x0, y1, -1, 0)):
            length = abs(bx - ax) + abs(by - ay)
            yield b, ax, ay, bx, by, nx, ny, length, max(1, int(length // (340 if b["name"] in BUSY else 400)))


def detail(mats, m, size):
    """The small things a street has that a set does not (D59): rainwater pipes and cable runs on the fronts, a band
    over the shops and a cornice under the parapet, boards across doors, notices pasted up, blankets in windows,
    sandbags in ground-floor windows, washing strung across the lane, street lamps, bins, benches, shelters, a phone
    box, tanks and huts on the roofs, and at the posts what men who stand there all day leave: crates, chairs, a
    kettle, bedrolls, spent cases. Visual only: nothing here is in the sim."""
    S = D.stains()
    counts = {}

    def note(kind, n=1):
        counts[kind] = counts.get(kind, 0) + n

    def inside(x, y):
        return any(r[0] + 5 < x < r[2] - 5 and r[1] + 5 < y < r[3] - 5 for r in (o["rect_cm"] for o in m["buildings"]))

    def at(ax, ay, bx, by, t):
        return ax + (t if bx != ax else 0), ay + (t if by != ay else 0)

    pipe = D.plain("M_PipePaint", (0.075, 0.07, 0.06), 0.7, 0.3)
    stone = mats["old"]
    paper = D.plain("M_Notice2", (0.27, 0.25, 0.20), 0.9, 0.1)
    brass = D.plain("M_Brass", (0.42, 0.30, 0.10), 0.35, 0.6)
    olive = D.plain("M_KitOlive", (0.07, 0.085, 0.05), 0.8, 0.2)
    wood = D.plain("M_Plywood", (0.30, 0.22, 0.12), 0.85, 0.2)
    plank = D.plain("M_Plank", (0.20, 0.15, 0.09), 0.9, 0.15)
    tin = D.plain("M_Tin", (0.22, 0.22, 0.21), 0.45, 0.5)
    lampgrey = D.plain("M_LampPost", (0.10, 0.11, 0.10), 0.6, 0.4)
    wash = [D.plain("M_WashWhite", (0.55, 0.54, 0.50), 0.95, 0.1), D.plain("M_WashWhite", (0.55, 0.54, 0.50), 0.95, 0.1),
            D.plain("M_WashBlue", (0.10, 0.16, 0.28), 0.95, 0.1), D.plain("M_WashRed", (0.30, 0.07, 0.06), 0.95, 0.1),
            D.plain("M_WashGrey", (0.20, 0.20, 0.19), 0.95, 0.1), D.plain("M_WashOchre", (0.36, 0.26, 0.10), 0.95, 0.1)]
    blanket = [D.plain("M_BlanketGrey", (0.13, 0.13, 0.12), 0.98, 0.05), D.plain("M_BlanketBrown", (0.16, 0.11, 0.07), 0.98, 0.05),
               D.plain("M_BlanketCheck", (0.20, 0.08, 0.07), 0.98, 0.05)]
    sacks = [D.plain("M_Burlap", (0.30, 0.25, 0.17), 0.95, 0.1), D.plain("M_SackPale", (0.46, 0.44, 0.38), 0.95, 0.1)]
    door = next(l for l in m["links"] if l["kind"] == "door")["a_pos"]

    # 1. The fronts. A band over the shops and a cornice under the parapet, the length of every wall; rainwater pipes
    # down the piers between bays, a quarter of them broken off; cable strung from pier to pier; boards across some doors.
    for b, ax, ay, bx, by, nx, ny, length, bays in walls(m):
        h = b["height_cm"]
        mx, my = (ax + bx) / 2.0, (ay + by) / 2.0
        if inside(mx + nx * 30, my + ny * 30):
            continue        # the whole wall is against the next wing
        if h > 500:
            D.box(stone, (mx + nx * 4, my + ny * 4, 404), (length + 14, 9, 13) if ny else (9, length + 14, 13))
            note("string course")
        D.box(stone, (mx + nx * 7, my + ny * 7, h + m["parapet_cm"] - 12), (length + 26, 15, 16) if ny else (15, length + 26, 16))
        D.box(stone, (mx + nx * 3.5, my + ny * 3.5, h + m["parapet_cm"] - 27), (length + 12, 8, 12) if ny else (8, length + 12, 12))
        note("cornice")
        cable_left = RD.randint(3, 9) if (length > 1500 and RD.random() < 0.6) else 0
        cz = RD.uniform(415, 455)
        for i in range(1, bays):
            t = i * length / bays
            px, py = at(ax, ay, bx, by, t)
            if inside(px + nx * 30, py + ny * 30):
                continue
            if RD.random() < 0.2:
                ox, oy = px + nx * 9, py + ny * 9
                top = h + m["parapet_cm"] - 35
                D.box(pipe, (ox, oy, top + 8), (24, 18, 20) if ny else (18, 24, 20))
                if RD.random() < 0.25:      # broken off: the wall below is stained, the length lies where it fell
                    brk = RD.uniform(170, min(360, top - 60))
                    D.rod(pipe, (ox, oy, brk), (ox, oy, top), 9)
                    D.wall_stain(S["rust_run"], px, py, brk - 90, nx, ny, 55, 190)
                    a = RD.uniform(0, 6.283)
                    fx, fy = px + nx * RD.uniform(60, 200), py + ny * RD.uniform(60, 200)
                    D.rod(pipe, (fx, fy, 8), (fx + math.cos(a) * 150, fy + math.sin(a) * 150, 8), 9)
                    low = brk
                    note("broken pipe")
                else:
                    D.rod(pipe, (ox, oy, 22), (ox, oy, top), 9)
                    D.rod(pipe, (ox, oy, 24), (ox + nx * 14, oy + ny * 14, 8), 9)
                    low = 22
                    note("rainwater pipe")
                z = top - 60
                while z > low + 40:
                    D.box(pipe, (px + nx * 5, py + ny * 5, z), (14, 10, 3) if ny else (10, 14, 3))
                    z -= RD.uniform(170, 230)
            if cable_left > 0 and h > 500:
                qx, qy = at(ax, ay, bx, by, min(length, t + length / bays))
                a0, a1 = (px + nx * 4, py + ny * 4, cz), (qx + nx * 4, qy + ny * 4, cz)
                mid = ((a0[0] + a1[0]) / 2.0, (a0[1] + a1[1]) / 2.0, cz - RD.uniform(8, 22))
                D.rod(mats["wire"], a0, mid, 1.3)
                D.rod(mats["wire"], mid, a1, 1.3)
                if cable_left == 1 or RD.random() < 0.15:
                    D.box(tin, (a0[0] + nx * 2, a0[1] + ny * 2, cz + 4), (22, 9, 28) if ny else (9, 22, 28))
                cable_left -= 1
                note("cable span")
        for i in range(bays):
            px, py = at(ax, ay, bx, by, (i + 0.5) * length / bays)
            if inside(px + nx * 30, py + ny * 30) or (b["name"] == "b1_fourstorey" and math.hypot(px - door[0], py - door[1]) < 300):
                continue
            r = RD.random()
            if r < 0.1:         # two boards nailed across
                for tilt in (RD.uniform(22, 38), -RD.uniform(22, 38)):
                    if ny:
                        D.box(plank, (px + RD.uniform(-15, 15), py + ny * 5, RD.uniform(170, 230)), (RD.uniform(260, 320), 3, 15), pitch=tilt)
                    else:
                        D.box(plank, (px + nx * 5, py + RD.uniform(-15, 15), RD.uniform(170, 230)), (3, RD.uniform(260, 320), 15), roll=tilt)
                note("boarded front")
            elif r < 0.16 and b["name"] in BUSY:     # sandbags stacked in a ground-floor opening, to the sill and over
                for row in range(RD.randint(3, 5)):
                    for k in range(4):
                        o = (k - 1.5) * 54 + (27 if row % 2 else 0)
                        bag(px - ny * o + nx * 30, py + nx * o + ny * 30, row, (0 if ny else 90) + RD.uniform(-7, 7))
                note("sandbagged window")
            floors_n = int((h - 400) // 300)
            for f in range(floors_n):
                if RD.random() < 0.05 and not breached(px, py, 400 + f * (h - 400) / floors_n + 185):      # a blanket hung inside
                    zc = 400 + f * (h - 400) / floors_n + 185
                    D.box(RD.choice(blanket), (px - nx * 16, py - ny * 16, zc + 12), (130, 2, 160) if ny else (2, 130, 160))
                    note("blanket in a window")
    # 2. Notices pasted up at head height, in patches, some half torn away.
    for x, y, nx, ny, b in wall_points(m, 12, margin=200, rng=RD):
        for k in range(RD.randint(1, 3)):
            o, z = RD.uniform(-90, 90), RD.uniform(105, 215)
            w, hh = RD.uniform(20, 32), RD.uniform(14, 44)
            if ny:
                D.box(paper, (x + o, y + ny * 0.8, z), (w, 0.5, hh), pitch=RD.uniform(-5, 5))
            else:
                D.box(paper, (x + nx * 0.8, y + o, z), (0.5, w, hh), roll=RD.uniform(-5, 5))
            note("notice")
    # 3. Washing across the lane and the courtyard: it is still someone's home.
    lane = next(s for s in m["streets"] if s["name"] == "lane")["rect_cm"]
    court = next(c for c in m.get("courtyards", []) if c["name"] == "courtyard")["rect_cm"]
    lines = [((x, lane[1] - 500, RD.uniform(400, 460)), (x + RD.uniform(-120, 120), lane[3] + 500, RD.uniform(400, 460)))
             for x in (lane[0] + 1300, lane[0] + 2800, lane[0] + 5300, lane[0] + 6000, lane[0] + 7600)]
    lines += [((x, court[1], 430), (x + RD.uniform(-80, 80), court[3], 440)) for x in (court[0] + 700, court[2] - 600)]
    for a, c in lines:
        n = 12
        pts = [(a[0] + (c[0] - a[0]) * i / n, a[1] + (c[1] - a[1]) * i / n, a[2] + (c[2] - a[2]) * i / n - 42 * (1 - (2.0 * i / n - 1) ** 2)) for i in range(n + 1)]
        # The scanned rope with clothes on it is 546 cm long and hangs from its far end back along -Y: as many as fit, end to
        # end in the middle of the span, plain wire to the walls.
        span = c[1] - a[1]
        k_n = int(span // 546)
        y0 = a[1] + (span - k_n * 546) / 2.0
        z0 = (a[2] + c[2]) / 2.0 - 30
        D.rod(mats["wire"], a, (a[0], y0, z0), 1.0)
        D.rod(mats["wire"], (a[0], y0 + k_n * 546, z0), c, 1.0)
        for k in range(k_n):
            if RD.random() < 0.25:
                D.rod(mats["wire"], (a[0], y0 + k * 546, z0), (a[0], y0 + (k + 1) * 546, z0), 1.0)
                continue
            mesh = unreal.load_asset(WL + RD.choice(("Rope_With_Cloths_02a", "Rope_With_Cloths_02b")))
            D.place(mesh, None, (a[0], y0 + (k + 1) * 546, z0), (1, 1, 1))
            note("washing")
        note("washing line")
    # 4. Street lamps along both through streets, dead; a few knocked out of true.
    main_st = next(s for s in m["streets"] if s["name"] == "main_st")["rect_cm"]
    market = next(s for s in m["streets"] if s["name"] == "market_rd")["rect_cm"]
    spots = [(x, main_st[1] - 95, 0, 1) for x in range(2200, int(size), 2400)] + [(x, main_st[3] + 95, 0, -1) for x in range(1000, int(size), 2400)]
    spots += [(market[0] - 95, y, 1, 0) for y in range(2200, int(size), 2400)] + [(market[2] + 95, y, -1, 0) for y in range(1000, int(size), 2400)]
    for x, y, tx, ty in spots:
        if not raised(m, x, y):
            continue
        lean = RD.choice((0, 0, 0, 0, 60, 140))
        la = RD.uniform(0, 6.283)
        top = (x + math.cos(la) * lean, y + math.sin(la) * lean, 760)
        D.box(lampgrey, (x, y, 30), (26, 26, 60))
        D.rod(lampgrey, (x, y, 0), top, 11)
        end = (top[0] + tx * 170, top[1] + ty * 170, top[2] + 45)
        D.rod(lampgrey, top, end, 7)
        D.box(lampgrey, (end[0] + tx * 20, end[1] + ty * 20, end[2] - 4), (26 if ty else 62, 62 if ty else 26, 11))
        if RD.random() < 0.6:       # the glass is out and on the pavement
            for k in range(6):
                D.box(mats["glass"], (end[0] + RD.uniform(-70, 70), end[1] + RD.uniform(-70, 70), 3.7), (RD.uniform(4, 12), RD.uniform(3, 9), 0.7), yaw=RD.uniform(0, 180))
        note("street lamp")
    # 5. Against the walls: bins, benches, a phone box; at the kerb, two shelters.
    for x, y, nx, ny, b in wall_points(m, 12, margin=250, rng=RD):
        px, py = x + nx * 55, y + ny * 55
        if RD.random() < 0.3:
            put(WL + "Barrel_Damaged_01a", px + nx * 40, py + ny * 40, pitch=90, kind="bin")
            put(WL + RD.choice(("Garbage_Pile_Small_01a", "Garbage_Pile_large_01b")), px + nx * 110, py + ny * 110, kind="garbage pile")
        else:
            put(WL + RD.choice(("Barrel_Opened_01a", "Barrel_Damaged_01a1", "Barrel_Closed_01a")), px, py, kind="bin")
        note("bin")
    for x, y, nx, ny, b in wall_points(m, 7, margin=350, rng=RD):
        px, py = x + nx * 50, y + ny * 50
        put(WL + "Bench_01a", px, py, yaw=(0 if ny else 90) + RD.uniform(-6, 6), kind="bench")       # the scanned bench is 204 cm along its X
        note("bench")
    for x, y, nx, ny, b in wall_points(m, 2, margin=500, rng=RD, names=BUSY):
        px, py = x + nx * 58, y + ny * 58
        for sx_ in (-1, 1):
            for sy_ in (-1, 1):
                D.box(lampgrey, (px + sx_ * 44, py + sy_ * 44, 115), (6, 6, 230))
        D.box(lampgrey, (px, py, 233), (100, 100, 8))
        D.box(lampgrey, (px, py, 4), (100, 100, 6))
        D.box(lampgrey, (px - nx * 44, py - ny * 44, 115), (94, 3, 222) if ny else (3, 94, 222))
        D.box(mats["glass"], (px - ny * 45, py + nx * 45, 150), (2, 86, 150) if ny else (86, 2, 150))
        D.box(mats["dark"], (px - nx * 36, py - ny * 36, 135), (30, 12, 40) if ny else (12, 30, 40))
        D.rod(mats["wire"], (px - nx * 30, py - ny * 30, 120), (px - nx * 22 + RD.uniform(-10, 10), py - ny * 22 + RD.uniform(-10, 10), 55), 1.6)      # the handset hanging
        for k in range(14):
            D.box(mats["glass"], (px + RD.uniform(-110, 110), py + RD.uniform(-110, 110), 3.7), (RD.uniform(4, 14), RD.uniform(3, 10), 0.7), yaw=RD.uniform(0, 180))
        note("phone box")
    for x, y, ty in ((15600, main_st[3] + 150, -1), (5200, main_st[1] - 150, 1)):       # ty: which way the street lies
        for sx_ in (-150, 0, 150):
            D.box(lampgrey, (x + sx_, y - ty * 50, 115), (6, 6, 230))
        for sx_ in (-150, 150):
            D.box(lampgrey, (x + sx_, y + ty * 50, 115), (6, 6, 230))
        D.box(lampgrey, (x, y, 233), (320, 125, 7), roll=3 * ty)
        D.box(mats["glass"], (x - 75, y - ty * 50, 130), (144, 2, 170))        # one pane of the back still in
        D.rod(lampgrey, (x - 150, y - ty * 50, 45), (x + 150, y - ty * 50, 45), 4)
        D.box(plank, (x, y - ty * 28, 47), (260, 34, 5))
        for sx_ in (-110, 110):
            D.box(lampgrey, (x + sx_, y - ty * 28, 23), (6, 34, 44))
        D.rod(lampgrey, (x + 190, y + ty * 40, 0), (x + 190, y + ty * 40, 250), 6)
        D.box(D.plain("M_SignCream", (0.42, 0.38, 0.28), 0.8, 0.2), (x + 190, y + ty * 40, 228), (40, 2, 40))
        for k in range(22):
            D.box(mats["glass"], (x + RD.uniform(0, 150), y - ty * 50 + RD.uniform(-70, 70), 3.7), (RD.uniform(4, 14), RD.uniform(3, 10), 0.7), yaw=RD.uniform(0, 180))
        note("shelter")
    # 6. Roofs: tanks on frames, stair huts, vent pipes.
    for b in m["buildings"]:
        if b["name"] in ("ne_warehouse", "b1_fourstorey"):
            continue
        x0, y0, x1, y1 = b["rect_cm"]
        h = b["height_cm"] + 3
        if min(x1 - x0, y1 - y0) < 900:
            continue
        for k in range(RD.randint(0, 2)):
            x, y = RD.uniform(x0 + 300, x1 - 300), RD.uniform(y0 + 300, y1 - 300)
            for sx_ in (-1, 1):
                for sy_ in (-1, 1):
                    D.rod(mats["rust"], (x + sx_ * 55, y + sy_ * 55, h), (x + sx_ * 48, y + sy_ * 48, h + 70), 6)
            D.place(D.CYL, mats["rust"], (x, y, h + 150), (1.5, 1.5, 1.6))
            D.rod(mats["rust"], (x + 70, y, h + 80), (x + 70, y, h), 5)
            note("roof tank")
        if RD.random() < 0.7:
            x, y = RD.uniform(x0 + 350, x1 - 350), RD.uniform(y0 + 350, y1 - 350)
            D.box(mats["block"], (x, y, h + 110), (260, 210, 220))
            D.box(mats["old"], (x, y, h + 224), (290, 240, 9))
            D.box(mats["dark"], (x + 131, y, h + 100), (2, 86, 196))
            note("stair hut")
        for k in range(RD.randint(2, 5)):
            x, y = RD.uniform(x0 + 150, x1 - 150), RD.uniform(y0 + 150, y1 - 150)
            top = RD.uniform(60, 150)
            D.rod(mats["rust"], (x, y, h), (x, y, h + top), RD.uniform(9, 18))
            D.place(D.CYL, mats["rust"], (x, y, h + top + 4), (0.3, 0.3, 0.05))
            note("vent pipe")
    # 7. The posts. What men who stand somewhere all day bring to it and leave on it.
    cx, cy = m["zones"]["checkpoint"]

    def crate(x, y, z=3.5, yaw=0.0):
        put(WL + "Chest_01a", x, y, z=z, yaw=yaw, s=0.55, kind="chest")
        note("ammunition crate")

    def chair(x, y, yaw, over=False):
        put(WL + "Stool_01a", x, y, yaw=yaw, roll=90 if over else 0, s=0.75, kind="stool")
        note("chair")

    def bedroll(x, y, yaw):
        put(WL + RD.choice(("Rag_Pile_01a", "Rag_Pile_01b")), x, y, yaw=yaw, kind="bedding")
        note("bedroll")

    def cases(x, y, n, r):
        for k in range(n):
            a, d = RD.uniform(0, 6.283), r * RD.random() ** 0.6
            D.place(D.CYL, brass, (x + math.cos(a) * d, y + math.sin(a) * d, 3.3), (0.012, 0.012, 0.042), pitch=90, yaw=RD.uniform(0, 180))
        note("spent case", n)

    posts = [(cx - 900, cy - 540), (cx - 760, cy + 480), (cx + 900, cy - 540), (cx + 900, cy + 540),
             (m["zones"]["militia_post"][0] - 580, m["zones"]["militia_post"][1] + 100), (m["zones"]["militia_post"][0] + 580, m["zones"]["militia_post"][1] - 100)]
    for k, (x, y) in enumerate(posts):
        cases(x + RD.uniform(-40, 40), y + RD.uniform(-40, 40), RD.randint(30, 55), 110)
        if k % 2 == 0:
            crate(x - 70, y + 90, yaw=RD.uniform(-20, 20))
            crate(x - 66, y + 92, z=31, yaw=RD.uniform(-20, 20))
            crate(x + 10, y + 120, yaw=RD.uniform(60, 110))
        else:
            bedroll(x + 60, y - 90, RD.uniform(0, 180))
            bedroll(x + 95, y - 60, RD.uniform(0, 180))
            put(WL + "LyingCloth_01a", x + 20, y - 110, s=0.6, kind="bedding")
            put(WL + "Bunk_01a", x + 150, y - 150, yaw=RD.uniform(0, 180), kind="bunk")
    # the fire at the checkpoint has people round it: two chairs, one over, a crate for a table, a kettle and mugs
    fx, fy = cx - 880, cy + 620
    chair(fx - 95, fy - 60, 10)
    chair(fx + 30, fy - 115, 95)
    chair(fx + 125, fy - 40, 200, over=True)
    put(WL + "Table_01a", fx - 20, fy - 150, yaw=15, kind="table")
    put(WL + "Kettle_01a", fx - 35, fy - 150, z=3.5 + 90, yaw=40, kind="kettle")
    for k in range(3):
        put(WL + RD.choice(("Metal_Cup_01a", "Metal_Cup_01b", "Metal_Cup_01c")), fx - 20 + RD.uniform(-25, 40), fy - 150 + RD.uniform(-25, 25), z=3.5 + 90, kind="cup")
    put(WL + "Firewood_Small_01b", fx + 150, fy + 10, kind="firewood")
    put(WL + "Metal_Bucket_01a", fx - 120, fy - 110, kind="bucket")
    note("kettle and mugs")
    # where the army forms up: crates and fuel at the kerb, a stretcher against the wall
    ax_, ay_ = m["zones"]["army_staging"]
    for k in range(5):
        crate(market[0] + 60 + RD.uniform(-10, 10), ay_ - 220 + k * 75, yaw=90 + RD.uniform(-12, 12))
    for k in range(4):
        jerrycan(olive, tin, market[0] + 130 + RD.uniform(-8, 8), ay_ + 220 + k * 30, RD.uniform(-20, 20))
        note("fuel can")
    wx = next(b for b in m["buildings"] if b["name"] == "sw_block_s")["rect_cm"][2]
    for o in (-28, 28):
        D.rod(plank, (wx + 60, ay_ - 400 + o, 3), (wx + 8, ay_ - 400 + o, 210), 4)
    D.box(blanket[0], (wx + 36, ay_ - 400, 105), (3, 54, 170), pitch=-14)
    note("stretcher")
    G.log("detail: " + ", ".join(f"{v} {k}" for k, v in sorted(counts.items())))


def bag(x, y, row, yaw):
    """One filled sack in a wall (D60): the scanned bag at half size, which is a sandbag's."""
    if WL + "Bag_01a" not in _MESH:
        for p in BAGS3:
            _MESH[p] = unreal.load_asset(p)
    return D.place(_MESH[RM.choice(BAGS3)], None, (x, y, 3.0 + row * 16.5), (0.5, 0.5, 0.5), yaw=yaw + RM.choice((0, 180)), roll=RM.uniform(-3, 3))


RB = random.Random(1962)        # the D65 pass's own stream
# Shell holes that go through the wall (D65): building, side (0 north, 1 south, 2 east, 3 west), how far along that
# side's own run, radius. Each is centred on an upper window where the building has one. Not the tall building: people
# go inside it.
BREACHES = (
    ("nw_block_e", 1, 0.30, 150), ("nw_block_e", 2, 0.55, 125),
    ("se_block", 0, 0.25, 135), ("se_block", 3, 0.60, 120),
    ("court_w_wing", 1, 0.50, 150), ("court_n_wing", 1, 0.40, 130),
    ("sw_block_s", 2, 0.40, 140), ("sw_block_n", 0, 0.60, 85),
)
ROOM_W, ROOM_D = 400.0, 330.0   # the room behind a hole: along the wall, back from it
CORNER = ("nw_block_e", 470.0, 190.0)   # the blown corner (D66): building, the corner room's side, each hole's radius
HOLES = []                      # each hole's place in the world as (x, y, z, radius), noted by fronts()


def breached(x, y, z):
    """Is this point on a wall inside one of the holes? Nothing gets hung, boarded or painted there."""
    return any(math.hypot(math.hypot(x - h[0], y - h[1]), z - h[2]) < h[3] * 1.25 for h in HOLES)


def breaches_for(b):
    """This building's holes: {side: [(x along the wall, z, radius, half, phase, phase, floor z0, floor z1)]}."""
    out = {}
    x0, y0, x1, y1 = b["rect_cm"]
    h = b["height_cm"]
    for name, side, frac, r in BREACHES:
        if name != b["name"]:
            continue
        length = (x1 - x0) if side < 2 else (y1 - y0)
        count = max(1, int(length // (340 if name in BUSY else 400)))
        bay = length / count
        i = min(count - 1, max(0, int(frac * count)))
        xc = min(max((i + 0.5) * bay, INSET + ROOM_W / 2 + 20), length - INSET - ROOM_W / 2 - 20)
        floors_n = int((h - 400) // 300)
        if floors_n:
            fh = (h - 400) / floors_n
            z0, z1, zc = 400.0, 400.0 + fh, 400.0 + 90 + 95 + RB.uniform(-10, 35)
        else:                       # one storey, taller than its shops: the hole is in the plain wall above them
            z0, z1, zc = 400.0, float(h), (400.0 + h) / 2
        out.setdefault(side, []).append((xc, zc, float(r), r * 1.15 + 70, RB.uniform(0, 6.283), RB.uniform(0, 6.283), z0, z1))
    if b["name"] == CORNER[0]:      # its south-east corner: a hole in the east face and one in the south, into one room
        side_cm, r = CORNER[1], CORNER[2]
        for side, xc in ((2, (y1 - y0) - INSET - side_cm / 2), (1, INSET + side_cm / 2)):
            out.setdefault(side, []).append((xc, (400.0 + h) / 2 + 10, r, r * 1.15 + 70, RC.uniform(0, 6.283), RC.uniform(0, 6.283), 400.0, float(h), side_cm))
    return out


RC = random.Random(1966)        # the D66 pass's own stream


def corner_room(mats, b):
    """The room inside the blown corner (D66), in the world's own frame: gutted, its floor heaped with what came down,
    open to the street on two sides. Returns its cavity for core()."""
    x1, y0, h = b["rect_cm"][2], b["rect_cm"][1], float(b["height_cm"])
    side = CORNER[1]
    cx0, cy0, cx1, cy1, z0, z1 = x1 - INSET - side, y0 + INSET, x1 - INSET, y0 + INSET + side, 400.0, h
    plaster = D.plain("M_RoomPlaster", (0.17, 0.16, 0.14), 0.9, 0.1)
    sooty = D.plain("M_RoomSoot", (0.035, 0.032, 0.03), 0.95, 0.05)
    fx0, fy0, fx1, fy1 = cx0, y0 + 40, x1 - 40, cy1        # out to the back of both front walls
    D.box(mats["pave"], ((fx0 + fx1) / 2, (fy0 + fy1) / 2, z0 - 6), (fx1 - fx0, fy1 - fy0, 16))
    D.box(sooty, ((fx0 + fx1) / 2, (fy0 + fy1) / 2, z1 - 5), (fx1 - fx0, fy1 - fy0, 10))
    D.box(plaster, (cx0 + 2, (fy0 + fy1) / 2, (z0 + z1) / 2), (4, fy1 - fy0, z1 - z0))
    D.box(plaster, ((fx0 + fx1) / 2, cy1 - 2, (z0 + z1) / 2), (fx1 - fx0, 4, z1 - z0))
    D.box(sooty, (cx0 + 5, (fy0 + fy1) / 2, z1 - (z1 - z0) * 0.25), (2, fy1 - fy0 - 8, (z1 - z0) * 0.5))
    D.box(sooty, ((fx0 + fx1) / 2, cy1 - 5, z1 - (z1 - z0) * 0.25), (fx1 - fx0 - 8, 2, (z1 - z0) * 0.5))
    # a doorway in the back wall, dark, its door hanging; what the room had; what came down on it
    D.box(sooty, (cx0 + 5, cy1 - 130, z0 + 105), (3, 92, 210))
    D.box(mats["old"], (cx0 + 24, cy1 - 176, z0 + 103), (4, 88, 200), yaw=-28, roll=5)
    put(WL + "Bunk_01a", cx0 + 110, cy0 + 150, z=z0 + 2, yaw=RC.uniform(-10, 10), roll=10, kind="room")
    put(WL + "cabbinate_Large_01a", cx0 + 160, cy1 - 45, z=z0 + 2, yaw=90 + RC.uniform(-8, 8), kind="room")
    put(WL + "Stool_01a", cx0 + 250, cy1 - 150, z=z0 + 2, roll=90, s=0.75, kind="room")
    put(ub(RC.choice(("Ind_Rub_Pile_Concrete_M_01", "Ind_Rub_Pile_Concrete_M_05"))), cx1 - 150, cy0 + 150, z=z0 + 2, s=0.9, kind="room")
    for k in range(3):
        put(ub("Ind_Con_Beams_Ceiling_Concrete_Rough_01"), cx1 - 120 - k * 110 + RC.uniform(-30, 30), cy0 + 130 + k * 70 + RC.uniform(-30, 30), z=z0 + 4,
            yaw=RC.uniform(0, 180), pitch=RC.uniform(12, 30), kind="room")
    for _ in range(34):
        put(RM.choice(CHUNKS + BITS + CINDER), RC.uniform(cx0 + 60, fx1 - 20), RC.uniform(fy0 + 20, cy1 - 60), z=z0 + 2, s=RM.uniform(1.0, 2.8),
            pitch=RM.uniform(-15, 15), kind="room")
    for name, x, y in (("HangingCloth_06a", cx1 - 60, cy1 - 40), ("HangingCloth_03a", cx0 + 60, cy0 - 20)):
        cloth = unreal.load_asset(WL + name)
        if cloth:
            D.place(cloth, None, (x, y, z1 - 12), (1, 1, 1), yaw=RC.uniform(0, 360))
    for _ in range(9):          # bar hanging out of the ceiling where the slab let go
        x, y = RC.uniform(cx0 + 150, fx1 - 30), RC.uniform(fy0 + 30, cy1 - 150)
        D.rod(mats["rust"], (x, y, z1 - 8), (x + RC.uniform(-35, 35), y + RC.uniform(-35, 35), z1 - RC.uniform(40, 130)), 1.6)
    COUNT["blown corner room"] = 1
    return (cx0, cy0, cx1, cy1, z0, z1)


def core(mats, wall, b, rooms):
    """The solid middle of a building, with a room left out of it behind each hole. rooms: (x0, y0, x1, y1, z0, z1)."""
    x0, y0, x1, y1 = (b["rect_cm"][0] + INSET, b["rect_cm"][1] + INSET, b["rect_cm"][2] - INSET, b["rect_cm"][3] - INSET)
    h = b["height_cm"]
    if not rooms:
        rect_box(mats, wall, (x0, y0, x1, y1), 0, h, label=b["name"])
        return
    zs = sorted({0.0, float(h)} | {r[4] for r in rooms} | {r[5] for r in rooms})
    for za, zb in zip(zs, zs[1:]):
        here = [r for r in rooms if r[4] <= za and r[5] >= zb]
        xs = sorted({x0, x1} | {min(max(r[0], x0), x1) for r in here} | {min(max(r[2], x0), x1) for r in here})
        ys = sorted({y0, y1} | {min(max(r[1], y0), y1) for r in here} | {min(max(r[3], y0), y1) for r in here})
        for xa, xb in zip(xs, xs[1:]):
            for ya, yb in zip(ys, ys[1:]):
                mx, my = (xa + xb) / 2, (ya + yb) / 2
                if xb - xa < 1 or yb - ya < 1 or any(r[0] < mx < r[2] and r[1] < my < r[3] for r in here):
                    continue
                rect_box(mats, wall, (xa, ya, xb, yb), za, zb, label=b["name"])


def room(mats, br):
    """What is behind a hole (D65), built in the wall's own frame (D.FRAME is set): a floor and a ceiling, plastered walls
    gone dark, the returns that close the gap between the front and the core, and what was in the room when it was hit."""
    xc, zc, r, half, p1, p2, z0, z1 = br
    plaster = D.plain("M_RoomPlaster", (0.17, 0.16, 0.14), 0.9, 0.1)
    sooty = D.plain("M_RoomSoot", (0.035, 0.032, 0.03), 0.95, 0.05)
    back, xa, xb = -(INSET + ROOM_D), xc - ROOM_W / 2, xc + ROOM_W / 2
    D.box(mats["pave"], (xc, (back - 40) / 2.0, z0 - 6), (ROOM_W, -back - 40, 16))                  # floor, out to the back of the front wall
    D.box(sooty, (xc, (back - 40) / 2.0, z1 - 5), (ROOM_W, -back - 40, 10))                         # ceiling
    D.box(plaster, (xc, back + 2, (z0 + z1) / 2.0), (ROOM_W, 4, z1 - z0))
    for x in (xa + 2, xb - 2):
        D.box(plaster, (x, (back - 40) / 2.0, (z0 + z1) / 2.0), (4, -back - 40, z1 - z0))
    D.box(sooty, (xc, back + 5, z1 - (z1 - z0) * 0.22), (ROOM_W - 8, 2, (z1 - z0) * 0.44))           # smoke gathers under a ceiling
    # what was in it
    # yaws here are in the wall's frame: place() adds the frame's own turn
    put(WL + "Bunk_01a", xc - ROOM_W * 0.2, back + 70, z=z0 + 2, yaw=90 + RB.uniform(-8, 8), kind="room")
    put(WL + "cabbinate_Large_01a", xc + ROOM_W * 0.33, back + 50, z=z0 + 2, yaw=RB.uniform(-6, 6), roll=RB.choice((0, 0, 14)), kind="room")
    put(WL + "Stool_01a", xc + RB.uniform(-60, 60), back + 190, z=z0 + 2, roll=90, s=0.75, kind="room")
    cloth = unreal.load_asset(WL + RB.choice(("HangingCloth_06a", "HangingCloth_07a", "HangingCloth_03a")))
    if cloth:
        D.place(cloth, None, (xc + RB.choice((-1, 1)) * RB.uniform(120, 160), -70, z1 - 12), (1, 1, 1), yaw=RB.uniform(-20, 20))
    put(ub("Ind_Con_Beams_Ceiling_Concrete_Rough_01"), xc + RB.uniform(-40, 40), back + 170, z=z0 + 4, yaw=RB.uniform(25, 60), pitch=RB.uniform(14, 24), kind="room")
    for _ in range(14):         # the wall that came in, on the floor
        put(RM.choice(CHUNKS + BITS + CINDER), xc + RB.uniform(-150, 150), RB.uniform(back + 150, -55), z=z0 + 2, s=RM.uniform(1.0, 2.4), pitch=RM.uniform(-15, 15), kind="room")
    for _ in range(7):          # reinforcing bar bent out of the broken edge
        a = RB.uniform(0, 6.283)
        ex, ez = xc + math.cos(a) * r * 0.95, zc + math.sin(a) * r * 0.95
        D.rod(mats["rust"], (ex, -22, ez), (ex - math.cos(a) * RB.uniform(15, 45), RB.uniform(8, 40), ez - RB.uniform(0, 45)), 1.6)
    COUNT["breach"] = COUNT.get("breach", 0) + 1


RD7 = random.Random(1967)       # the D67 pass's own stream


def ground(mats, m):
    """Dirt on the ground (D67). The road was dark and clean between its stains; a street nobody sweeps is pale with dust,
    silted along its gutters, tracked with mud, and red with brick under every wall that was hit. Decals and things small
    enough to step on: nothing here is in the sim."""
    S = D.stains()
    streets = [s["rect_cm"] for s in m["streets"]]
    yards = [c["rect_cm"] for c in m.get("courtyards", [])]
    area = [(r[2] - r[0]) * (r[3] - r[1]) for r in streets + yards]
    n = {}

    def note(kind, k=1):
        n[kind] = n.get(kind, 0) + k

    def on_street():
        x0, y0, x1, y1 = RD7.choices(streets + yards, weights=area)[0]
        return RD7.uniform(x0 + 60, x1 - 60), RD7.uniform(y0 + 60, y1 - 60)

    # Silt along both gutters of every street, in runs, and mud where it lies thickest.
    for x0, y0, x1, y1 in streets:
        along_x = (x1 - x0) > (y1 - y0)
        length = (x1 - x0) if along_x else (y1 - y0)
        for edge in (0, 1):
            t = RD7.uniform(0, 300)
            while t < length:
                run = RD7.uniform(350, 1100)
                off = RD7.uniform(40, 130)
                w = RD7.uniform(110, 260)
                if along_x:
                    x, y = x0 + t + run / 2, (y0 + off) if edge == 0 else (y1 - off)
                else:
                    x, y = (x0 + off) if edge == 0 else (x1 - off), y0 + t + run / 2
                if RD7.random() < 0.85:
                    D.ground_stain(S[RD7.choice(("silt", "silt", "dust", "mud"))], x, y, w, run, 0.0 if along_x else 90.0)
                    note("gutter silt")
                if RD7.random() < 0.3:      # and the grit that washes down with it
                    for _ in range(RD7.randint(4, 9)):
                        put(RD7.choice(BITS), x + RD7.uniform(-run / 3, run / 3) * (1 if along_x else 0.15), y + RD7.uniform(-run / 3, run / 3) * (0.15 if along_x else 1),
                            s=RD7.uniform(0.25, 0.6), pitch=RD7.uniform(-20, 20), kind="road stone")
                t += run * RD7.uniform(0.8, 1.5)
    # Dust over the road in wide pale washes, and at the feet of the walls.
    for _ in range(120):
        x, y = on_street()
        D.ground_stain(S["dust"], x, y, RD7.uniform(280, 800), RD7.uniform(300, 1000), RD7.uniform(0, 180))
        note("dust wash")
    for x, y, nx, ny in wall_spots(m, 60, 30, 300, margin=60):
        D.ground_stain(S[RD7.choice(("dust", "dust", "silt"))], x, y, RD7.uniform(200, 500), RD7.uniform(300, 900), math.degrees(math.atan2(ny, nx)) + 90)
        note("dust wash")
    # Mud tracked down the streets by what still drives: two lines a wheelbase apart, wandering a little.
    for x0, y0, x1, y1 in streets:
        along_x = (x1 - x0) > (y1 - y0)
        for _ in range(12 if (x1 - x0) * (y1 - y0) > 3e7 else 5):
            run = RD7.uniform(700, 2200)
            c = RD7.uniform((y0 if along_x else x0) + 350, (y1 if along_x else x1) - 350)
            t = RD7.uniform((x0 if along_x else y0) + run / 2, (x1 if along_x else y1) - run / 2)
            skew = RD7.uniform(-5, 5)
            for side in (-78, 78):
                x, y = (t, c + side) if along_x else (c + side, t)
                D.ground_stain(S["mud"], x, y, RD7.uniform(45, 70), run, (0.0 if along_x else 90.0) + skew)
            note("mud track")
    # Brick dust and broken brick under every wall that was hit: the holes that go through, the scars, the blown corner.
    hits = [(x, y, nx, ny, r) for x, y, nx, ny, z, r in SHELLS]
    for hx, hy, hz, hr in HOLES:
        for b in m["buildings"]:
            x0, y0, x1, y1 = b["rect_cm"]
            if x0 - 1 <= hx <= x1 + 1 and y0 - 1 <= hy <= y1 + 1:
                nx, ny = (0, 1) if abs(hy - y1) < 1 else (0, -1) if abs(hy - y0) < 1 else (1, 0) if abs(hx - x1) < 1 else (-1, 0)
                hits.append((hx, hy, nx, ny, hr * 1.5))
                break
    for x, y, nx, ny, r in hits:
        reach = r * 3.2
        D.ground_stain(S["brickdust"], x + nx * reach * 0.55, y + ny * reach * 0.55, reach * 1.5, reach * 1.3, math.degrees(math.atan2(ny, nx)) + 90)
        note("brick dust")
        for _ in range(int(6 + r / 9)):         # thrown out across the pavement and into the road, thinning with distance
            d, a = reach * 1.6 * RD7.random() ** 1.6 + 50, RD7.uniform(-reach * 0.9, reach * 0.9)
            put(RD7.choice(BITS + BITS + CINDER), x + nx * d - ny * a, y + ny * d + nx * a, s=RD7.uniform(0.5, 1.4), pitch=RD7.uniform(-20, 20), kind="thrown brick")
    # Stones and small broken concrete lying out on the road in loose patches, where nothing has driven for a while.
    for _ in range(60):
        x, y = on_street()
        for _ in range(RD7.randint(5, 12)):
            put(RD7.choice(BITS), x + RD7.gauss(0, 110), y + RD7.gauss(0, 110), s=RD7.uniform(0.35, 1.0), pitch=RD7.uniform(-20, 20), kind="road stone")
    G.log("ground: " + ", ".join(f"{v} {k}" for k, v in sorted(n.items())))


def sandbags(mats, m):
    """Sandbag walls at the checkpoint and the militia's post (D53): squashed spheres in burlap until there is a scanned
    one. Laid in courses, each bag turned a little, the wall four high. Visual only for now."""
    burlap = D.plain("M_Burlap", (0.30, 0.25, 0.17), 0.95, 0.1)
    # Whatever sacks there were: grain, cement, aid. In the reference photographs a sandbag wall is never one colour.
    sacks = [burlap, burlap, burlap, D.plain("M_SackPale", (0.46, 0.44, 0.38), 0.95, 0.1), D.plain("M_SackGreen", (0.12, 0.15, 0.10), 0.95, 0.1)]
    # The truck is put together in C++ (StringerPuppetSync) from plain shapes; its paint, canvas and rubber are made here.
    D.plain("M_TruckOlive", (0.055, 0.068, 0.045), 0.62, 0.3)
    D.plain("M_Canvas", (0.13, 0.125, 0.085), 0.95, 0.1)
    D.plain("M_Tyre", (0.012, 0.012, 0.012), 0.9, 0.15)
    D.glow("M_MuzzleFlash", (1.0, 0.62, 0.25), 60.0)

    def wall(x, y, yaw, bags, courses=5):
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        for row in range(courses):
            n = bags - (row % 2)
            for k in range(n):
                o = (k - (n - 1) / 2) * 58 + FX.uniform(-4, 4)
                bag(x + c * o, y + s * o, row, yaw + FX.uniform(-8, 8))

    cx, cy = m["zones"]["checkpoint"]
    # Not on the north-east corner: that is where the crowd gathers (zone "gather"), and the sim keeps people off these (D55).
    for x, y, yaw, bags in ((cx - 900, cy - 640, 0, 6), (cx - 900, cy + 660, 0, 6), (cx + 900, cy - 660, 0, 6), (cx - 1090, cy - 800, 90, 4)):
        wall(x, y, yaw, bags)
    px, py = m["zones"]["militia_post"]
    wall(px - 620, py + 100, 90, 7)
    wall(px + 620, py - 100, 90, 7)
    wall(px - 420, py + 330, 0, 5, courses=3)


def checkpoint(m):
    """Roadblocks, a barrier, cones and a barrel where the checkpoint forms (Construction_VOL1, copied from CAGED, D49).
    Visual only, and kept off the street's centre lines so nobody walks through one more than they must."""
    def prop(name, x, y, yaw):
        mesh = unreal.load_asset(f"/Game/Construction_VOL1/Meshes/{name}")
        if mesh:
            D.place(mesh, None, (x, y, 2), (1, 1, 1), yaw=yaw).set_actor_label(f"checkpoint_{name}")
    cx, cy = m["zones"]["checkpoint"]
    prop("SM_Roadblock_01a", cx - 620, cy - 420, 90)
    prop("SM_Roadblock_02a", cx - 620, cy + 440, 90)
    prop("SM_Roadblock_03a", cx + 640, cy + 420, 90)
    prop("SM_Trafficbarrier_01", cx + 640, cy - 440, 90)
    for k, (dx, dy) in enumerate(((-760, -120), (-760, 140), (780, -100), (780, 160))):
        prop("SM_ConstructionPylons_01" + "abcd"[k], cx + dx, cy + dy, DRESS.uniform(0, 360))
    prop("SM_Barrel_01", cx - 700, cy - 700, 20)
    prop("SM_woodenpalette_01", cx + 720, cy + 760, 35)


def fit(asset, x, y, yaw, size_cm, z=0.0, label=None):
    """Place a Fab mesh so its longest side is size_cm (None = as imported) and it stands on z. Fab's FBX imports come in
    any unit and with any pivot, so both are read off the mesh's bounds, never assumed."""
    mesh = unreal.load_asset(asset)
    if not mesh:
        G.log("missing " + asset)
        return None
    skeletal = isinstance(mesh, unreal.SkeletalMesh)
    b = mesh.get_bounds()
    ext, org = b.box_extent, b.origin
    longest = 2.0 * max(ext.x, ext.y, ext.z, 0.01)
    G.log(f"fit {asset.rsplit('/', 1)[-1]}: native {2 * ext.x:.0f} x {2 * ext.y:.0f} x {2 * ext.z:.0f}, to {size_cm or longest:.0f}")
    s = (size_cm or longest) / longest
    a = D.eas.spawn_actor_from_class(unreal.SkeletalMeshActor if skeletal else unreal.StaticMeshActor,
                                     unreal.Vector(x, y, z - (org.z - ext.z) * s), unreal.Rotator(0, 0, yaw))
    if skeletal:
        try:
            a.skeletal_mesh_component.set_skinned_asset_and_update(mesh)
        except AttributeError:
            a.skeletal_mesh_component.set_editor_property("skeletal_mesh_asset", mesh)
    else:
        a.static_mesh_component.set_static_mesh(mesh)
    a.set_actor_scale3d(unreal.Vector(s, s, s))
    if label:
        a.set_actor_label(label)
    return a


def fab_props(m):
    """Knox's 11-12 Fab downloads (D50): a boom gate at the checkpoint, plant on the roofs, a fence, skips and a container
    in the lane, a meter and a lamp by the tall building's door. Visual only."""
    F = "/Game/Fab/"
    cx, cy = m["zones"]["checkpoint"]
    fit(F + "Railway_Barrier_Industrial_Rigged_Prop/railwaybarrier/SkeletalMeshes/railwaybarrier", cx - 980, cy - 560, 0, 520, label="checkpoint_boom_gate")
    lane = next(s for s in m["streets"] if s["name"] == "lane")["rect_cm"]
    for k in range(4):      # a panel is 529 cm long on its own Y, so it's turned to run along the lane
        fit(F + "Chain_Link_Fence/chain_link_fence/StaticMeshes/chain_link_fence", lane[0] + 4300 + k * 529, lane[1] - 30, 90, None, label="lane_fence")
    fit(F + "Dumpster/dumpster/StaticMeshes/dumpster", lane[0] + 900, lane[3] + 120, 0, 190, label="lane_dumpster")
    fit(F + "Lowpoly_Large_Garbage_Container/lowpoly_large_garbage_container/StaticMeshes/lowpoly_large_garbage_container", lane[0] + 2600, lane[3] + 130, 8, 200,
        label="lane_garbage_container")
    fit(F + "Rigged_Cargo_Container_Red_PBR/rigged_cargo_container", lane[0] + 7200, lane[1] - 200, 4, 610, label="lane_cargo_container")
    door = next(l for l in m["links"] if l["kind"] == "door")["a_pos"]
    face = next(b for b in m["buildings"] if b["name"] == "b1_fourstorey")["rect_cm"][1]
    fit(F + "Electric_meter/electric_meter/StaticMeshes/electric_meter", door[0] + 260, face - 12, 180, 190, z=20, label="b1_meter")
    fit(F + "External_Classic_Light/external_classic_light/StaticMeshes/external_classic_light", door[0], face - 14, 180, 38, z=290, label="b1_door_lamp")
    # Roof plant: whichever of the 165 meshes are a sensible size for a roof, a few to each building.
    reg = unreal.AssetRegistryHelpers.get_asset_registry()
    found = reg.get_assets_by_path(F + "ventilation_and_roof_components_-_165_items", recursive=True)
    roofs = sorted(str(a.package_name) for a in found if str(a.asset_class_path.asset_name) == "StaticMesh")
    placed = 0
    if len(roofs) == 1:
        # The pack is one mesh holding all 165 pieces laid out together: it goes on the two widest roofs as a field of plant.
        wide = sorted(m["buildings"], key=lambda b: -min(b["rect_cm"][2] - b["rect_cm"][0], b["rect_cm"][3] - b["rect_cm"][1]))[:2]
        for b in wide:
            x0, y0, x1, y1 = b["rect_cm"]
            if fit(roofs[0], (x0 + x1) / 2, (y0 + y1) / 2, 0, None, z=b["height_cm"] + 3, label=b["name"] + "_roof_plant"):
                placed += 1
        roofs = []
    for b in m["buildings"]:
        x0, y0, x1, y1 = b["rect_cm"]
        if not roofs or min(x1 - x0, y1 - y0) < 900:
            continue
        for _ in range(4 if (x1 - x0) * (y1 - y0) > 1.2e7 else 2):
            path = DRESS.choice(roofs)
            if fit(path, DRESS.uniform(x0 + 300, x1 - 300), DRESS.uniform(y0 + 300, y1 - 300), DRESS.choice((0, 90, 180, 270)),
                   DRESS.uniform(140, 260), z=b["height_cm"] + 3, label=b["name"] + "_roof_plant"):
                placed += 1
    G.log(f"fab props: {len(roofs)} roof meshes found, {placed} placed")


# ---- D74: the weathering pass (NEON's notes; Knox overrode the R1 hold, 2026-11-22) ----
RW = random.Random(1972)        # the D74 pass's own stream, so everything before it stays where it was
LEAK = "/Game/Scene_UnfinishedBuilding/Assets/Megascans/Decals/"
LEAKS_SILL = [LEAK + p for p in ("Decal_Leak_Dirt_01/MI_Decal_Leak_Dirt_01", "Decal_Leak_Dirt_02/MI_Decal_Leak_Dirt_02_A",
                                 "Decal_Leak_Dirt_02/MI_Decal_Leak_Dirt_02_B", "Decal_Leak_Grime_01/MI_Decal_Leak_Grime_01",
                                 "Decal_Leak_Grime_03/MI_Decal_Leak_Grime_03")]
LEAKS_ROOF = [LEAK + p for p in ("Decal_Leak_Grime_02/MI_Decal_Leak_Grime_02", "Decal_Leak_Grime_04/MI_Decal_Leak_Grime_04",
                                 "Decal_Leak_Dirt_02/MI_Decal_Leak_Dirt_02_A", "Decal_Leak_Grease_01/MI_Decal_Leak_Grease_01_A")]
LEAK_ROLL = 0.0                 # turn every leak decal on its wall by this, if its drips run up
CARDBOARD = [ub(f"Ind_War_Storage_Sheet_Cardboard_Flattened_0{k}") for k in (2, 4, 5)]
GRAVEL_BED = ub("Ind_Con_Pile_Rubble_Gravel_Patch_01")
FOOT_PILES = [ub("Ind_Rub_Pile_Debris_Gravel_M_01"), ub("Ind_Rub_Pile_Debris_Concrete_M_05")]
VVP = "/Game/VehicleVarietyPack/Meshes/"
CAR_MESHES = [VVP + "SM_Hatchback", VVP + "SM_SUV", VVP + "SM_Pickup"]
SILLS = []                      # (x, y, nx, ny, half width, sill z) of every window fronts() cuts, from the wrapped D.window
WIRE_MAT = None                 # main() sets the wire material, so slack_rod knows a wire
_WINDOW = D.window
_ROD = D.rod


def noting_window(M, yw, n, x0, x1, z0, z1, t):
    """D.window, noting where the sill is in the world, so the leak under it can be put there afterwards."""
    if D.FRAME:
        ox, oy, deg = D.FRAME
        wx, wy, _ = frame(ox, oy, deg)((x0 + x1) / 2, yw, 0)
        c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        SILLS.append((wx, wy, -s * n, c * n, (x1 - x0) / 2, z0))
    return _WINDOW(M, yw, n, x0, x1, z0, z1, t)


def slack_rod(mat, a, b, dia):
    """D.rod, except that a long wire hangs: anything in the wire material over 3 m sags, in 12 pieces (D74)."""
    if mat is None or WIRE_MAT is None or mat != WIRE_MAT:
        return _ROD(mat, a, b, dia)
    span = math.hypot(b[0] - a[0], b[1] - a[1])
    if math.dist(a, b) < 300 or span < 150:
        return _ROD(mat, a, b, max(dia * 1.5, 2.2))
    sag = span * RW.uniform(0.035, 0.06)
    last = r = None
    for i in range(13):
        f = i / 12.0
        p = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f - sag * 4 * f * (1 - f))
        if last:
            r = _ROD(mat, last, p, max(dia * 1.5, 2.2))
        last = p
    return r


def wires_sagging(M, poles):
    """D.wires, heavier and slacker (D74): the same five lines, 2.6 cm thick, each with its own sag, in 16 pieces."""
    for (ax, ay), (bx, by) in zip(poles, poles[1:]):
        for dy, dz in ((-115, 935), (-60, 935), (30, 935), (-90, 875), (10, 875)):
            sag = RW.uniform(120, 200)
            pts = [(ax + (bx - ax) * i / 16.0, ay + dy, dz - sag * (1 - (2 * i / 16.0 - 1) ** 2)) for i in range(17)]
            for p, q in zip(pts, pts[1:]):
                _ROD(M["wire"], p, q, 2.6)


def leak(path, x, y, nx, ny, w, z_top, h):
    """A Megascans leak decal hanging from z_top on a wall facing (nx, ny)."""
    if path not in _MESH:
        _MESH[path] = unreal.load_asset(path)
        if not _MESH[path]:
            G.log("missing " + path)
    if not _MESH[path]:
        return None
    a = D.wall_stain(_MESH[path], x, y, z_top - h / 2, nx, ny, w, h)
    if LEAK_ROLL:
        r = a.get_actor_rotation()
        a.set_actor_rotation(unreal.Rotator(LEAK_ROLL, r.pitch, r.yaw), False)
    a.set_actor_label("leak")
    return a


def car_worn():
    """M_CarWorn: a vehicle's own colour map from the pack (so tyres, lights and chrome stay what they are), repainted in a
    faded colour, dusty, rusting from the sills up and at random, or burnt to rust and soot."""
    path = D.DIR + "/M_CarWorn"
    if path in _MESH:
        return _MESH[path]
    m = D.EAL.load_asset(path) if D.EAL.does_asset_exist(path) else D.tools.create_asset("M_CarWorn", D.DIR, unreal.Material, unreal.MaterialFactoryNew())
    D.MEL.delete_all_material_expressions(m)
    st = unreal.MaterialSamplerType
    F1, F2, F3 = (unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT2,
                  unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    wp = D.expr(m, unreal.MaterialExpressionWorldPosition, -1600, 0)
    vn = D.expr(m, unreal.MaterialExpressionVertexNormalWS, -1600, 150)
    op = D.expr(m, unreal.MaterialExpressionObjectPositionWS, -1600, 300)
    tc = D.expr(m, unreal.MaterialExpressionTextureCoordinate, -1600, -300)
    paint = D.expr(m, unreal.MaterialExpressionVectorParameter, -1600, 500, parameter_name="Paint", default_value=unreal.LinearColor(0.3, 0.3, 0.28, 1))
    burnt = D.expr(m, unreal.MaterialExpressionScalarParameter, -1600, 650, parameter_name="Burnt", default_value=0.0)
    rust = D.expr(m, unreal.MaterialExpressionScalarParameter, -1600, 720, parameter_name="Rust", default_value=0.5)
    orig = D.expr(m, unreal.MaterialExpressionTextureSampleParameter2D, -1200, -300, parameter_name="Orig",
                  texture=unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture"), sampler_type=st.SAMPLERTYPE_COLOR)
    D._link(tc, "", orig, "UVs")
    uv = D._custom(m, -1300, 100, "float3 a = abs(N); float2 t = a.z > max(a.x, a.y) ? P.xy : (a.x > a.y ? P.yz : P.xz); return t / 140.0;",
                   F2, ["P", "N"], "RustUV")
    D._link(wp, "", uv, "P")
    D._link(vn, "", uv, "N")
    b, n, o = D.tex("rust")
    rbc = D.expr(m, unreal.MaterialExpressionTextureSample, -1000, 100, texture=b, sampler_type=st.SAMPLERTYPE_COLOR)
    rom = D.expr(m, unreal.MaterialExpressionTextureSample, -1000, 300, texture=o, sampler_type=st.SAMPLERTYPE_MASKS)
    for s_ in (rbc, rom):
        s_.set_editor_property("sampler_source", unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
        D._link(uv, "", s_, "UVs")
    code = (D.NOISE3 +
            "float lum = dot(O, float3(0.3, 0.59, 0.11));"
            "float body = saturate((lum - 0.12) * 5.0);"
            "float3 rep = lerp(O, lum * C, body);"
            "rep = lerp(rep, float3(0.36, 0.31, 0.25), 0.12 + 0.25 * saturate(1.0 - (P.z - Z.z) / 90.0));"
            "rep *= 0.78 + 0.4 * a;"
            "float low = saturate(1.0 - (P.z - Z.z) / 75.0);"
            "float r = saturate((fn.fbm(P / 22.0 + 3.0) + 0.4 * low - (1.12 - 0.5 * Rust)) * 9.0) * body;"
            "float3 c = lerp(rep, R * 0.8, r);"
            "float3 soot = lerp(R * 0.45, float3(0.016, 0.014, 0.012), saturate(fn.fbm(P / 22.0 + 9.0) * 1.8 - 0.35));"
            "return lerp(c, soot, Burnt * max(body, 0.6));")
    col = D._custom(m, -500, 0, code, F3, ["O", "C", "R", "P", "Z", "Rust", "Burnt"], "Worn")
    for src, out, pin in ((orig, "RGB", "O"), (paint, "", "C"), (rbc, "RGB", "R"), (wp, "", "P"), (op, "", "Z"), (rust, "", "Rust"), (burnt, "", "Burnt")):
        D._link(src, out, col, pin)
    rgh = D._custom(m, -500, 300, "return lerp(0.55, M.g, saturate(Burnt + 0.4));", F1, ["M", "Burnt"], "Rough")
    D._link(rom, "RGB", rgh, "M")
    D._link(burnt, "", rgh, "Burnt")
    D.MEL.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    D.MEL.connect_material_property(rgh, "", unreal.MaterialProperty.MP_ROUGHNESS)
    D.MEL.set_base_material_usage(m, unreal.MaterialUsage.MATUSAGE_NANITE, True)
    D.MEL.recompile_material(m)
    D.EAL.save_loaded_asset(m)
    _MESH[path] = m
    return m


def worn_instance(name, parent, orig_tex, paint, burnt, rust):
    path = f"{D.DIR}/{name}"
    mi = D.EAL.load_asset(path) if D.EAL.does_asset_exist(path) else D.tools.create_asset(name, D.DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    D.MEL.set_material_instance_parent(mi, parent)
    if orig_tex:
        D.MEL.set_material_instance_texture_parameter_value(mi, "Orig", orig_tex)
    D.MEL.set_material_instance_vector_parameter_value(mi, "Paint", unreal.LinearColor(*paint, 1))
    D.MEL.set_material_instance_scalar_parameter_value(mi, "Burnt", float(burnt))
    D.MEL.set_material_instance_scalar_parameter_value(mi, "Rust", float(rust))
    D.MEL.update_material_instance(mi)
    D.EAL.save_loaded_asset(mi)
    return mi


def colour_map(mat):
    """The pack material's base colour texture: a used texture whose name says colour, else the first that isn't a mask."""
    texs = [t for t in (D.MEL.get_material_used_textures(mat) or []) if t]
    for t in texs:
        nm = t.get_name().lower()
        if any(k in nm for k in ("basecolor", "base_color", "albedo", "diffuse", "_bc", "_d", "_c", "color", "colour")) and "normal" not in nm:
            return t
    for t in texs:
        if not any(k in t.get_name().lower() for k in ("normal", "_n", "orm", "rough", "mask", "_ao", "metal")):
            return t
    return None


def dress_vehicle(mesh, mats, tag, paint, burnt, rust):
    """A material per slot for a pack vehicle: glass the block's glass, insides dark, the rest M_CarWorn on its own map."""
    parent = car_worn()
    out = []
    for i, sm in enumerate(mesh.get_editor_property("static_materials")):
        src = sm.get_editor_property("material_interface")
        nm = (str(sm.get_editor_property("material_slot_name")) + " " + (src.get_name() if src else "")).lower()
        if "glass" in nm:
            out.append(mats["glass"])
        elif "interior" in nm:
            out.append(mats["dark"])
        else:
            under = "under" in nm or "chassis" in nm
            out.append(worn_instance(f"MI_{tag}_{i}", parent, colour_map(src) if src else None,
                                     (0.05, 0.045, 0.04) if under else paint, burnt, 0.6 if under else rust))
        G.log(f"{tag} slot {i}: {nm} -> {out[-1].get_name()}")
    return out


def pack_wreck(k, paint, x, y, yaw, burnt, side, mats):
    """One of the pack's vehicles where a plain-shape wreck stood, its long axis along the old one's."""
    path = CAR_MESHES[k % len(CAR_MESHES)]
    if path not in _MESH:
        _MESH[path] = unreal.load_asset(path)
    mesh = _MESH[path]
    if not mesh:
        G.log("missing " + path)
        return None
    rgb = {"white": (0.42, 0.42, 0.39), "red": (0.24, 0.05, 0.04), "blue": (0.05, 0.09, 0.17)}[paint]
    slots = dress_vehicle(mesh, mats, f"Wreck{k}", rgb, 1.0 if burnt else 0.0, 0.8 if side else 0.55)
    bb = mesh.get_bounding_box()
    along_x = (bb.max.x - bb.min.x) >= (bb.max.y - bb.min.y)
    a = D.place(mesh, None, (x, y, 0), (1, 1, 1), yaw=yaw + (0 if along_x else 90), roll=(90 if side else 0))
    for i, s_ in enumerate(slots):
        a.static_mesh_component.set_material(i, s_)
    org, ext = a.get_actor_bounds(False)
    a.add_actor_world_offset(unreal.Vector(0, 0, (-4 if burnt and not side else 0) - (org.z - ext.z)), False, False)
    a.set_actor_label(f"wreck_{k}")
    return a


def truck_material(mats):
    """The army truck's slots (StringerPuppetSync::SpawnVehicle loads MI_Truck_<slot>): olive, faded, rust at the sills."""
    mesh = unreal.load_asset(VVP + "SM_Truck_Box")
    if not mesh:
        G.log("missing SM_Truck_Box: the sim's truck stays a plain build")
        return
    dress_vehicle(mesh, mats, "Truck", (0.07, 0.08, 0.035), 0.0, 0.3)     # olive drab


def weather(mats, m):
    """NEON's notes (D74): leaks under the sills and down from the roofs, layered debris along every wall's foot, kerbs
    chipped with their bits in the gutter. Visual only. The peeling render is in M_WorldDisp (Peel)."""
    counts = {}

    def note(kind, k=1):
        counts[kind] = counts.get(kind, 0) + k

    rects = [b["rect_cm"] for b in m["buildings"]]
    keep = [l["a_pos"] for l in m["links"]] + [l["b_pos"] for l in m["links"]] + [m["zones"]["safehouse"]]

    def inside(x, y, pad=5):
        return any(r[0] + pad < x < r[2] - pad and r[1] + pad < y < r[3] - pad for r in rects)

    def kept(x, y):
        return any(math.hypot(x - k_[0], y - k_[1]) < 330 for k_ in keep)

    # 1. A leak under most sills: water off the sill carries the dirt down the render.
    for x, y, nx, ny, half, z0 in SILLS:
        if z0 < 200 or RW.random() < 0.3 or inside(x + nx * 20, y + ny * 20):
            continue
        leak(RW.choice(LEAKS_SILL), x, y, nx, ny, half * 2 * RW.uniform(0.75, 1.2), z0 + 4, RW.uniform(110, 320))
        note("sill leak")
    # 2. Streaks down from the roofline, where the parapet's water runs over.
    for b in m["buildings"]:
        x0, y0, x1, y1 = b["rect_cm"]
        h = b["height_cm"]
        for ax, ay, bx, by, nx, ny in ((x0, y1, x1, y1, 0, 1), (x0, y0, x1, y0, 0, -1), (x1, y0, x1, y1, 1, 0), (x0, y0, x0, y1, -1, 0)):
            length = abs(bx - ax) + abs(by - ay)
            t = RW.uniform(100, 400)
            while t < length - 100:
                px, py = ax + (t if bx != ax else 0), ay + (t if by != ay else 0)
                if RW.random() < 0.55 and not inside(px + nx * 20, py + ny * 20):
                    leak(RW.choice(LEAKS_ROOF), px, py, nx, ny, RW.uniform(70, 190), h + 8, RW.uniform(160, min(520.0, h * 0.7)))
                    note("roof streak")
                t += RW.uniform(220, 620)
    # 3. Layered debris against the walls: a gravel bed, small bits, fallen render, paper, scrap, now and then a pile.
    for r in rects:
        x0, y0, x1, y1 = r
        for ax, ay, bx, by, nx, ny in ((x0, y1, x1, y1, 0, 1), (x0, y0, x1, y0, 0, -1), (x1, y0, x1, y1, 1, 0), (x0, y0, x0, y1, -1, 0)):
            length = abs(bx - ax) + abs(by - ay)
            tx, ty = (1, 0) if bx != ax else (0, 1)
            t = RW.uniform(20, 80)
            while t < length - 30:
                px, py = ax + tx * t, ay + ty * t
                t += RW.uniform(45, 95)
                fx, fy = px + nx * 30, py + ny * 30
                if inside(fx, fy) or kept(fx, fy) or RW.random() < 0.38:
                    continue

                def at(o0, o1, spread=30):
                    a_, o_ = RW.uniform(-spread, spread), RW.uniform(o0, o1)
                    return px + tx * a_ + nx * o_, py + ty * a_ + ny * o_
                if RW.random() < 0.4:
                    put(GRAVEL_BED, *at(12, 35), yaw=RW.uniform(0, 360), s=RW.uniform(0.22, 0.5), kind="d74 gravel bed")
                for _ in range(RW.randint(1, 4)):
                    put(RW.choice(BITS), *at(3, 40), yaw=RW.uniform(0, 360), s=RW.uniform(0.3, 0.85), pitch=RW.uniform(-25, 25), roll=RW.uniform(-25, 25), kind="d74 bit")
                if RW.random() < 0.28:
                    put(RW.choice(CHUNKS), *at(4, 30), yaw=RW.uniform(0, 360), s=RW.uniform(0.3, 0.75), pitch=RW.uniform(-15, 15), roll=RW.uniform(-15, 15), kind="d74 fallen render")
                if RW.random() < 0.2:
                    put(RW.choice(CARDBOARD + PAPER), *at(5, 45), yaw=RW.uniform(0, 360), s=RW.uniform(0.5, 0.9), kind="d74 paper")
                if RW.random() < 0.07:
                    sx, sy = at(5, 30)
                    ang, ln = RW.uniform(0, 6.283), RW.uniform(40, 130)
                    _ROD(mats["rust"], (sx, sy, 2.0), (sx + math.cos(ang) * ln, sy + math.sin(ang) * ln, RW.uniform(2, 9)), RW.uniform(1.0, 1.8))
                    note("d74 scrap rod")
                if RW.random() < 0.05:
                    put(RW.choice(FOOT_PILES), *at(15, 40), yaw=RW.uniform(0, 360), s=RW.uniform(0.25, 0.5), kind="d74 foot pile")
    # 4. Kerbs: a third chipped, the chips and grit lying beside them.
    for a in list(D.PLACED):
        try:
            if not a.actor_has_tag("StringerKerb"):
                continue
        except Exception:
            continue
        if RW.random() > 0.33:
            continue
        org, ext = a.get_actor_bounds(False)
        if ext.z > 14:          # a knocked-out one lying in the road already
            continue
        along_x = ext.x > ext.y
        half_l, half_w = (ext.x, ext.y) if along_x else (ext.y, ext.x)
        for _ in range(RW.randint(2, 5)):
            side, off, al = RW.choice((-1, 1)), half_w + RW.uniform(2, 22), RW.uniform(-half_l, half_l)
            x, y = (org.x + al, org.y + side * off) if along_x else (org.x + side * off, org.y + al)
            put(RW.choice(BITS), x, y, yaw=RW.uniform(0, 360), s=RW.uniform(0.25, 0.6), pitch=RW.uniform(-30, 30), roll=RW.uniform(-30, 30), kind="d74 kerb chip")
        if RW.random() < 0.3:
            side, al = RW.choice((-1, 1)), RW.uniform(-60, 60)
            x, y = (org.x + al, org.y + side * (half_w + 15)) if along_x else (org.x + side * (half_w + 15), org.y + al)
            put(RW.choice(CHUNKS), x, y, yaw=RW.uniform(0, 360), s=RW.uniform(0.35, 0.6), kind="d74 kerb piece")
        note("chipped kerb")
    for k_, v in sorted(COUNT.items()):
        if k_.startswith("d74"):
            counts[k_] = v
    G.log("weather: " + ", ".join(f"{v} {k_}" for k_, v in sorted(counts.items())))


def main():
    D.STAIN_DEPTH = 14.0        # a stain that lies across a kerb has to reach both levels
    with open(MAP, encoding="utf-8") as f:
        m = json.load(f)
    size = m["size_cells"][0] * m["cell_cm"] if isinstance(m["size_cells"], list) else m["size_cells"] * m["cell_cm"]
    G.fresh_level(LEVEL)
    flat = G.materials()           # the red pads and frames stay flat: they're signs, not surfaces
    mats = D.materials(v2=True)
    D.DISP = D.displaced(mats)     # axis-aligned boxes of these surfaces get real relief (D69)
    D.plain = D.mottled            # every flat colour this script makes from here on is weathered (D58)
    D.rubble_pile = rubble         # and every rubble pile is scanned concrete, not boxes (D60)
    mats["brick"] = D.plain("M_BrickRed5", (0.07, 0.036, 0.028), 0.9, 0.15)

    # The earth, everywhere but under the streets: the road is its own surface there, and a crater goes down through it.
    # Each piece runs 30 cm in under the road's edge, where the gutter is still above it.
    F, lo, hi = 30000, 9030, 10970
    lane = next(s for s in m["streets"] if s["name"] == "lane")["rect_cm"]
    for k, r in enumerate(((-F, -F, lo, lo), (hi, -F, size + F, lo), (-F, hi, lo, size + F), (hi, hi, size + F, lane[1] + 30),
                           (hi, lane[3] - 30, size + F, size + F), (size + 8970, lane[1], size + F, lane[3]))):
        rect_box(mats, "dust", r, -101, -1, label=f"ground_{k}")
    global WIRE_MAT
    WIRE_MAT = mats["wire"]
    D.window, D.rod, D.wires = noting_window, slack_rod, wires_sagging     # D74: note the sills; wires hang
    road(mats, m, size)
    pavements(mats, m)
    kerbs(mats, m)
    for b in m["buildings"]:
        wall = WALLS[b["id"] % len(WALLS)]
        x0, y0, x1, y1 = b["rect_cm"]
        rect_box(mats, "concrete", (x0, y0, x1, y1), -6, 3, label=b["name"] + "_footing")
        fronts(mats, b, wall)
        rect_box(mats, "gravel", (x0 + WALL_T, y0 + WALL_T, x1 - WALL_T, y1 - WALL_T), b["height_cm"], b["height_cm"] + 3)
        parapet(mats, b["rect_cm"], b["height_cm"], m["parapet_cm"])
    floors(mats, m)
    markers(flat, m)
    litter(mats, m)
    clutter(mats, m)
    checkpoint(m)
    fab_props(m)
    damage(mats, m)
    sandbags(mats, m)
    wartime(mats, m)
    backdrop(mats, m, size)
    aftermath(mats, m, size)
    relief(mats, m, size)
    detail(mats, m, size)
    ground(mats, m)
    weather(mats, m)
    truck_material(mats)
    settle(m)
    for name, p in m.get("zones", {}).items():
        tp = G.eas.spawn_actor_from_class(unreal.TargetPoint, unreal.Vector(p[0], p[1], 0))
        tp.set_actor_label(f"zone_{name}")
    G.log(f"block01: {len(m['buildings'])} buildings, {len(m['streets'])} streets, size {size} cm")

    D.lights(-24.0, 215.0)
    air(m)
    les.save_current_level()
    unreal.EditorAssetLibrary.save_directory("/Game/World")
    G.log("saved " + LEVEL)


main()
