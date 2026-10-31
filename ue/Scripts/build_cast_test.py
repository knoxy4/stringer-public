"""Builds /Game/Cast/L_CastTest: one cast member walking on bare ground under the street's sun, for checking a build's fit and
clothes. It is not the G0 street, so its frames can be opened freely. Pass the preset's name, and optionally a second one to
walk alongside as a soldier.

    UnrealEditor-Cmd.exe Stringer.uproject -run=pythonscript -script=".../build_cast_test.py Bruce" -unattended -nullrhi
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

LEVEL = "/Game/Cast/L_CastTest"
WALK = unreal.load_asset("/Game/CAGED/Act/Anims/Act_MF_Unarmed_Walk_Fwd")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = greybox_lib.fresh_level(LEVEL)
M = D.materials()
D.box(M["pave"], (0, 0, -10), (30000, 30000, 20))
D.figure(sys.argv[1], (-1200, -80, 0), 0.0, WALK, speed=150.0, tags=("LookSubject",))
if len(sys.argv) > 2:      # a second build alongside, dressed as a soldier
    D.figure(sys.argv[2], (-1200, 90, 0), 0.0, WALK, speed=150.0, shirt=M["olive_top"], trousers=M["olive_legs"], shaved=True,
             head_mesh=unreal.load_asset(f"{D.DIR}/SM_Helmet"), head_offset=D.HELMET_OFFSET)
eas.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(0, 0, -3000))
D.lights(-24.0, 215.0)
les.save_current_level()
unreal.log("STRINGER cast test: saved " + LEVEL + " with " + sys.argv[1])
