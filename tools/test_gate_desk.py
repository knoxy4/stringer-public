"""Gate desk rules, on a throwaway root with fake files and stubbed tools. Never touches the real capture, GATES.md or ledger.

    python3 tools/test_gate_desk.py        (stdlib only, portable: ci.sh runs it)
"""
import importlib.util
import json
import os
import subprocess
import tempfile
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("gate_desk", HERE / "gate_desk.py")
gd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gd)

GATES_MD = """# GATES

## Signature
Knox

## Amendments
**A1**

Seal: pending Knox's own commit (author `knx`). A lane commit isn't the seal.

## Results log
| Gate | Date | Knox verdict | Grader | Notes |
|---|---|---|---|---|
"""


def game_unlocked(text: str) -> bool:
    """UStringerDarkroom::GateUnlocked, line for line: the desk's rows must drive the real lock correctly."""
    in_log = False
    for line in text.splitlines():
        if line.startswith("## "):
            in_log = "Results log" in line
            continue
        if not in_log or not line.lstrip().startswith("|"):
            continue
        cells = line.split("|")
        if len(cells) < 4:
            continue
        g, v = cells[1].strip(), cells[3].strip()
        if g.startswith("G0") and v and not v.startswith("-") and v != "—":
            return True
    return False


class StubDesk(gd.Desk):
    def __init__(self, root, clock):
        super().__init__(root, "g0c", clock)
        self.commits, self.launches, self.claude_calls, self.answers = [], [], [], []

    def knx_commit(self, paths, message):
        self.commits.append(message)
        return "abc1234"

    def uncommitted(self):
        return 0

    def unpushed(self):
        return 0

    def thor_status(self):
        return "free"

    def call_claude(self, prompt, folder, schema):
        self.claude_calls.append(sorted(p.name for p in folder.iterdir()))
        return self.answers.pop(0)

    def run_foil(self, shots, sub, foils, process):
        out = shots / ("print" if sub == "dev" else f"print_{sub}")
        pack = out / "grader_foil"
        pack.mkdir(parents=True, exist_ok=True)
        items = {}
        for i in range(12 + gd.FOIL_COUNT):
            tag = f"img_{i + 1:02d}.png"
            (pack / tag).write_bytes(b"x")
            items[tag] = {"source": f"n{i}", "kind": "game" if i < 12 else "real"}
        (out / "grader_foil_key.json").write_text(json.dumps({"items": items}))

    def spawn_play(self, args):
        self.launches.append(args)

    def run_seal(self, seed_set, n):
        d = self.root / "runs" / seed_set
        d.mkdir(parents=True, exist_ok=True)
        (d / "commitment.txt").write_text("hash\n")

    def run_replay_check(self, run_dir):
        return True, "ok replay seed 123456 verified"


