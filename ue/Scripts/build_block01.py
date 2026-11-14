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
    for ox, oy, deg, length in sides:
        D.FRAME = (ox, oy, deg)
        D.facade(mats, mats[wall], 0, 1, 0, length, h, bay=340 if busy else 400, shops=shops, balconies=h >= 900, depth=1,
                 exact=True, roof=False)
    D.FRAME = None
    rect_box(mats, wall, (x0 + INSET, y0 + INSET, x1 - INSET, y1 - INSET), 0, h, label=b["name"])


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
    for bx, by in ((cx - 880, cy + 620), ((c[0] + c[2]) / 2 + 300, (c[1] + c[3]) / 2 - 200)):
        put("/Game/M5VFXVOL2/Props/Meshes/BF_mesh_brazier", bx, by, s=0.75, kind="brazier")
        put("/Game/M5VFXVOL2/Props/Meshes/BF_mesh_firewood", bx + 120, by + 40, s=0.8, kind="brazier")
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


def main():
    with open(MAP, encoding="utf-8") as f:
        m = json.load(f)
    size = m["size_cells"][0] * m["cell_cm"] if isinstance(m["size_cells"], list) else m["size_cells"] * m["cell_cm"]
    G.fresh_level(LEVEL)
    flat = G.materials()           # the red pads and frames stay flat: they're signs, not surfaces
    mats = D.materials()

    rect_box(mats, "dust", (-2000, -2000, size + 2000, size + 2000), -100, 0, label="ground")
    for s in m["streets"]:
        rect_box(mats, "asphalt", s["rect_cm"], -8, 2, label=s["name"])
    rect_box(mats, "asphalt", m["intersection"]["rect_cm"], -8, 3, label=m["intersection"]["name"])
    for c in m.get("courtyards", []):
        rect_box(mats, "concrete", c["rect_cm"], -8, 1, label=c["name"])
    for b in m["buildings"]:
        wall = WALLS[b["id"] % len(WALLS)]
        x0, y0, x1, y1 = b["rect_cm"]
        rect_box(mats, "concrete", (x0 - 440, y0 - 440, x1 + 440, y1 + 440), -6, 3, label=b["name"] + "_pavement")
        fronts(mats, b, wall)
        rect_box(mats, "gravel", (x0 + WALL_T, y0 + WALL_T, x1 - WALL_T, y1 - WALL_T), b["height_cm"], b["height_cm"] + 3)
        parapet(mats, b["rect_cm"], b["height_cm"], m["parapet_cm"])
    floors(mats, m)
    markers(flat, m)
    litter(mats, m)
    clutter(mats, m)
    checkpoint(m)
    fab_props(m)
    for name, p in m.get("zones", {}).items():
        tp = G.eas.spawn_actor_from_class(unreal.TargetPoint, unreal.Vector(p[0], p[1], 0))
        tp.set_actor_label(f"zone_{name}")
    G.log(f"block01: {len(m['buildings'])} buildings, {len(m['streets'])} streets, size {size} cm")

    D.lights(-24.0, 215.0)
    les.save_current_level()
    unreal.EditorAssetLibrary.save_directory("/Game/World")
    G.log("saved " + LEVEL)


main()
