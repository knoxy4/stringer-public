"""Helpers for tools/replay_check.ps1 (stdlib only).

  replay_check.py format <input.jsonl>
      every line must be byte-identical to serde_json's output for the same value (sorted keys, no spaces):
      the UE writer has to produce exactly what `stringer_bench --log-out` writes.
  replay_check.py footer <input.jsonl>
      prints the footer as JSON: {"final_hash": .., "ticks": .., "shots": [[id, tick, score, subject_pm, timing_pm, flags], ..]}
  replay_check.py shots --dll <stringer_sim.dll> --log <input.jsonl> --shots <run/shots.json>
      replays the log through the sim DLL (ctypes, the header's ABI version) and compares the final hash and EVERY field of every
      ShotResult with what UE recorded. Exit 0 only on an exact match.
"""
import ctypes as C
import json
import sys

FIELDS = ["move_x", "move_y", "yaw_md", "pitch_md", "focal_mm", "focus_cm", "aperture_x10", "shutter_denom",
          "iso", "posture", "shutter_press", "floor_action", "hide_spot", "roll_md"]


class InputFrame(C.Structure):
    _fields_ = [("tick", C.c_uint32), ("move_x", C.c_int32), ("move_y", C.c_int32), ("yaw_md", C.c_int32),
                ("pitch_md", C.c_int32), ("focal_mm", C.c_int32), ("focus_cm", C.c_int32),
                ("aperture_x10", C.c_int32), ("shutter_denom", C.c_int32), ("iso", C.c_int32),
                ("posture", C.c_uint8), ("shutter_press", C.c_uint8), ("floor_action", C.c_uint8),
                ("hide_spot", C.c_uint8), ("roll_md", C.c_int32)]


class StepOut(C.Structure):
    _fields_ = [("hash", C.c_uint64), ("tick", C.c_uint32), ("flags", C.c_uint32), ("player_x", C.c_int32),
                ("player_y", C.c_int32), ("player_z", C.c_int32), ("player_yaw_md", C.c_int32),
                ("player_pitch_md", C.c_int32), ("detection_pm", C.c_uint32), ("last_shot_id", C.c_uint32),
                ("agent_count", C.c_uint16), ("cue_id", C.c_uint16), ("cue_arg", C.c_uint16), ("stage", C.c_uint8),
                ("player_level", C.c_uint8), ("player_posture", C.c_uint8), ("frames_left", C.c_uint8),
                ("hide_spot", C.c_uint8), ("reserved0", C.c_uint8)]


SHOT_FIELDS = [("shot_id", C.c_uint32), ("tick", C.c_uint32), ("cam_x", C.c_int32), ("cam_y", C.c_int32),
               ("cam_z", C.c_int32), ("yaw_md", C.c_int32), ("pitch_md", C.c_int32), ("focal_mm", C.c_int32),
               ("focus_cm", C.c_int32), ("aperture_x10", C.c_int32), ("shutter_denom", C.c_int32),
               ("iso", C.c_int32), ("score", C.c_int32), ("subject_pm", C.c_int32), ("face_pm", C.c_int32),
               ("timing_pm", C.c_int32), ("focus_pm", C.c_int32), ("blur_pm", C.c_int32),
               ("exposure_pm", C.c_int32), ("horizon_pm", C.c_int32), ("subjects_visible", C.c_uint16),
               ("primary_agent", C.c_uint16), ("stage", C.c_uint8), ("level", C.c_uint8), ("flags", C.c_uint8),
               ("posture", C.c_uint8), ("shake_um", C.c_int32), ("yaw_rate_md_s", C.c_int32),
               ("proximity_pm", C.c_int32)]


class ShotResult(C.Structure):
    _fields_ = SHOT_FIELDS


def header_abi() -> int:
    """STRINGER_ABI_VERSION from sim/include/stringer_abi.h: one source, so a version bump can't strand this helper."""
    import re
    from pathlib import Path
    h = (Path(__file__).resolve().parent.parent / "sim" / "include" / "stringer_abi.h").read_text()
    return int(re.search(r"#define STRINGER_ABI_VERSION\s+(\d+)u", h).group(1))