def tags(n, start=1):
    return [f"img_{i:02d}.png" for i in range(start, start + n)]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.now = datetime(2026, 10, 30, 12, 0, 0)
        (self.root / "docs").mkdir()
        (self.root / "docs" / "GATES.md").write_text(GATES_MD, encoding="utf-8", newline="\n")
        shots = self.root / "_shots" / "look" / "g0c"
        shots.mkdir(parents=True)
        (shots / "meta.json").write_text(json.dumps({"shots": [{"name": f"{i:02d}_f", "iso": 400} for i in range(1, 13)]}))
        captured = (self.now - timedelta(days=2)).timestamp()
        os.utime(shots / "meta.json", (captured, captured))
        for sub in ("print", "print_dev_hard", "print_dev_soft"):
            (shots / sub).mkdir()
            (shots / sub / "contact_sheet.png").write_bytes(b"png")
            (shots / sub / "prints_4x6.pdf").write_bytes(b"pdf")
            (shots / sub / "grader_key.json").write_text("{}")
        clip = self.root / "_shots" / "clip" / "g0c"
        clip.mkdir(parents=True)
        (clip / "clip_dev_hard.mp4").write_bytes(b"mp4")
        self.foils = self.root / "foils"
        self.foils.mkdir()
        for i in range(gd.FOIL_COUNT):
            (self.foils / f"p{i}.jpg").write_bytes(b"j")
        self.desk = StubDesk(self.root, lambda: self.now)

    def tearDown(self):
        self.tmp.cleanup()

    def do(self, name, **f):
        return self.desk.act({"do": name, **f})

    def refused(self, name, **f):
        with self.assertRaises(gd.Refuse):
            self.do(name, **f)

    def wait_job(self):
        for _ in range(200):
            if self.desk.job and self.desk.job["state"] != "running":
                break
            time.sleep(0.01)
        job, self.desk.job = self.desk.job, None
        return job

    def to_g0c(self):
        self.do("seal")
        self.do("pick", setting="dev_hard")
        self.do("g0a", frame=["1", "5", "7"])
        self.do("clip_start")
        self.do("clip_end")
        self.do("g0b", answer="y")

    def grade(self, game_real):
        self.desk.answers.append({"real": tags(game_real) + tags(gd.FOIL_COUNT - game_real, 13), "notes": {}})
        self.do("g0c", foils=str(self.foils), process="film")
        job = self.wait_job()
        self.assertEqual(job["state"], "done", job["msg"])

    def pass_g0(self):
        self.to_g0c()
        self.grade(4)
        self.do("verdict", gate="G0", verdict="PASS")

    def keep(self, gate, slot, stamp, wire_ago=None):
        d = self.root / "runs" / gate.lower() / f"run{slot}-{stamp:%Y%m%d-%H%M%S}"
        d.mkdir(parents=True)
        (d / "input.jsonl").write_text("{}\n")
        (d / "result.json").write_text(json.dumps({"seed": 77, "ticks": 36000}))
        if wire_ago is not None:
            (d / "wire.json").write_text("{}")
            t = (self.now - timedelta(minutes=wire_ago)).timestamp()
            os.utime(d / "wire.json", (t, t))
        return d


