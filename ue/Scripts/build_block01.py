"""Builds /Game/World/L_Block01 from data/map/block01.grid.json: the world the sim simulates, rendered.

The sim owns the map. This script only turns its rects into boxes, in the same cm and axes (UE world, origin at the
map's SW corner), so a sim pose drops straight onto this level. Re-runnable: rebuilds the level from nothing.
Facades get flush window panels per floor (not protruding boxes: G0 note N3); roofs get a parapet RING of the map's
parapet_cm (the sim's LOS uses that height), not a slab. Zones are placed as labelled TargetPoints for debugging.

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
importlib.reload(G)        # the editor's Python keeps modules between runs

LEVEL = "/Game/World/L_Block01"
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
MAP = os.path.join(REPO, "data", "map", "block01.grid.json")
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
RNG = random.Random(1968)
WIN_W, WIN_H, WIN_GAP = 140, 170, 300   # cm
WALL_T = 30                             # parapet ring thickness, cm


def rect_box(mats, tone, r, z0, z1, label=None):
    x0, y0, x1, y1 = r
    return G.box(mats, tone, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), label=label)


def facade_windows(mats, r, h, floors):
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
                    c = (a + WIN_W / 2, fixed + out * 1, z) if along == "x" else (fixed + out * 1, a + WIN_W / 2, z)
                    s = (WIN_W, 2, WIN_H) if along == "x" else (2, WIN_W, WIN_H)
                    G.box(mats, "window", c, s)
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


def main():
    m = json.load(open(MAP, encoding="utf-8"))
    size = m["size_cells"][0] * m["cell_cm"] if isinstance(m["size_cells"], list) else m["size_cells"] * m["cell_cm"]
    G.fresh_level(LEVEL)
    mats = G.materials()

    rect_box(mats, "dust", (-2000, -2000, size + 2000, size + 2000), -100, 0, label="ground")
    for s in m["streets"]:
        rect_box(mats, "asphalt", s["rect_cm"], -8, 2, label=s["name"])
    rect_box(mats, "asphalt", m["intersection"]["rect_cm"], -8, 3, label=m["intersection"]["name"])
    for c in m.get("courtyards", []):
        rect_box(mats, "concrete", c["rect_cm"], -8, 1, label=c["name"])
    for b in m["buildings"]:
        tone = "concrete" if b["id"] % 3 else "concrete_dk"
        rect_box(mats, tone, b["rect_cm"], 0, b["height_cm"], label=b["name"])
        parapet(mats, b["rect_cm"], b["height_cm"], m["parapet_cm"])
        facade_windows(mats, b["rect_cm"], b["height_cm"], b.get("floors", 1))
    floors(mats, m)
    markers(mats, m)
    for name, p in m.get("zones", {}).items():
        tp = G.eas.spawn_actor_from_class(unreal.TargetPoint, unreal.Vector(p[0], p[1], 0))
        tp.set_actor_label(f"zone_{name}")
    G.log(f"block01: {len(m['buildings'])} buildings, {len(m['streets'])} streets, size {size} cm")

    G.lights(center=(size / 2, size / 2))
    les.save_current_level()
    unreal.EditorAssetLibrary.save_directory("/Game/World")
    G.log("saved " + LEVEL)


main()
