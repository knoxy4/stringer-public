"""Builds /Game/World/Perf/L_PerfCrowd: a copy of the dressed G0 street with the game's full crowd of 32 (6 army, 4 militia,
20 crowd, 2 medics, as in BUILD_PLAN), for tools\\perf_sweep.ps1. L_LookTest is only read. Its 8 figures stay; the 24 added
here carry the PerfExtra tag, so a run can drop back to the street as G0 saw it. tools/run_stringer.ps1 removes the old copy first.

    UnrealEditor-Cmd.exe Stringer.uproject -run=pythonscript -script=".../build_perf_crowd.py" -unattended -nullrhi
(tools/run_stringer.ps1 perfcrowd does this under the editor lease.)
"""
import importlib
import os
import random
import sys
import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dressed_lib as D
importlib.reload(D)

LEVEL = "/Game/World/Perf/L_PerfCrowd"
TEMPLATE = "/Game/World/L_LookTest"
EAL = unreal.EditorAssetLibrary
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
WALK = unreal.load_asset("/Game/CAGED/Act/Anims/Act_MF_Unarmed_Walk_Fwd")
IDLE = unreal.load_asset("/Game/CAGED/Act/Anims/Act_MM_Idle")
AIM = unreal.load_asset("/Game/Anims/MH/MH_MF_Rifle_Idle_ADS")
MEN = ("Bruce", "Jorge", "Kelvin", "Mateo", "Orlando", "Victor")
WOMEN = ("Ada", "Asha", "Grace", "Jelena")
EXTRA = ("PerfExtra",)
RNG = random.Random(32)


def asset(name):
    return unreal.load_asset(f"{D.DIR}/{name}")


def crowd():
    """The 24 on top of the street's own 8 (1 subject, 3 soldiers, 4 bystanders)."""
    top, olive, helmet, rifle = asset("MI_OliveTop"), asset("MI_OliveLegs"), asset("SM_Helmet"), asset("SM_RifleDark")
    shirts = [asset(f"MI_Shirt_var{n}") for n in (2, 3, 4)]
    for x, y in ((1760, -430), (1800, 210), (2010, 560)):       # army: 6 with the street's 3
        D.figure(RNG.choice(MEN), (x, y, 0), 180.0, AIM, start=RNG.uniform(0, 2), tags=EXTRA, shirt=top, trousers=olive,
                 shaved=True, head_mesh=helmet, head_offset=D.HELMET_OFFSET, rifle=rifle)
    for x, y in ((1240, -520), (1310, 500), (-1650, 420), (-1720, -480)):       # militia
        D.figure(RNG.choice(MEN), (x, y, 0), RNG.uniform(0, 360), AIM, start=RNG.uniform(0, 2), tags=EXTRA, shirt=RNG.choice(shirts),
                 trousers=olive, rifle=rifle)
    for i in range(14):         # crowd: 20 with the subject, the street's 4 bystanders and the hero below; the first 8 walk
        walks = i < 8
        y = RNG.uniform(-560, 560)
        D.figure(RNG.choice(MEN + WOMEN), (RNG.uniform(-1100, 1300), y, 0), RNG.choice((0.0, 180.0)) if walks else RNG.uniform(0, 360), WALK if walks else IDLE,
                 start=RNG.uniform(0, 2), tags=EXTRA + (("PerfWalk",) if walks else ()), shirt=RNG.choice(shirts), shaved=RNG.random() < 0.6)
    # Bareheaded and standing still: the runner's close_face vantage stands in front of them, the worst case for hair.
    D.figure("Grace", (200, -100, 0), 180.0, IDLE, start=1.1, tags=EXTRA + ("PerfHero",), shirt=shirts[0])
    for name, x, y in (("Jelena", 620, -250), ("Mateo", 680, -170)):      # medics
        D.figure(name, (x, y, 0), RNG.uniform(0, 360), IDLE, start=RNG.uniform(0, 2), tags=EXTRA, shirt=shirts[2], trousers=olive, shaved=True)


def main():
    if not les.new_level_from_template(LEVEL, TEMPLATE):
        raise RuntimeError("could not copy " + TEMPLATE)
    crowd()
    n = sum(1 for a in eas.get_all_level_actors() if a.get_class() == D.WALKER)
    if n != 32:
        raise RuntimeError(f"expected 32 figures, got {n}")
    les.save_current_level()
    unreal.log(f"STRINGER perf crowd: saved {LEVEL} with {n} figures")


main()