class G0Order(Base):
    def test_nothing_before_seal(self):
        self.refused("pick", setting="dev")
        self.assertTrue("\nSeal: pending" in self.desk.read_gates())

    def test_seal_commits_and_replaces_only_the_line(self):
        self.do("seal")
        text = self.desk.read_gates()
        self.assertTrue(self.desk.sealed())
        self.assertIn("(author `knx`) is the seal", text)
        self.assertIn("**A1**", text)
        self.assertEqual(self.desk.commits, ["Seal GATES amendments A1"])

    def test_a_later_amendment_blocks_results_until_its_own_seal(self):
        self.do("seal"), self.do("pick", setting="dev_hard")
        text = self.desk.read_gates().replace("\n## Results log", "\n**A2 — Screen**\n\nSeal: pending Knox's own commit.\n\n## Results log")
        (self.root / "docs" / "GATES.md").write_text(text, encoding="utf-8", newline="\n")
        self.assertFalse(self.desk.sealed())
        self.assertNotIn("**A1**", self.desk.unsealed_text())
        self.refused("g0a", frame=["1"])
        self.refused_file("frame/1")
        self.refused_file("clip")
        self.do("seal")
        self.assertEqual(self.desk.commits[-1], "Seal GATES amendments A2")
        self.do("g0a", frame=["1"])
        self.assertEqual(self.desk.read_gates().count("Seal: Knox"), 2)

    def test_24h_rule(self):
        self.do("seal")
        captured = (self.now - timedelta(hours=23)).timestamp()
        os.utime(self.root / "_shots" / "look" / "g0c" / "meta.json", (captured, captured))
        self.refused("pick", setting="dev")
        self.now += timedelta(hours=2)
        self.do("pick", setting="dev")

    def test_files_follow_the_order(self):
        self.do("seal")
        self.refused_file("frame/1")
        self.refused_file("clip")
        self.assertTrue(self.desk.file_for("sheet/dev")[0].exists())
        self.do("pick", setting="dev_hard")
        self.refused_file("sheet/dev")
        self.assertEqual(self.desk.file_for("frame/2")[0], self.root / "_shots" / "look" / "g0c" / "dev_hard" / "02_f.png")
        self.refused_file("frame/13")
        self.refused_file("frame/0")
        self.refused_file("frame/1_raw")
        self.refused_file("pdf")
        self.refused_file("clip")
        self.do("g0a", frame=[])
        self.refused_file("clip")
        self.do("clip_start")
        self.assertIn("clip_dev_hard", str(self.desk.file_for("clip")[0]))
        self.do("clip_end")
        self.refused_file("clip")
        self.do("g0b", answer="n")
        self.assertTrue(self.desk.file_for("clip")[0].exists())

    def refused_file(self, what):
        with self.assertRaises(gd.Refuse):
            self.desk.file_for(what)

    def test_keys_are_unreachable(self):
        self.to_g0c()
        for what in ("../grader_key.json", "grader_foil_key.json", "sheet/../grader_key.json", "key"):
            self.refused_file(what)

    def test_setting_is_final_and_row_does_not_unlock_darkroom(self):
        self.do("seal")
        self.do("pick", setting="dev_soft")
        self.refused("pick", setting="dev")
        text = self.desk.read_gates()
        self.assertIn("| G0 setting |", text)
        self.assertFalse(game_unlocked(text))

    def test_clip_once_with_logged_failure(self):
        self.do("seal"), self.do("pick", setting="dev_hard"), self.do("g0a", frame=[])
        self.do("clip_start")
        self.refused("clip_start")
        self.do("clip_failed", note="black")
        self.do("clip_start")
        # Survives a restart: the state comes from the file.
        fresh = StubDesk(self.root, lambda: self.now)
        self.assertTrue(fresh.g0_state()["clip_start"])
        self.assertEqual([e["event"] for e in fresh.ledger.of("G0")].count("clip_failed"), 1)

    def test_old_print_click_is_voided_in_the_row(self):
        self.do("seal"), self.do("pick", setting="dev_hard")
        self.desk.ledger.add("G0", "printed")    # The real ledger's 07:32:25 line: A5 voids it, it stays on file.
        self.do("g0a", frame=["1", "2", "3"]), self.do("clip_start"), self.do("clip_end"), self.do("g0b", answer="y")
        self.grade(4)
        self.do("verdict", gate="G0", verdict="PASS")
        text = self.desk.read_gates()
        self.assertIn("judged on screen (A5)", text)
        self.assertIn("false print click voided by A5", text)

    def test_answers_are_written_once(self):
        self.to_g0c()
        self.refused("g0a", frame=["1"])
        self.refused("g0b", answer="n")

    def test_grader_needs_12_foils(self):
        self.to_g0c()
        (self.foils / "p0.jpg").unlink()
        self.refused("g0c", foils=str(self.foils), process="film")

    def test_grader_is_blind_and_scored(self):
        self.to_g0c()
        self.grade(5)
        self.assertEqual(self.desk.claude_calls[0], tags(12 + gd.FOIL_COUNT))
        s = self.desk.g0_state()
        self.assertEqual(s["grader"]["game_real"], 5)
        self.assertNotIn("p0.jpg", json.dumps(s["grader"]))
        self.refused("g0c", foils=str(self.foils), process="film")

    def test_malformed_grader_reruns_once_and_is_logged(self):
        self.to_g0c()
        self.desk.answers += [{"real": tags(12), "notes": {}}, {"real": tags(gd.FOIL_COUNT), "notes": {}}]
        self.do("g0c", foils=str(self.foils), process="film")
        self.assertEqual(self.wait_job()["state"], "done")
        self.assertEqual(len([e for e in self.desk.ledger.of("G0") if e["event"] == "grader_invalid"]), 1)

    def test_pass_refused_when_criteria_fail(self):
        self.to_g0c()
        self.grade(3)
        self.refused("verdict", gate="G0", verdict="PASS")
        self.refused("verdict", gate="G0", verdict="FAIL")
        self.do("verdict", gate="G0", verdict="FAIL", failures="frame 3 reads as a render")
        self.assertEqual(self.desk.outcome("G0"), "FAIL")
        self.assertEqual(self.desk.g0_state()["capture"], "g0d")

    def test_pass_row_unlocks_darkroom_and_records_a3_slip(self):
        self.pass_g0()
        text = self.desk.read_gates()
        self.assertTrue(game_unlocked(text))
        self.assertIn("| G0 | 2026-10-30 | PASS | 4/12 game frames real", text)
        self.assertIn("A3 said 2026-10-29", text)
        self.assertIn("changed after G0.a and G0.b were logged (A6: GATES calls that an automatic fail; Knox overruled it)", text)
        self.assertEqual(self.desk.outcome("G0"), "PASS")

    def test_second_fail_is_rethink(self):
        self.to_g0c()
        self.grade(0)
        self.do("verdict", gate="G0", verdict="FAIL", failures="all")
        d = self.root / "_shots" / "look" / "g0d"
        d.mkdir()
        (d / "meta.json").write_text((self.root / "_shots" / "look" / "g0c" / "meta.json").read_text())
        old = (self.now - timedelta(days=2)).timestamp()
        os.utime(d / "meta.json", (old, old))
        for sub in ("print", "print_dev_hard", "print_dev_soft"):
            (d / sub).mkdir()
        (self.root / "_shots" / "clip" / "g0d").mkdir()
        self.do("pick", setting="dev_hard")
        self.do("g0a", frame=["1", "2", "3"]), self.do("clip_start"), self.do("clip_end"), self.do("g0b", answer="y")
        self.grade(4)
        self.do("verdict", gate="G0", verdict="FAIL", failures="still reads as a render")
        self.assertEqual(self.desk.outcome("G0"), "RETHINK")
        self.assertIn("FAIL (RETHINK)", self.desk.read_gates())
        self.refused("verdict", gate="G0", verdict="FAIL", failures="again")

    def test_pages_render_at_every_step(self):
        for gate in gd.GATES:
            self.desk.page(gate)
        self.do("seal")
        self.desk.page("G0")
        self.do("pick", setting="dev")
        self.assertIn('src="/file/frame/12"', self.desk.page("G0"))
        self.do("g0a", frame=["1", "2", "3"])
        self.desk.page("G0")
        self.do("clip_start")
        self.desk.page("G0")
        self.do("clip_end")
        self.assertIn("press the shutter", self.desk.page("G0"))
        self.do("g0b", answer="y")
        self.assertIn("OPSEC", self.desk.page("G0"))
        self.desk.answers.append({"real": tags(gd.FOIL_COUNT), "notes": {}})
        self.do("g0c", foils=str(self.foils), process="plain")
        self.wait_job()
        page = self.desk.page("G0")
        self.assertIn("Log PASS", page)
        for g in gd.GATES:
            self.desk.page(g)

    def test_confirm_text_survives_html_escaping(self):
        form = self.desk.form("x", "", confirm="It can't be changed.")
        self.assertIn("confirm(&quot;It can&#x27;t be changed.&quot;)", form)


