"""Builds /Game/World/L_Block01 from data/map/block01.grid.json: the world the sim simulates, rendered.

The sim owns the map. This script only turns its rects into boxes, in the same cm and axes (UE world, origin at the
map's SW corner), so a sim pose drops straight onto this level. Re-runnable: rebuilds the level from nothing.
Facades get flush window panels per floor (not protruding boxes: G0 note N3); roofs get a parapet RING of the map's
parapet_cm (the sim's LOS uses that height), not a slab. Zones are placed as labelled TargetPoints for debugging.
Dressed (D48): every box keeps the sim's place and size and takes a Megascans surface from dressed_lib; windows get a
dark pane, glass or a shutter, a sill and a lintel; buildings get pavements; walls get rubble, weeds, poles and wires.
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
importlib.reload(G)        # the editor's Python keeps modules between runs
importlib.reload(D)

LEVEL = "/Game/World/L_Block01"
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
MAP = os.path.join(REPO, "data", "map", "block01.grid.json")
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
RNG = random.Random(1968)
DRESS = random.Random(1991)     # dressing draws from its own stream, so the windows stay where they were
WIN_W, WIN_H, WIN_GAP = 140, 170, 300   # cm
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


def facade_windows(mats, r, h, floors, wall):
    x0, y0, x1, y1 = r
    fh = h / max(floors, 1)
    # four faces: (axis along, fixed coord, outward sign)
    faces = [("x", y0, -1), ("x", y1, 1), ("y", x0, -1), ("y", x1, 1)]
    for along, fixed, out in faces:
        a0, a1 = (x0, x1) if along == "x" else (y0, y1)
        for f in range(floors):
            z = f * fh + fh * 0.55
            a = a0 + 150
            while a + WIN_W < a1 - 150:
                if RNG.random() > 0.12:                    # a few bricked-up gaps
                    def part(surf, off, w, t, hgt, dz=0.0):
                        # A piece of the window: off cm out from the wall face, w along it, t thick, hgt tall.
                        c = (a + WIN_W / 2, fixed + out * off, z + dz) if along == "x" else (fixed + out * off, a + WIN_W / 2, z + dz)
                        dbox(mats, surf, c, (w, t, hgt) if along == "x" else (t, w, hgt))
                    kind = DRESS.random()
                    part("dark", 1, WIN_W, 2, WIN_H)
                    if kind < 0.16:                         # steel shutter pulled across
                        part("rust", 3, WIN_W, 3, WIN_H)
                    elif kind < 0.80:                       # glass, with a bar across it
                        part("glass", 2.4, WIN_W, 1, WIN_H)
                        part("frame", 4, WIN_W, 4, 5)
                        part("frame", 4, 5, 4, WIN_H)
                    part(wall, 5, WIN_W + 18, 12, 8, dz=-WIN_H / 2 - 4)       # sill
                    part(wall, 3, WIN_W + 12, 6, 12, dz=WIN_H / 2 + 6)        # lintel
                a += WIN_GAP + RNG.choice((-40, 0, 40))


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
        rect_box(mats, wall, b["rect_cm"], 0, b["height_cm"], label=b["name"])
        rect_box(mats, "gravel", (x0 + WALL_T, y0 + WALL_T, x1 - WALL_T, y1 - WALL_T), b["height_cm"], b["height_cm"] + 3)
        parapet(mats, b["rect_cm"], b["height_cm"], m["parapet_cm"])
        facade_windows(mats, b["rect_cm"], b["height_cm"], b.get("floors", 1), wall)
    floors(mats, m)
    markers(flat, m)
    litter(mats, m)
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