assert C.sizeof(InputFrame) == 48 and C.sizeof(StepOut) == 56 and C.sizeof(ShotResult) == 100


def read_log(path):
    seed, frames, end = None, [], None
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            v = json.loads(line)
            if "stringer_log" in v:
                seed = v["seed"]
            elif "end" in v:
                end = v["end"]
            else:
                frames.extend([v["f"]] * v.get("n", 1))
    return seed, frames, end


def cmd_format(path):
    bad = 0
    with open(path, "rb") as fh:
        data = fh.read()
    if b"\r" in data:
        print("format: CR in log (serde writes LF only)")
        return 1
    for i, raw in enumerate(data.decode("utf-8").split("\n")):
        if not raw:
            continue
        canon = json.dumps(json.loads(raw), separators=(",", ":"), sort_keys=True)
        if canon != raw:
            bad += 1
            if bad <= 3:
                print(f"format: line {i + 1} not canonical\n  got  {raw[:160]}\n  want {canon[:160]}")
    print(f"format: {'ok' if bad == 0 else f'{bad} bad lines'}")
    return 1 if bad else 0


def cmd_footer(path):
    _, _, end = read_log(path)
    print(json.dumps(end))
    return 0 if end else 1


def cmd_shots(dll_path, log_path, shots_path):
    sim_dll = C.CDLL(dll_path)
    sim_dll.stringer_create.restype = C.c_void_p
    sim_dll.stringer_create.argtypes = [C.c_char_p, C.c_uint64]
    sim_dll.stringer_step.argtypes = [C.c_void_p, C.POINTER(InputFrame), C.POINTER(StepOut)]
    sim_dll.stringer_shot.argtypes = [C.c_void_p, C.c_uint32, C.POINTER(ShotResult)]
    sim_dll.stringer_hash.restype = C.c_uint64
    sim_dll.stringer_hash.argtypes = [C.c_void_p]
    sim_dll.stringer_destroy.argtypes = [C.c_void_p]
    sim_dll.stringer_version.restype = C.c_uint32
    want = header_abi()
    if sim_dll.stringer_version() != want:
        print(f"shots: DLL ABI v{sim_dll.stringer_version()}, header says v{want}")
        return 1
    seed, frames, end = read_log(log_path)
    sim = sim_dll.stringer_create(None, seed)
    out = StepOut()
    for t, f in enumerate(frames):
        fr = InputFrame(t, *f)
        rc = sim_dll.stringer_step(sim, C.byref(fr), C.byref(out))
        if rc < 0:
            print(f"shots: step rc {rc} at tick {t}")
            return 1
    got_hash = f"{sim_dll.stringer_hash(sim):016x}"
    got = []
    for i in range(256):
        s = ShotResult()
        if sim_dll.stringer_shot(sim, i, C.byref(s)) != 0:
            break
        got.append({k: getattr(s, k) for k, _ in SHOT_FIELDS})
    sim_dll.stringer_destroy(sim)
    with open(shots_path, encoding="utf-8") as fh:
        want = json.load(fh)
    fails = 0
    if end and end["final_hash"] != got_hash:
        print(f"shots: hash {got_hash} != UE {end['final_hash']}")
        fails += 1
    if len(got) != len(want):
        print(f"shots: {len(got)} shots replayed, UE recorded {len(want)}")
        fails += 1
    for g, w in zip(got, want):
        diff = [k for k, _ in SHOT_FIELDS if g[k] != w[k]]
        if diff:
            fails += 1
            print(f"shots: shot {w['shot_id']} differs in {diff}")
    print(f"shots: dll replay ticks {len(frames)} hash {got_hash}; {len(got)} ShotResults x {len(SHOT_FIELDS)} fields "
          f"{'all equal' if fails == 0 else f'{fails} mismatches'}")
    return 1 if fails else 0


def main(argv):
    if len(argv) >= 2 and argv[0] == "format":
        return cmd_format(argv[1])
    if len(argv) >= 2 and argv[0] == "footer":
        return cmd_footer(argv[1])
    if argv and argv[0] == "shots":
        a = dict(zip(argv[1::2], argv[2::2]))
        return cmd_shots(a["--dll"], a["--log"], a["--shots"])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