BENCH_OK = "\n".join(
    f"g2 seed {1000 + i} site site_lane      prompt t=500s mark t=501s{' (auto: no press)' if i == 4 else ''} level 0 pos (-10,20) {900 + i} cm from site -> {'IN ZONE' if i < hits else 'miss'}"
    for hits in [3] for i in range(5)) + "\nG2: 3/5 markers in the good-frame zone (GATES.md G2 passes at >= 3 of 5)\n"


class G2(Base):
    def setUp(self):
        super().setUp()
        (self.root / "data" / "cues").mkdir(parents=True)
        (self.root / "data" / "cues" / "lines_day01.json").write_text(json.dumps(
            {"lines": {"r_site_lane_0": "[PH] x", "r_site_lane_1": "real", "r_cp_0": "[PH] y"}}))
        self.desk.run_bench_g2 = lambda logs: BENCH_OK
        self.do("seal")

    def play_five(self):
        self.do("seal_seeds", gate="G2") if not self.desk.seeds_sealed("G2") else None
        base = self.now - timedelta(minutes=10)
        for i in range(1, 6):
            self.do("launch", gate="G2")
            self.keep("G2", i, base + timedelta(minutes=i))

    def test_launches_run_one_at_a_time_in_order(self):
        self.refused("launch", gate="G2")
        self.do("seal_seeds", gate="G2")
        self.do("launch", gate="G2")
        self.assertEqual(self.desk.launches[0], ["-G2", "1", "-SeedSet", "g2"])
        self.refused("launch", gate="G2")
        self.do("void", gate="G2", slot="1", reason="editor crashed on load")
        self.do("launch", gate="G2")
        self.assertEqual(self.desk.launches[1], ["-G2", "1", "-SeedSet", "g2"])
        self.assertEqual(self.desk.pending_launches("G2"), [1])

    def test_void_needs_reason_and_an_open_launch(self):
        self.do("seal_seeds", gate="G2")
        self.do("launch", gate="G2")
        self.refused("void", gate="G2", slot="1", reason="")
        self.refused("void", gate="G2", slot="2", reason="nope")

    def test_scored_only_after_five_and_seed_stays_hidden(self):
        self.do("seal_seeds", gate="G2")
        self.refused("g2_score")
        self.play_five()
        self.do("g2_score")
        self.assertEqual(self.wait_job()["state"], "done")
        ledger = (self.root / "docs" / "gate_ledger.jsonl").read_text()
        self.assertNotIn("100", ledger.split('"score"')[1].split('"dist_cm"')[0])
        self.assertNotIn("site_lane", ledger)
        self.assertNotIn("site_lane", self.desk.page("G2"))
        self.do("verdict", gate="G2", verdict="PASS")
        text = self.desk.read_gates()
        self.assertIn("| G2 | 2026-10-30 | PASS | bench 3/5", text)
        self.assertIn("ran on 1 [PH] radio_site lines", text)

    def test_third_fail_is_rethink_with_fresh_seeds_each_cycle(self):
        self.desk.run_bench_g2 = lambda logs: BENCH_OK.replace("IN ZONE", "miss")
        for cycle, seed_set in enumerate(("g2", "g2r1", "g2r2")):
            self.assertEqual(self.desk.seed_set("G2"), seed_set)
            self.play_five()
            self.assertEqual(self.desk.launches[-1][-1], seed_set)
            self.do("g2_score")
            self.wait_job()
            self.refused("verdict", gate="G2", verdict="PASS")
            self.do("verdict", gate="G2", verdict="FAIL", failures="misses")
            self.now += timedelta(hours=1)
        self.assertEqual(self.desk.outcome("G2"), "RETHINK")

    def test_bench_parser_matches_the_real_format(self):
        rows = gd.score_bench(BENCH_OK)
        self.assertEqual(len(rows), 5)
        self.assertEqual([r["in_zone"] for r in rows], [True, True, True, False, False])
        self.assertTrue(rows[4]["auto"])
        self.assertNotIn("seed", json.dumps(rows))


class G4G6(Base):
    def open_g4(self):
        self.pass_g0()
        self.desk.run_bench_g2 = lambda logs: BENCH_OK
        self.now += timedelta(minutes=1)
        self.do("seal_seeds", gate="G2")
        for i in range(1, 6):
            self.do("launch", gate="G2")
            self.keep("G2", i, self.now + timedelta(seconds=i))
        self.do("g2_score")
        self.wait_job()
        self.do("verdict", gate="G2", verdict="PASS")

    def test_locked_in_order(self):
        self.do("seal")
        self.assertTrue(self.desk.blocked("G4"))
        self.assertTrue(self.desk.blocked("G6"))
        self.refused("launch", gate="G4")

    def test_g4_full_path_and_clock(self):
        self.open_g4()
        self.assertIsNone(self.desk.blocked("G4"))
        self.do("seal_seeds", gate="G4")
        self.now += timedelta(hours=1)
        self.do("launch", gate="G4")
        self.assertEqual(self.desk.launches[-1], ["-Gate", "g4", "-Slot", "1"])
        a = self.keep("G4", 1, self.now - timedelta(minutes=25), wire_ago=0)
        self.do("launch", gate="G4")
        self.assertEqual(self.desk.launches[-1], ["-Gate", "g4", "-Slot", "2"])
        b = self.keep("G4", 2, self.now - timedelta(minutes=45), wire_ago=0)
        self.do("run_answers", run=a.name, blockers="", submit="y")
        self.do("run_answers", run=b.name, blockers="", submit="y")
        self.do("g4_replay")
        self.wait_job()
        self.assertNotIn("123456", (self.root / "docs" / "gate_ledger.jsonl").read_text())
        self.desk.answers.append({"agrees": False, "dissent": "run 2 ran long"})
        self.do("second", gate="G4")
        self.wait_job()
        self.assertTrue(any("evidence.md" in c for c in self.desk.claude_calls))
        arith = self.desk.arith("G4")
        self.assertFalse(arith["ok"])     # run 2 took 45 min
        self.refused("verdict", gate="G4", verdict="PASS")
        self.do("verdict", gate="G4", verdict="FAIL", failures="run 2 over time")
        self.assertIn("DISSENT: run 2 ran long", self.desk.read_gates())
        self.assertEqual(self.desk.outcome("G4"), "FAIL")
        self.now += timedelta(hours=1)
        self.do("launch", gate="G4")
        self.assertEqual(self.desk.launches[-1][-1], "3")   # A retry never reuses a seed.

    def test_g6_days_answers_and_wire_order(self):
        self.open_g4()
        self.desk.ledger.add("G4", "verdict", verdict="PASS", cell="PASS", failures="", numbers=[])
        self.do("seal_seeds", gate="G6")
        for day in range(3):
            self.now += timedelta(days=1)
            self.do("launch", gate="G6")
            slot = day + 1
            self.do("g6_answers", slot=str(slot), replay_now="y" if day else "n", tense="4", show="y")
            self.keep("G6", slot, self.now - timedelta(minutes=20), wire_ago=-5 if day else 5)
            if day < 2:
                self.refused("launch", gate="G6")
        self.desk.answers.append({"agrees": True, "dissent": ""})
        self.do("second", gate="G6")
        self.wait_job()
        arith = self.desk.arith("G6")
        self.assertTrue(arith["ok"])
        self.assertIn("WIRE BEFORE ANSWERS", arith["notes"])
        self.do("verdict", gate="G6", verdict="PASS")
        self.assertIn("| G6 |", self.desk.read_gates())


class RealGitCommit(Base):
    def test_commit_uses_knx_identity_and_named_paths_only(self):
        git = lambda *a: subprocess.run(["git", "-C", str(self.root), *a], capture_output=True, text=True, check=True).stdout.strip()
        git("init", "-q")
        (self.root / "other.txt").write_text("spec's work")
        git("add", "docs/GATES.md")
        git("-c", "user.name=knx", "-c", "user.email=knx@example.invalid", "commit", "-qm", "first")
        real = gd.Desk(self.root, "g0c", lambda: self.now)
        real.act({"do": "seal"})
        self.assertEqual(git("log", "-1", "--format=%an <%ae>"), "knx <knx@example.invalid>")
        self.assertEqual(sorted(git("show", "--name-only", "--format=", "HEAD").split()), ["docs/GATES.md", "docs/gate_ledger.jsonl"])
        self.assertIn("?? other.txt", git("status", "--porcelain"))


if __name__ == "__main__":
    unittest.main(verbosity=1)
