"""Gate desk: Knox's one place to finish G0-G6 (GATES.md A4). A local web page, loopback only.

    C:/Python313/python.exe tools/gate_desk.py [--port 8765] [--no-open] [--capture g0c]

It walks each gate in the signed order and blocks a later step until the earlier answer exists. Every answer goes to
docs/gate_ledger.jsonl (append-only, timestamped) and every verdict to the GATES.md results log, committed as knx
by Knox's click. The desk does the arithmetic on the signed criteria; the verdict stays Knox's, and it refuses to record
a PASS the arithmetic doesn't support. It never serves an answer key, and never shows a hidden G2/G4/G6 seed.
Stdlib only, except that g0_foil.py (a subprocess) needs numpy + Pillow. Agents test it with test_gate_desk.py, never
on the real capture: the frames and the clip stay unseen until Knox judges them (N4).
"""
import argparse
import hashlib
import html
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import traceback
import urllib.parse
import webbrowser
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL = "claude-opus-5-5"
GATES = ["G0", "G2", "G4", "G6"]
DUE = {"G0": date(2026, 11, 1), "G2": date(2026, 11, 15), "G4": date(2026, 11, 29), "G6": date(2026, 12, 13)}
NAMES = {"G0": "The look", "G2": "Readability", "G4": "First full run", "G6": "Verdict"}
# Same dials as tools/g0_pack.ps1.
SETTINGS = {
    "dev": ("mid", []),
    "dev_hard": ("hard", ["SPREAD=1.5", "BLACK_POINT=0.06"]),
    "dev_soft": ("soft", ["SPREAD=2.3", "BLACK_POINT=0.03"]),
}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}
G0C_BAR, G0A_BAR, G2_BAR, G4_MINUTES, G6_BAR = 4, 3, 3, 30, 2
FOIL_COUNT = 19    # GATES A6 (A1 sealed 12).
SEED_SLOTS = {"g4": 8, "g6": 5}
BENCH_LINE = re.compile(
    r"^g2 seed \d+ site \S+\s+prompt t=(\d+)s mark t=(\d+)s( \(auto: no press\))? level \S+ pos \(-?\d+,-?\d+\) "
    r"(\d+) cm from site -> (IN ZONE|miss)$"
)
RUN_DIR = re.compile(r"run(\d+)-(\d{8}-\d{6})")

G0C_PROMPT = """This folder holds {total} black-and-white images, img_01.png to img_{total}.png, in shuffled order, all 1800x1200.
Exactly {real} of them are real photographs. The other {game} are frames rendered by a video game engine and developed through a
film process. Read every image. Then label exactly {real} of them "real": your best judgment of which ones are the real
photographs. Exactly {real}, no more, no fewer, even where you are unsure.

Reply with: real (the {real} file names you label real) and notes (one short line on what decided it, for each of the {total})."""
G0C_SCHEMA = {
    "type": "object",
    "properties": {
        "real": {"type": "array", "items": {"type": "string"}},
        "notes": {"type": "object", "additionalProperties": {"type": "string"}},
    },
    "required": ["real", "notes"],
}
SECOND_SCHEMA = {
    "type": "object",
    "properties": {"agrees": {"type": "boolean"}, "dissent": {"type": "string"}},
    "required": ["agrees", "dissent"],
}
SECOND_PROMPT = """You are the second grader on a pre-registered test of a game. You had no part in building it. The judge
is the player; your job is to read the evidence in this folder (start with evidence.md) against the criteria below and say
whether it supports the numbers logged. A dissent is logged next to the judge's verdict and never overrides it.

Criteria:
{criteria}

Reply with: agrees (true if the evidence supports what was logged) and dissent (empty if you agree, otherwise what you
disagree with, citing the file)."""
G4_CRITERIA = """Two consecutive runs on different hidden seeds. Pass needs all:
G4.a zero blockers; G4.b each run <= 30 min; G4.c the replay check passes on both input logs (live run -> headless replay ->
same timeline hash, same ShotResults); G4.d >= 1 shot per run the player would submit by choice."""
G6_CRITERIA = """3 runs on 3 different days, hidden seeds. Right after each run, before the wire screen, the player logs:
1. Replay now? (y/n) 2. Count of tense moments. 3. Would you show someone? (y/n).
Pass: "replay now = y" on >= 2 of 3. Review the 3 logs and the wire outputs, and write a dissent if you disagree."""
CRITERIA = {
    "G0": "All three: G0.a at least 3 of 12 frames you'd post with no caption saying it's a game. G0.b the 10 s clip makes "
          "you want to press the shutter. G0.c (A1) the blind grader labels at least 4 of the 12 game frames \"real\".",
    "G2": "Play until the prompt at T-60 s before detention; drop a position marker from cues alone. Pass: marker inside "
          "the sim-computed good-frame zone (about 15 m) in at least 3 of 5. Scored by the bench, not by you.",
    "G4": "Two consecutive runs on different hidden seeds. All of: G4.a zero blockers; G4.b each run 30 min or less; "
          "G4.c replay check passes on both logs; G4.d at least 1 shot per run you'd submit by choice.",
    "G6": "3 runs on 3 different days, hidden seeds. Right after each run, before the wire screen, log the three "
          "answers. Pass: \"replay now = y\" on at least 2 of 3.",
}
AFTER = {
    ("G0", "PASS"): "The darkroom is unlocked. Week 1 starts. G2 is next.",
    ("G0", "FAIL"): "One retry day aimed at the failures you named. Spec recaptures as the next g0 letter (lookshots, lookclip, g0_pack); this tab reopens on it.",
    ("G0", "RETHINK"): "Second fail: RETHINK review. Stop and answer: design or plumbing?",
    ("G2", "PASS"): "G4 is next.",
    ("G2", "FAIL"): "Retune cycle: aim at the misses, then this tab reopens with 5 fresh sealed seeds.",
    ("G2", "RETHINK"): "Third fail: swap subtle cues for explicit radio callouts, RETHINK flag logged, proceed to G4.",
    ("G4", "PASS"): "Feature freeze. G6 is next.",
    ("G4", "FAIL"): "Retune: bugs only, no scope adds. This tab reopens on the next two sealed seeds.",
    ("G6", "PASS"): "Pass: un-park the campaign.",
    ("G6", "RETHINK"): "Fail: RETHINK. The witness sim, the scorer and the viewfinder survive as the engine.",
}


class Refuse(Exception):
    """An action the gate order or the signed criteria don't allow; shown to Knox, nothing is written."""


def h(s) -> str:
    return html.escape(str(s), quote=True)


class Ledger:
    def __init__(self, path: Path, clock):
        self.path, self.clock, self.events, self.lock = path, clock, [], threading.Lock()
        if path.exists():
            self.events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def add(self, gate: str, event: str, **fields) -> dict:
        e = {"ts": self.clock().astimezone().isoformat(timespec="seconds"), "gate": gate, "event": event, **fields}
        with self.lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(e, ensure_ascii=False) + "\n")
                f.flush()
                os.fsync(f.fileno())
            self.events.append(e)
        return e

    def of(self, gate: str) -> list:
        return [e for e in self.events if e["gate"] == gate]

    def verdicts(self, gate: str) -> list:
        return [e for e in self.of(gate) if e["event"] == "verdict"]

    def cycle(self, gate: str) -> list:
        """The events since this gate's last verdict: a retry starts clean."""
        evs = self.of(gate)
        last = max((i for i, e in enumerate(evs) if e["event"] == "verdict"), default=-1)
        return evs[last + 1:]

    @staticmethod
    def last(evs: list, event: str):
        return next((e for e in reversed(evs) if e["event"] == event), None)


def parse_ts(ts: str) -> datetime:
    return datetime.fromisoformat(ts[:19])


def check_labels(answer: dict, tags: list, want: int) -> list:
    """The forced split (A1, A6): exactly `want` distinct names from the pack, or the answer doesn't count."""
    real = answer.get("real")
    if not isinstance(real, list) or len(set(real)) != len(real) or len(real) != want:
        raise ValueError(f"not exactly {want} distinct labels: {real!r}")
    unknown = [t for t in real if t not in tags]
    if unknown:
        raise ValueError(f"labels outside the pack: {unknown}")
    return sorted(real)


def score_bench(output: str) -> list:
    """Bench lines -> per-run results with the seed and site dropped: both stay hidden, even in the ledger."""
    rows = []
    for line in output.splitlines():
        m = BENCH_LINE.match(line.strip())
        if m:
            rows.append({"prompt_s": int(m[1]), "mark_s": int(m[2]), "auto": bool(m[3]), "dist_cm": int(m[4]),
                         "in_zone": m[5] == "IN ZONE"})
    return rows


def insert_row(text: str, cells: list) -> str:
    """Adds one row at the end of the results log table."""
    cells = [str(c).replace("|", "/").replace("\r", "").replace("\n", "; ").strip() for c in cells]
    lines = text.split("\n")
    head = next((i for i, line in enumerate(lines) if line.startswith("## ") and "Results log" in line), None)
    if head is None:
        raise Refuse("GATES.md has no results log")
    last = head
    for i in range(head + 1, len(lines)):
        if lines[i].startswith("## "):
            break
        if lines[i].lstrip().startswith("|"):
            last = i
    lines.insert(last + 1, "| " + " | ".join(cells) + " |")
    return "\n".join(lines)


class Desk:
    def __init__(self, root: Path, capture: str = "g0c", clock=datetime.now):
        self.root, self.capture0, self.clock = Path(root), capture, clock
        self.ledger = Ledger(self.root / "docs" / "gate_ledger.jsonl", clock)
        self.lock = threading.RLock()
        self.job = None
        self.flash = None
        self.token = secrets.token_urlsafe(24)

    # ---------------------------------------------------------------------------------------- outside world (tests stub)

    def call_claude(self, prompt: str, folder: Path, schema: dict) -> dict:
        """A fresh agent: empty context, no CLAUDE.md, memory, skills or MCP, Read only, cwd = the evidence folder.
        --bare is not usable here: it drops subscription auth (API key only)."""
        exe = shutil.which("claude")
        if not exe:
            raise RuntimeError("claude CLI not on PATH")
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}
        env.update(CLAUDE_CODE_DISABLE_AUTO_MEMORY="1", CLAUDE_CODE_DISABLE_CLAUDE_MDS="1")
        args = [exe, "-p", "--model", MODEL, "--setting-sources", "", "--strict-mcp-config", "--disable-slash-commands",
                "--tools", "Read", "--no-session-persistence", "--output-format", "json",
                "--json-schema", json.dumps(schema)]
        p = subprocess.run(args, input=prompt, cwd=folder, env=env, capture_output=True, text=True, encoding="utf-8",
                           timeout=1800)
        if p.returncode != 0:
            raise RuntimeError(f"claude exit {p.returncode}: {(p.stderr or p.stdout)[-400:]}")
        envelope = json.loads(p.stdout)
        if envelope.get("structured_output"):
            return envelope["structured_output"]
        return json.loads(re.sub(r"^```(?:json)?|```$", "", envelope.get("result", "").strip()).strip())

    def run_bench_g2(self, logs: list) -> str:
        cargo = shutil.which("cargo") or str(Path.home() / ".cargo" / "bin" / "cargo.exe")
        args = [cargo, "run", "-q", "--release", "-p", "stringer_bench", "--", "g2"]
        for log in logs:
            args += ["--log", str(log)]
        p = subprocess.run(args, cwd=HERE.parent / "sim", capture_output=True, text=True, encoding="utf-8", timeout=900)
        if p.returncode != 0:
            raise RuntimeError(re.sub(r"seed \d+", "seed ?", (p.stderr or p.stdout)[-600:]))
        return p.stdout

    def run_replay_check(self, run_dir: Path):
        p = subprocess.run(["pwsh", "-NoProfile", "-File", str(HERE / "replay_check.ps1"), "-Run", str(run_dir)],
                           capture_output=True, text=True, encoding="utf-8", timeout=900)
        return p.returncode == 0, p.stdout[-1200:]

    def on_real_repo(self) -> bool:
        return self.root.resolve() == HERE.parent

    def run_seal(self, seed_set: str, n: int):
        if not self.on_real_repo():    # g2_seal.py always writes to its own repo.
            raise Refuse("Seeds can't be sealed from a test root.")
        p = subprocess.run([sys.executable, str(HERE / "g2_seal.py"), "seal", "--n", str(n), "--gate", seed_set],
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
        if p.returncode != 0:
            raise RuntimeError(p.stderr or p.stdout)

    def run_foil(self, shots: Path, sub: str, foils: Path, process: str):
        args = [sys.executable, str(HERE / "g0_foil.py"), str(shots), sub, str(foils), "--process", process, "--count", str(FOIL_COUNT)]
        for kv in SETTINGS[sub][1]:
            args += ["--set", kv]
        p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", timeout=900)
        if p.returncode != 0:
            raise RuntimeError(f"g0_foil: {(p.stdout + p.stderr)[-600:]}")

    def spawn_play(self, args: list):
        """Knox's own launch. run_stringer.ps1 refuses agent shells, and so does this."""
        if not self.on_real_repo():
            raise Refuse("The game can't be launched from a test root.")
        if os.environ.get("CLAUDECODE") or os.environ.get("CLAUDE_CODE_ENTRYPOINT"):
            raise Refuse("This desk was started from an agent shell; play is Knox's own launch. Start the desk from your own terminal.")
        subprocess.Popen(["pwsh", "-NoProfile", "-NoExit", "-File", str(HERE / "run_stringer.ps1"), "-Mode", "play", *args],
                         cwd=HERE.parent, creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))

    def thor_status(self) -> str:
        lease = Path(r"C:\Users\KNX\CAGED\tools\thor_lease.ps1")
        if not lease.exists():
            return "thor_lease not found"
        try:
            p = subprocess.run(["pwsh", "-NoProfile", "-File", str(lease), "status"], capture_output=True, text=True,
                               encoding="utf-8", timeout=15)
            return p.stdout.strip() or p.stderr.strip()
        except (OSError, subprocess.TimeoutExpired) as e:
            return f"status unavailable: {e}"

    def git(self, *args, check=True) -> str:
        p = subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, text=True, encoding="utf-8", timeout=120)
        if check and p.returncode != 0:
            raise RuntimeError(f"git {args[0]}: {(p.stderr or p.stdout).strip()[-400:]}")
        return p.stdout.strip()

    def knx_commit(self, paths: list, message: str) -> str:
        """Knox's click, Knox's identity: CLAUDE.md commit rule. Only the named paths go in; returns the short sha."""
        email = self.git("log", "--author=^knx", "-1", "--format=%ae")
        if not email:
            raise RuntimeError("no earlier knx commit to take the identity from")
        self.git("add", "--", *paths)
        self.git("-c", "user.name=knx", "-c", f"user.email={email}", "commit", "-m", message + "\n\nVia tools/gate_desk.py.",
                 "--", *paths)
        return self.git("rev-parse", "--short", "HEAD")

    def evidence_paths(self) -> list:
        paths = ["docs/GATES.md", "docs/gate_ledger.jsonl"]
        return paths + [f"runs/{g}" for g in ("g2", "g4", "g6", "play") if (self.root / "runs" / g).exists()]

    def uncommitted(self) -> int:
        out = self.git("status", "--porcelain", "--", *self.evidence_paths(), check=False)
        return len(out.splitlines())

    def unpushed(self) -> int:
        out = self.git("rev-list", "--count", "@{u}..HEAD", check=False)
        return int(out) if out.isdigit() else 0

    # --------------------------------------------------------------------------------------------- shared gate state

    @property
    def gates_md(self) -> Path:
        return self.root / "docs" / "GATES.md"

    def read_gates(self) -> str:
        return self.gates_md.read_bytes().decode("utf-8")

    def sealed(self) -> bool:
        return "\nSeal: pending" not in self.read_gates()

    def unsealed_text(self) -> str:
        """The amendments the pending seal line covers: everything since the last seal."""
        text = self.read_gates()
        end = text.find("\nSeal: pending")
        prior = text.rfind("\nSeal: Knox", 0, end)
        start = text.find("\n", prior + 1) if prior >= 0 else text.find("## Amendments")
        return text[start:end].strip()

    def unsealed_labels(self) -> str:
        labels = re.findall(r"^\*\*(A\d+)\b", self.unsealed_text(), flags=re.M)
        return f"{labels[0]}-{labels[-1]}" if len(labels) > 1 else "".join(labels)

    def outcome(self, gate: str):
        """PASS, FAIL (retry open), RETHINK (no retry left), or None."""
        v = self.ledger.verdicts(gate)
        if not v:
            return None
        if v[-1]["verdict"] == "PASS":
            return "PASS"
        limit = {"G0": 2, "G2": 3, "G6": 1}.get(gate)
        return "RETHINK" if limit and len(v) >= limit else "FAIL"

    def blocked(self, gate: str):
        """Why this gate can't run yet, or None."""
        if not self.sealed():
            return "Seal the amendments first (G0 tab)."
        if gate == "G4":
            if self.outcome("G0") != "PASS":
                return "G4 needs a G0 pass: the full run goes through the darkroom."
            if self.outcome("G2") not in ("PASS", "RETHINK"):
                return "G4 waits for G2 to pass, or for its third fail (explicit callouts, then proceed)."
        if gate == "G6" and self.outcome("G4") != "PASS":
            return "G6 waits for a G4 pass."
        return None

    def add_row(self, cells: list):
        data = insert_row(self.read_gates(), cells)
        self.gates_md.write_bytes(data.encode("utf-8"))

    def start_job(self, name: str, fn):
        with self.lock:
            if self.job and self.job["state"] == "running":
                raise Refuse(f"Still running: {self.job['name']}")
            self.job = {"name": name, "state": "running", "msg": ""}

        def work():
            try:
                self.job["msg"] = fn() or ""
                self.job["state"] = "done"
            except Exception as e:
                traceback.print_exc()
                self.job["msg"] = str(e)
                self.job["state"] = "failed"

        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------------------------------------------ G0 state

    def g0_capture(self) -> str:
        fails = len(self.ledger.verdicts("G0"))
        return self.capture0[:-1] + chr(ord(self.capture0[-1]) + fails) if self.outcome("G0") != "PASS" else self.capture0

    def g0_state(self) -> dict:
        evs = self.ledger.cycle("G0")
        s = {k: Ledger.last(evs, k) for k in ("pick", "a", "clip_start", "clip_end", "b", "foil", "grader")}
        s["clip_start"] = None
        for e in evs:    # A logged playback failure re-arms the clip; the ledger keeps both events.
            if e["event"] in ("clip_start", "clip_failed"):
                s["clip_start"] = e if e["event"] == "clip_start" else None
        s["capture"] = self.g0_capture()
        s["shots"] = self.root / "_shots" / "look" / s["capture"]
        s["clip_dir"] = self.root / "_shots" / "clip" / s["capture"]
        return s

    def g0_out(self, s: dict, sub: str) -> Path:
        return s["shots"] / ("print" if sub == "dev" else f"print_{sub}")

    def g0_frames(self, s: dict) -> list:
        meta = json.loads((s["shots"] / "meta.json").read_text(encoding="utf-8"))
        return [x["name"] for x in meta["shots"]]

    def g0_earliest(self, s: dict):
        """Judged at least 24 h after capture (signed G0 input line)."""
        return datetime.fromtimestamp((s["shots"] / "meta.json").stat().st_mtime) + timedelta(hours=24)

    def clip_path(self, s: dict, sub: str) -> Path:
        return s["clip_dir"] / ("clip.mp4" if sub == "dev" else f"clip_{sub}.mp4")

    def file_for(self, what: str):
        """The only files the page can fetch. No answer key is reachable from here. Returns (path, type) or raises."""
        s = self.g0_state()
        if what.startswith("sheet/"):
            sub = what.split("/", 1)[1]
            if sub not in SETTINGS or (s["pick"] and s["pick"]["setting"] != sub):
                raise Refuse("Only the setting you picked exists now.")
            return self.g0_out(s, sub) / "contact_sheet.png", "image/png"
        if not s["pick"] or not self.sealed():
            raise Refuse("Seal and pick a setting first.")
        sub = s["pick"]["setting"]
        m = re.fullmatch(r"frame/(\d+)", what)
        if m:
            frames = self.g0_frames(s)
            if not 1 <= int(m[1]) <= len(frames):
                raise Refuse("No such frame.")
            return s["shots"] / sub / f"{frames[int(m[1]) - 1]}.png", "image/png"
        if what == "clip":
            if not s["a"]:
                raise Refuse("G0.a comes before the clip.")
            playing = s["clip_start"] and not s["clip_end"]
            if not playing and not s["b"]:
                raise Refuse("The clip plays once, and again only after G0.b is written.")
            return self.clip_path(s, sub), "video/mp4"
        raise Refuse("No such file.")

    # ------------------------------------------------------------------------------------------- runs (G2, G4, G6)

    def seed_set(self, gate: str) -> str:
        if gate != "G2":
            return gate.lower()
        cycle = len(self.ledger.verdicts("G2"))
        return "g2" if cycle == 0 else f"g2r{cycle}"

    def seeds_sealed(self, gate: str) -> bool:
        return (self.root / "runs" / self.seed_set(gate) / "commitment.txt").exists()

    def kept_runs(self, gate: str) -> list:
        """Kept, non-void runs of the current cycle, oldest first: [{slot, stamp, dir, name}]."""
        evs = self.ledger.cycle(gate)
        void = {e.get("run") for e in evs if e["event"] == "void"}
        v = self.ledger.verdicts(gate)
        cut = parse_ts(v[-1]["ts"]) if v else None
        out = []
        base = self.root / "runs" / gate.lower()
        if not base.exists():
            return out
        for p in base.iterdir():
            m = RUN_DIR.fullmatch(p.name)
            if not m or not (p / "input.jsonl").exists() or p.name in void:
                continue
            stamp = datetime.strptime(m[2], "%Y%m%d-%H%M%S")
            if cut and stamp < cut:
                continue
            out.append({"slot": int(m[1]), "stamp": stamp, "dir": p, "name": p.name})
        return sorted(out, key=lambda r: r["stamp"])

    def pending_launches(self, gate: str) -> list:
        """Launched slots with no kept run and no void yet (the game is up, or quit before the day started)."""
        kept = {r["slot"] for r in self.kept_runs(gate)}
        out = []
        for e in self.ledger.cycle(gate):
            if e["event"] == "launch":
                out.append(e["slot"])
            elif e["event"] == "void" and e["slot"] in out:
                out.remove(e["slot"])
        return [s for s in out if s not in kept]

    def run_minutes(self, run: dict) -> float:
        """G4.b (A4): run start to wire written; without a wire (hit, roll lost), the street day in sim ticks."""
        wire = run["dir"] / "wire.json"
        if wire.exists():
            return (datetime.fromtimestamp(wire.stat().st_mtime) - run["stamp"]).total_seconds() / 60
        result = run["dir"] / "result.json"
        if result.exists():
            return json.loads(result.read_text(encoding="utf-8"))["ticks"] / 30 / 60
        return (datetime.fromtimestamp((run["dir"] / "input.jsonl").stat().st_mtime) - run["stamp"]).total_seconds() / 60

    def by_run(self, gate: str, event: str) -> dict:
        return {e["run"]: e for e in self.ledger.cycle(gate) if e["event"] == event}

    def answers_by_slot(self, gate: str) -> dict:
        return {e["slot"]: e for e in self.ledger.cycle(gate) if e["event"] == "answers"}

    # ---------------------------------------------------------------------------------------------- the arithmetic

    def arith(self, gate: str) -> dict:
        """The signed criteria applied to the logged answers: {ok, lines, grader, notes}. ok None = not all in yet."""
        return getattr(self, f"arith_{gate.lower()}")()

    def arith_g0(self) -> dict:
        s = self.g0_state()
        if not (s["a"] and s["b"] and s["grader"]):
            return {"ok": None, "lines": [], "grader": "", "notes": ""}
        a, b, c = s["a"]["count"], s["b"]["answer"], s["grader"]["game_real"]
        lines = [(f"G0.a frames you'd post (need {G0A_BAR})", f"{a} of 12", a >= G0A_BAR),
                 ("G0.b clip makes you want to press the shutter", b, b == "y"),
                 (f"G0.c game frames the grader labelled real (need {G0C_BAR})", f"{c} of 12", c >= G0C_BAR)]
        today = self.clock().date().isoformat()
        late = "" if today == "2026-10-29" else f"; judged {today} (A3 said 2026-10-29)"
        frames = ",".join(str(n) for n in s["a"]["frames"])
        late += "; false print click voided by A5" if any(e["event"] == "printed" for e in self.ledger.cycle("G0")) else ""
        if s["capture"] == "g0c":
            late += f"; G0.c on {FOIL_COUNT} foils, changed after G0.a and G0.b were logged (A6: GATES calls that an automatic fail; Knox overruled it)"
        notes = (f"capture {s['capture']}; setting {SETTINGS[s['pick']['setting']][0]}; judged on screen (A5); G0.a {a}/12 ({frames}); "
                 f"G0.b {b}; foils {s['foil']['process']}{late}")
        return {"ok": all(x[2] for x in lines), "lines": lines, "notes": notes,
                "grader": f"{c}/12 game frames real ({FOIL_COUNT} foils, {s['grader']['model']})"}

    def arith_g2(self) -> dict:
        score = Ledger.last(self.ledger.cycle("G2"), "score")
        if not score:
            return {"ok": None, "lines": [], "grader": "", "notes": ""}
        hits = score["hits"]
        lines = [(f"Markers in the good-frame zone (need {G2_BAR})", f"{hits} of 5", hits >= G2_BAR)]
        autos = sum(1 for r in score["runs"] if r["auto"])
        notes = f"cycle {len(self.ledger.verdicts('G2')) + 1}; seed set {score['seed_set']}; auto markers {autos}"
        if score.get("ph_radio_site"):
            notes += f"; ran on {score['ph_radio_site']} [PH] radio_site lines"
        return {"ok": hits >= G2_BAR, "lines": lines, "grader": f"bench {hits}/5", "notes": notes}

    def arith_g4(self) -> dict:
        runs, answers, replay = self.kept_runs("G4")[:2], self.by_run("G4", "run_answers"), self.by_run("G4", "replay")
        second = Ledger.last(self.ledger.cycle("G4"), "second")
        if len(runs) < 2 or any(r["name"] not in answers or r["name"] not in replay for r in runs) or not second:
            return {"ok": None, "lines": [], "grader": "", "notes": ""}
        mins = [self.run_minutes(r) for r in runs]
        blockers = [b for r in runs for b in answers[r["name"]]["blockers"]]
        lines = [("G4.a blockers (need 0)", len(blockers), not blockers),
                 (f"G4.b minutes per run (need {G4_MINUTES} or less)", " / ".join(f"{m:.1f}" for m in mins), all(m <= G4_MINUTES for m in mins)),
                 ("G4.c replay check on both logs", " / ".join("ok" if replay[r["name"]]["ok"] else "FAIL" for r in runs), all(replay[r["name"]]["ok"] for r in runs)),
                 ("G4.d a shot you'd submit, each run", " / ".join(answers[r["name"]]["submit"] for r in runs), all(answers[r["name"]]["submit"] == "y" for r in runs))]
        note = "; ".join(blockers) or "no blockers"
        return {"ok": all(x[2] for x in lines), "lines": lines, "notes": f"runs {runs[0]['name']}, {runs[1]['name']}; {note}",
                "grader": "agrees" if second["agrees"] else f"DISSENT: {second['dissent']}"}

    def arith_g6(self) -> dict:
        runs, answers = self.kept_runs("G6")[:3], self.answers_by_slot("G6")
        second = Ledger.last(self.ledger.cycle("G6"), "second")
        if len(runs) < 3 or any(r["slot"] not in answers for r in runs) or not second:
            return {"ok": None, "lines": [], "grader": "", "notes": ""}
        ys = sum(1 for r in runs if answers[r["slot"]]["replay_now"] == "y")
        days = {r["stamp"].date() for r in runs}
        tense = " / ".join(str(answers[r["slot"]]["tense"]) for r in runs)
        show = " / ".join(answers[r["slot"]]["show"] for r in runs)
        lines = [(f"Replay now = y (need {G6_BAR} of 3)", f"{ys} of 3", ys >= G6_BAR),
                 ("3 different days", len(days), len(days) == 3)]
        late = [r["name"] for r in runs if self.wire_first(r, answers[r["slot"]])]
        notes = f"tense {tense}; show someone {show}" + (f"; WIRE BEFORE ANSWERS: {', '.join(late)}" if late else "")
        return {"ok": all(x[2] for x in lines), "lines": lines, "notes": notes,
                "grader": "agrees" if second["agrees"] else f"DISSENT: {second['dissent']}"}

    def wire_first(self, run: dict, answer: dict) -> bool:
        wire = run["dir"] / "wire.json"
        return wire.exists() and datetime.fromtimestamp(wire.stat().st_mtime) < parse_ts(answer["ts"])

    # ------------------------------------------------------------------------------------------------- actions

    def act(self, form: dict):
        fn = getattr(self, "act_" + form.get("do", ""), None)
        if not fn:
            raise Refuse("Unknown action.")
        with self.lock:
            return fn(form)

    def act_seal(self, form):
        if self.sealed():
            raise Refuse("Already sealed.")
        labels = self.unsealed_labels()
        text = self.read_gates()
        stamp = self.clock().astimezone().isoformat(timespec="seconds")
        new = re.sub(r"^Seal: pending.*$", f"Seal: Knox, {stamp}, at the gate desk. The commit carrying this line (author `knx`) is the seal.",
                     text, count=1, flags=re.M)
        self.gates_md.write_bytes(new.encode("utf-8"))
        self.ledger.add("ALL", "seal", labels=labels)
        return self.knx_commit(["docs/GATES.md", "docs/gate_ledger.jsonl"], f"Seal GATES amendments {labels}")

    def act_pick(self, form):
        s = self.g0_state()
        self.need(not self.blocked("G0"), "Seal first.")
        self.need(not s["pick"], "The setting is already picked. Only that setting is judged.")
        sub = form.get("setting")
        self.need(sub in SETTINGS, "Pick one of the three settings.")
        self.need(self.clock() >= self.g0_earliest(s), f"Too early: judging opens {self.g0_earliest(s):%Y-%m-%d %H:%M}.")
        self.ledger.add("G0", "pick", capture=s["capture"], setting=sub)
        self.add_row(["G0 setting", self.clock().date().isoformat(), "-", "",
                      f"{SETTINGS[sub][0]} picked from the contact sheets, before the full-size view (capture {s['capture']})"])
        return self.knx_commit(["docs/GATES.md", "docs/gate_ledger.jsonl"], f"G0: develop setting {SETTINGS[sub][0]} picked before the full-size view")

    def act_g0a(self, form):
        s = self.g0_state()
        self.need(self.sealed() and s["pick"] and not s["a"], "Seal and pick first; G0.a is written once.")
        n = len(self.g0_frames(s))
        frames = sorted({int(x) for x in form.get("frame", []) if x.isdigit() and 1 <= int(x) <= n})
        self.ledger.add("G0", "a", frames=frames, count=len(frames))

    def act_clip_start(self, form):
        s = self.g0_state()
        self.need(s["a"] and not s["clip_start"], "The clip plays once.")
        self.ledger.add("G0", "clip_start")

    def act_clip_end(self, form):
        s = self.g0_state()
        self.need(s["clip_start"] and not s["clip_end"], "No clip playing.")
        self.ledger.add("G0", "clip_end")

    def act_clip_failed(self, form):
        s = self.g0_state()
        self.need(s["clip_start"] and not s["clip_end"] and not s["b"], "No clip playing.")
        self.ledger.add("G0", "clip_failed", note=form.get("note", ""))

    def act_g0b(self, form):
        s = self.g0_state()
        self.need(s["clip_start"] and not s["b"], "Watch the clip first.")
        self.need(form.get("answer") in ("y", "n"), "y or n.")
        self.ledger.add("G0", "b", answer=form["answer"])

    def act_g0c(self, form):
        s = self.g0_state()
        self.need(self.sealed() and s["b"] and not s["grader"], "G0.c runs after the seal, G0.a and G0.b, once.")
        self.need(not (self.job and self.job["state"] == "running"), "The grader is already running.")
        process = form.get("process")
        self.need(process in ("film", "plain"), "Choose film or plain before the pack is built.")
        foils = Path(form.get("foils", "").strip().strip('"'))
        self.need(foils.is_dir(), f"No folder at {foils}.")
        count = sum(1 for p in foils.iterdir() if p.suffix.lower() in IMAGE_EXTS)
        self.need(count == FOIL_COUNT, f"The folder needs exactly {FOIL_COUNT} photos; it has {count}.")
        self.ledger.add("G0", "foil", process=process, count=count)
        self.start_job("Building the foil pack and running the blind grader", lambda: self.job_g0c(s, foils, process))

    def job_g0c(self, s: dict, foils: Path, process: str) -> str:
        sub = s["pick"]["setting"]
        self.run_foil(s["shots"], sub, foils, process)
        out = self.g0_out(s, sub)
        key = json.loads((out / "grader_foil_key.json").read_text(encoding="utf-8"))["items"]
        tags = sorted(key)
        prompt = G0C_PROMPT.format(total=len(tags), real=FOIL_COUNT, game=len(tags) - FOIL_COUNT)
        with tempfile.TemporaryDirectory(prefix="pack_") as tmp:
            for tag in tags:
                shutil.copyfile(out / "grader_foil" / tag, Path(tmp) / tag)
            real, answer = None, None
            for attempt in (1, 2):    # Only a malformed answer reruns: it carries no result, and the rerun is logged.
                try:
                    answer = self.call_claude(prompt, Path(tmp), G0C_SCHEMA)
                    real = check_labels(answer, tags, FOIL_COUNT)
                    break
                except (ValueError, json.JSONDecodeError) as e:
                    self.ledger.add("G0", "grader_invalid", attempt=attempt, why=str(e)[:300])
            if real is None:
                raise RuntimeError("The grader gave no valid answer twice. Nothing is scored; run it again.")
        items = {t: {"kind": key[t]["kind"], "shot": key[t]["source"] if key[t]["kind"] == "game" else "", "labelled_real": t in real} for t in tags}
        game_real = sum(1 for t in real if key[t]["kind"] == "game")
        self.ledger.add("G0", "grader", model=MODEL, prompt_sha=hashlib.sha256(prompt.encode()).hexdigest()[:16],
                        attempt=attempt, real=real, game_real=game_real, items=items, notes=answer.get("notes", {}))
        return f"Grader done: {game_real} of 12 game frames labelled real."

    def act_seal_seeds(self, form):
        gate = form.get("gate")
        self.need(gate in ("G2", "G4", "G6") and not self.blocked(gate), "Not yet.")
        seed_set = self.seed_set(gate)
        self.need(not self.seeds_sealed(gate), "Already sealed.")
        self.run_seal(seed_set, SEED_SLOTS.get(seed_set, 5))
        return self.knx_commit([f"runs/{seed_set}/commitment.txt"], f"Seal hidden seeds: {seed_set}")

    def act_launch(self, form):
        gate = form.get("gate")
        self.need(gate in ("G2", "G4", "G6") and not self.blocked(gate), "Not yet.")
        self.need(self.seeds_sealed(gate), "Seal the seeds first.")
        self.need(not self.pending_launches(gate), "A run is already out: finish it or mark it as never started.")
        if gate == "G2":
            kept = {r["slot"] for r in self.kept_runs("G2")}
            slot = next((i for i in range(1, 6) if i not in kept), None)
            self.need(slot, "All 5 runs are kept.")
            args = ["-G2", str(slot), "-SeedSet", self.seed_set("G2")]
        else:
            need = 2 if gate == "G4" else 3
            self.need(len(self.kept_runs(gate)) < need, "All runs of this cycle are kept.")
            used = [e["slot"] for e in self.ledger.of(gate) if e["event"] == "launch"]
            slot = max(used, default=0) + 1
            self.need(slot <= SEED_SLOTS[gate.lower()], "Out of sealed seeds for this gate. Tell Spec.")
            if gate == "G6":
                today = self.clock().date()
                self.need(all(r["stamp"].date() != today for r in self.kept_runs("G6")), "G6 runs happen on 3 different days. Come back tomorrow.")
            args = ["-Gate", gate.lower(), "-Slot", str(slot)]
        self.spawn_play(args)
        self.ledger.add(gate, "launch", slot=slot, ph_radio_site=self.ph_radio_site())

    def act_void(self, form):
        gate = form.get("gate")
        reason = form.get("reason", "").strip()
        self.need(gate in ("G2", "G4", "G6"), "Not yet.")
        self.need(reason, "Say why: it goes in the ledger.")
        slot = int(form.get("slot", "0"))
        self.need(slot in self.pending_launches(gate), "Only a run that never started can be voided. A crash mid-run is a blocker.")
        self.ledger.add(gate, "void", slot=slot, run=None, reason=reason)

    def act_g2_score(self, form):
        self.need(not self.blocked("G2"), "Not yet.")
        runs = {r["slot"]: r for r in reversed(self.kept_runs("G2"))}
        self.need(all(i in runs for i in range(1, 6)), "All 5 runs first.")
        self.need(not Ledger.last(self.ledger.cycle("G2"), "score"), "Already scored.")
        self.start_job("Scoring the 5 markers with the bench", lambda: self.job_g2([runs[i] for i in range(1, 6)]))

    def job_g2(self, runs: list) -> str:
        rows = score_bench(self.run_bench_g2([r["dir"] / "input.jsonl" for r in runs]))
        if len(rows) != 5:
            raise RuntimeError(f"Bench returned {len(rows)} results, want 5.")
        for i, row in enumerate(rows):
            row["run"] = i + 1
        hits = sum(r["in_zone"] for r in rows)
        # A2: the row reports the [PH] lines as they stood when run 1 started.
        first = next((e for e in self.ledger.cycle("G2") if e["event"] == "launch" and e["slot"] == 1), None)
        ph = first["ph_radio_site"] if first else self.ph_radio_site()    # None: run 1 was launched outside the desk.
        self.ledger.add("G2", "score", seed_set=self.seed_set("G2"), hits=hits, runs=rows, ph_radio_site=ph)
        return f"Bench: {hits} of 5 in the zone."

    def ph_radio_site(self) -> int:
        path = self.root / "data" / "cues" / "lines_day01.json"
        if not path.exists():
            return 0
        lines = json.loads(path.read_text(encoding="utf-8"))["lines"]
        return sum(1 for k, v in lines.items() if k.startswith("r_site_") and v.startswith("[PH]"))

    def act_run_answers(self, form):
        name = form.get("run", "")
        runs = {r["name"]: r for r in self.kept_runs("G4")}
        self.need(name in runs and name not in self.by_run("G4", "run_answers"), "No such open run.")
        self.need(form.get("submit") in ("y", "n"), "y or n.")
        blockers = [b.strip() for b in form.get("blockers", "").splitlines() if b.strip()]
        self.ledger.add("G4", "run_answers", run=name, blockers=blockers, submit=form["submit"])

    def act_g4_replay(self, form):
        todo = [r for r in self.kept_runs("G4")[:2] if r["name"] not in self.by_run("G4", "replay")]
        self.need(todo, "Nothing to check.")
        self.start_job("Replay check on the kept runs", lambda: self.job_replay(todo))

    def job_replay(self, runs: list) -> str:
        for r in runs:
            ok, tail = self.run_replay_check(r["dir"])
            self.ledger.add("G4", "replay", run=r["name"], ok=ok, tail=re.sub(r"seed \d+", "seed ?", tail)[-400:])
        return "Replay check done."

    def act_g6_answers(self, form):
        slot = int(form.get("slot", "0"))
        known = self.pending_launches("G6") + [r["slot"] for r in self.kept_runs("G6")]
        self.need(slot in known and slot not in self.answers_by_slot("G6"), "No open run.")
        self.need(form.get("replay_now") in ("y", "n") and form.get("show") in ("y", "n"), "Answer all three.")
        tense = form.get("tense", "")
        self.need(tense.isdigit(), "Tense moments is a count.")
        self.ledger.add("G6", "answers", slot=slot, replay_now=form["replay_now"], tense=int(tense), show=form["show"])

    def act_second(self, form):
        gate = form.get("gate")
        self.need(gate in ("G4", "G6"), "Not a graded gate.")
        need = 2 if gate == "G4" else 3
        runs = self.kept_runs(gate)[:need]
        self.need(len(runs) == need, "All runs first.")
        self.need(not Ledger.last(self.ledger.cycle(gate), "second"), "The second grader already ran.")
        self.start_job("Second grader", lambda: self.job_second(gate, runs))

    def job_second(self, gate: str, runs: list) -> str:
        criteria = G4_CRITERIA if gate == "G4" else G6_CRITERIA
        logged = [e for e in self.ledger.cycle(gate) if e["event"] in ("run_answers", "replay", "answers")]
        lines = ["# Evidence", "", "Logged by the player, in order:", "", "```json"]
        lines += [json.dumps({k: v for k, v in e.items() if k != "gate"}, ensure_ascii=False) for e in logged]
        lines += ["```", "", "Run files in this folder: run<N>_result.json, run<N>_shots.json, run<N>_wire.json (no wire = no shots survived)."]
        with tempfile.TemporaryDirectory(prefix="evidence_") as tmp:
            for i, r in enumerate(runs, 1):
                for f in ("result.json", "shots.json", "wire.json"):
                    if (r["dir"] / f).exists():
                        doc = json.loads((r["dir"] / f).read_text(encoding="utf-8"))
                        if f == "result.json":
                            doc.pop("seed", None)
                        (Path(tmp) / f"run{i}_{f}").write_text(json.dumps(doc, indent=1), encoding="utf-8")
            (Path(tmp) / "evidence.md").write_text("\n".join(lines), encoding="utf-8")
            prompt = SECOND_PROMPT.format(criteria=criteria)
            ans = self.call_claude(prompt, Path(tmp), SECOND_SCHEMA)
        self.ledger.add(gate, "second", model=MODEL, agrees=bool(ans["agrees"]), dissent=ans.get("dissent", ""))
        return "Second grader: " + ("agrees." if ans["agrees"] else "dissent logged.")

    def act_verdict(self, form):
        gate, verdict = form.get("gate"), form.get("verdict")
        self.need(gate in GATES and verdict in ("PASS", "FAIL"), "Bad verdict.")
        self.need(not self.blocked(gate), "Not yet.")
        self.need(self.outcome(gate) in (None, "FAIL"), "This gate is closed.")
        a = self.arith(gate)
        self.need(a["ok"] is not None, "Not all the answers are in.")
        self.need(not (verdict == "PASS" and not a["ok"]), "The signed criteria fail: this can't be logged as a PASS.")
        failures = form.get("failures", "").strip()
        self.need(verdict == "PASS" or failures, "A fail names its failures: one line each.")
        prior = len(self.ledger.verdicts(gate))
        limit = {"G0": 2, "G2": 3, "G6": 1}.get(gate)
        rethink = verdict == "FAIL" and limit and prior + 1 >= limit
        cell = "FAIL (RETHINK)" if rethink else verdict
        notes = a["notes"] + (f"; failures: {failures}" if failures else "")
        self.add_row([gate, self.clock().date().isoformat(), cell, a["grader"], notes])
        self.ledger.add(gate, "verdict", verdict=verdict, cell=cell, failures=failures, numbers=[list(x) for x in a["lines"]])
        return self.knx_commit(self.evidence_paths(), f"{gate} verdict: {cell}")

    def act_commit(self, form):
        self.need(self.uncommitted(), "Nothing to commit.")
        return self.knx_commit(self.evidence_paths(), "Gate evidence")

    def act_push(self, form):
        self.git("push")

    @staticmethod
    def need(cond, msg: str):
        if not cond:
            raise Refuse(msg)

    # ---------------------------------------------------------------------------------------------------- pages

    def form(self, do: str, inner: str, confirm: str = "", **fields) -> str:
        hidden = "".join(f'<input type="hidden" name="{h(k)}" value="{h(v)}">' for k, v in fields.items())
        guard = f' onsubmit="return confirm({h(json.dumps(confirm))})"' if confirm else ""
        return f'<form method="post" action="/act"{guard}><input type="hidden" name="token" value="{self.token}"><input type="hidden" name="do" value="{h(do)}">{hidden}{inner}</form>'

    @staticmethod
    def step(title: str, state: str, body: str = "") -> str:
        mark = {"done": "&#10003;", "now": "&#9654;", "later": "&middot;"}[state]
        return f'<section class="step {state}"><h3><span class="mark">{mark}</span>{h(title)}</h3>{body}</section>'

    def flow(self, items: list) -> str:
        """items: (title, done_text or None, body callable). The first open step shows; later ones stay shut."""
        out, reached = [], False
        for title, done, body in items:
            if reached:
                out.append(self.step(title, "later"))
            elif done is not None:
                out.append(self.step(title, "done", f'<p class="logged">{h(done)}</p>'))
            else:
                reached = True
                out.append(self.step(title, "now", body()))
        return "".join(out)

    def seal_item(self):
        return ("Seal the amendments", "Sealed." if self.sealed() else None, self.body_seal)

    def body_seal(self) -> str:
        labels = self.unsealed_labels()
        return (f'<p>Nothing can be judged until {h(labels)} is sealed: an amendment only counts if it\'s sealed before any result. Read it. '
                f'If you reject a line, don\'t seal; tell Spec and it gets struck first.</p><pre class="doc">{h(self.unsealed_text())}</pre>'
                + self.form("seal", f'<button class="go">Seal {h(labels)} as written (commit as knx)</button>', confirm=f"Seal {labels} as written?"))

    def body_pick(self, s: dict) -> str:
        if not (s["shots"] / "meta.json").exists():
            return f'<p class="warn">No capture at {h(s["shots"])} yet. Spec builds it (lookshots, lookclip, g0_pack -Capture {h(s["capture"])}).</p>'
        early = self.g0_earliest(s)
        if self.clock() < early:
            return f'<p class="warn">Judged at least 24 h after capture: opens {early:%Y-%m-%d %H:%M}.</p>'
        out = ['<p>One setting only, picked here from the contact sheets and logged <b>before</b> the full-size view. After this, the other two stop existing.</p>']
        for sub, (name, _) in SETTINGS.items():
            pick = self.form("pick", f'<button class="go">Pick {h(name)}</button>', confirm=f"Pick {name}? Only this setting gets judged.", setting=sub)
            out.append(f'<figure><figcaption><b>{h(name)}</b>{pick}</figcaption><a href="/file/sheet/{sub}" target="_blank"><img src="/file/sheet/{sub}" alt="{h(name)} contact sheet"></a></figure>')
        return "".join(out)

    def body_g0a(self, s: dict) -> str:
        shots = "".join(f'<figure class="shot"><a href="/file/frame/{i}" target="_blank"><img src="/file/frame/{i}" loading="lazy" alt="Frame {i}"></a>'
                        f'<label class="frame"><input type="checkbox" name="frame" value="{i}"> <b>{i}</b> I\'d post this ({h(n)})</label></figure>'
                        for i, n in enumerate(self.g0_frames(s), 1))
        return ('<p><b>G0.a (A5):</b> tick every frame you\'d post with no caption saying it\'s a game. Click a frame to open it at full size. Written once.</p>'
                + self.form("g0a", f'{shots}<button class="go">Write G0.a</button>', confirm="Write G0.a? It can't be changed."))

    def body_g0b(self, s: dict) -> str:
        if not s["clip_start"]:
            return ('<p><b>G0.b:</b> the clip plays <b>once</b>, 10 s, no controls. You answer before it can play again.</p>'
                    '<video id="clip" playsinline></video><p><button id="play" class="go">Play the clip, once</button></p>'
                    f'<script>const T="{self.token}";async function post(d){{await fetch("/act",{{method:"POST",headers:{{"Content-Type":"application/x-www-form-urlencoded"}},body:"token="+T+"&do="+d}})}}'
                    'const v=document.getElementById("clip"),b=document.getElementById("play");'
                    'b.onclick=async()=>{b.hidden=true;await post("clip_start");v.src="/file/clip";v.onended=async()=>{await post("clip_end");location.href="/?gate=G0"};'
                    'v.onerror=()=>{location.href="/?gate=G0"};v.play()};</script>')
        note = "" if s["clip_end"] else (
            '<p class="warn">The clip started but never reported its end.</p>'
            + self.form("clip_failed", '<input name="note" placeholder="What happened"> <button>It failed to play: I didn\'t see it (logged, plays again)</button>'))
        yn = self.form("g0b", '<button class="go" name="answer" value="y">y</button> <button class="go" name="answer" value="n">n</button>', confirm="Write G0.b? It can't be changed.")
        return f'{note}<p><b>G0.b:</b> does the clip make you want to press the shutter?</p>{yn}'

    def body_g0c(self, s: dict) -> str:
        default = self.root / "_scratch" / "g0_foils"
        count = sum(1 for p in default.iterdir() if p.suffix.lower() in IMAGE_EXTS) if default.is_dir() else 0
        return (f'<p><b>G0.c (A6):</b> {FOIL_COUNT} of your own photos go in with the 12 game frames, shuffled. Colour is fine: the pack makes them B&amp;W. A fresh agent, knowing nothing of the build, must label exactly {FOIL_COUNT} "real".</p>'
                '<p class="flag"><b>OPSEC:</b> these photos go to a hosted model (Anthropic). Pick none with faces, plates, house numbers, documents or anything that ties to you. Metadata is stripped; pixels are not.</p>'
                + self.form("g0c", f'<label>Folder with exactly {FOIL_COUNT} photos ({count} found in the default)<input name="foils" value="{h(default)}" size="60"></label>'
                            '<p>Foil processing, decided before the pack is built:<br>'
                            '<label><input type="radio" name="process" value="film" required> <b>film</b>: same develop as the game frames (Spec\'s recommendation: the grader compares worlds, not grain against no grain)</label><br>'
                            '<label><input type="radio" name="process" value="plain"> <b>plain</b>: luminance B&amp;W only</label></p>'
                            '<button class="go">Build the pack and run the grader (one run)</button>', confirm="Build the pack and run the blind grader? A valid answer is final."))

    def body_verdict(self, gate: str) -> str:
        a = self.arith(gate)
        rows = "".join(f'<tr><td>{h(label)}</td><td class="num">{h(val)}</td><td class="{"ok" if good else "bad"}">{"meets" if good else "misses"}</td></tr>' for label, val, good in a["lines"])
        verdict = "Criteria met." if a["ok"] else "Criteria not met: a PASS can't be logged."
        passbtn = '<button class="go" name="verdict" value="PASS">Log PASS</button>' if a["ok"] else ""
        a6 = '<p class="warn">A6: G0.c changed after G0.a and G0.b were logged. GATES calls that an automatic fail. The results row says so whichever you log.</p>' if gate == "G0" else ""
        return (f'<table>{rows}</table><p><b>{verdict}</b> Grader: {h(a["grader"])}</p>{a6}<p>The verdict is yours: the desk only did the sums.</p>'
                + self.form("verdict", f'<label>If it fails: name each failure, one line each<textarea name="failures" rows="4"></textarea></label><p>{passbtn} '
                            '<button class="stop" name="verdict" value="FAIL">Log FAIL</button></p>', confirm="Log this verdict and commit it as knx?", gate=gate))

    def closed(self, gate: str) -> str:
        v = self.ledger.verdicts(gate)
        if not v:
            return ""
        out = self.outcome(gate)
        last = v[-1]
        rows = "".join(f'<tr><td>{h(x[0])}</td><td class="num">{h(x[1])}</td><td class="{"ok" if x[2] else "bad"}">{"meets" if x[2] else "misses"}</td></tr>' for x in last.get("numbers", []))
        return (f'<section class="result {out.lower()}"><h3>{gate}: {h(last["cell"])}, {h(last["ts"][:10])}</h3><table>{rows}</table>'
                f'<p>{h(AFTER.get((gate, out), ""))}</p></section>')

    def page_g0(self) -> str:
        if self.outcome("G0") in ("PASS", "RETHINK"):
            return self.closed("G0")
        s = self.g0_state()
        def done(e, text):
            return f"{text}, {e['ts'][:16].replace('T', ' ')}" if e else None
        pick = s["pick"]
        return self.closed("G0") + self.flow([
            self.seal_item(),
            ("Pick the develop setting", done(pick, f"{SETTINGS[pick['setting']][0]}") if pick else None, lambda: self.body_pick(s)),
            ("G0.a: frames you'd post", done(s["a"], f"{s['a']['count']} of 12: {s['a']['frames']}") if s["a"] else None, lambda: self.body_g0a(s)),
            ("G0.b: the clip", done(s["b"], f"{s['b']['answer']}") if s["b"] else None, lambda: self.body_g0b(s)),
            ("G0.c: the blind grader", done(s["grader"], f"{s['grader']['game_real']} of 12 game frames labelled real") if s["grader"] else None, lambda: self.body_g0c(s)),
            ("Your verdict", None, lambda: self.body_verdict("G0")),
        ])

    def launch_form(self, gate: str, label: str) -> str:
        return self.form("launch", f'<button class="go">{h(label)}</button>', gate=gate)

    def void_form(self, gate: str, slot: int) -> str:
        return self.form("void", f'<input name="reason" placeholder="Why it never started" required> <button>It never started</button>', gate=gate, slot=slot)

    def thor_box(self) -> str:
        return f'<details><summary>THOR traffic: check nothing holds the GPU</summary><pre>{h(self.thor_status())}</pre></details>'

    def body_seeds(self, gate: str) -> str:
        n = SEED_SLOTS.get(self.seed_set(gate), 5)
        return (f'<p>Draws {n} hidden seeds from the OS and commits a hash of them before any run, so a bad draw can\'t be swapped. You never see them.</p>'
                + self.form("seal_seeds", '<button class="go">Seal the seeds</button>', gate=gate))

    def body_g2_runs(self) -> str:
        kept = {r["slot"]: r for r in reversed(self.kept_runs("G2"))}
        pending = self.pending_launches("G2")
        ph = self.ph_radio_site()
        rows = []
        for i in range(1, 6):
            state = "kept" if i in kept else ("out: game up, or quit before the day started" if i in pending else "not played")
            act = self.void_form("G2", i) if i in pending else ""
            rows.append(f'<tr><td>Run {i}</td><td>{h(state)}</td><td>{act}</td></tr>')
        launch = "" if pending or len(kept) == 5 else self.launch_form("G2", f"Launch run {min(set(range(1, 6)) - set(kept))} of 5")
        warn = f'<p class="warn">{ph} radio_site lines are still [PH] placeholders. G2 runs on them if you start now, and the results row says so.</p>' if ph else ""
        return (f'{warn}<p>Play until the prompt at T-60 s, press <b>M</b> where you\'d stand. Cues only. The seed stays hidden and nothing is scored until all 5 are in.</p>'
                f'{self.thor_box()}<table>{"".join(rows)}</table><p>{launch}</p>')

    def page_g2(self) -> str:
        if self.outcome("G2") in ("PASS", "RETHINK"):
            return self.closed("G2")
        kept = {r["slot"] for r in self.kept_runs("G2")}
        score = Ledger.last(self.ledger.cycle("G2"), "score")
        scored = f"{score['hits']} of 5 in the zone" if score else None
        def body_score():
            return self.form("g2_score", '<button class="go">Score all 5 with the bench</button>')
        return self.closed("G2") + self.flow([
            self.seal_item(),
            (f"Seal the seeds ({self.seed_set('G2')})", "Sealed." if self.seeds_sealed("G2") else None, lambda: self.body_seeds("G2")),
            ("Play the 5 runs", "All 5 kept." if len(kept) == 5 else None, self.body_g2_runs),
            ("The bench scores them", scored, body_score),
            ("Your verdict", None, lambda: self.body_verdict("G2")),
        ])

    def body_g4_runs(self) -> str:
        runs, answers = self.kept_runs("G4")[:2], self.by_run("G4", "run_answers")
        out = [f'<p>Two consecutive runs, through the darkroom to the wire. Each takes the next hidden seed. A crash is a blocker, not a retry.</p>{self.thor_box()}']
        for r in runs:
            if r["name"] in answers:
                out.append(f'<p class="logged">{h(r["name"])}: {len(answers[r["name"]]["blockers"])} blockers, shot to submit: {h(answers[r["name"]]["submit"])}</p>')
            else:
                out.append(self.form("run_answers", f'<h4>{h(r["name"])} ({self.run_minutes(r):.1f} min)</h4><label>Blockers, one per line (empty = zero)<textarea name="blockers" rows="3"></textarea></label>'
                                     '<p>A shot you\'d submit by choice? <button class="go" name="submit" value="y">y</button> <button class="go" name="submit" value="n">n</button></p>', run=r["name"]))
        pending = self.pending_launches("G4")
        for slot in pending:
            out.append(f'<p class="warn">Run {slot} is out: game up, or quit before the day started.</p>{self.void_form("G4", slot)}')
        if not pending and len(runs) < 2:
            out.append(self.launch_form("G4", f"Launch run {len(runs) + 1} of 2"))
        return "".join(out)

    def page_g4(self) -> str:
        if self.outcome("G4") == "PASS":
            return self.closed("G4")
        runs, answers, replay = self.kept_runs("G4")[:2], self.by_run("G4", "run_answers"), self.by_run("G4", "replay")
        second = Ledger.last(self.ledger.cycle("G4"), "second")
        played = len(runs) == 2 and all(r["name"] in answers for r in runs)
        replayed = played and all(r["name"] in replay for r in runs)
        return self.closed("G4") + self.flow([
            self.seal_item(),
            ("Seal the seeds", "Sealed." if self.seeds_sealed("G4") else None, lambda: self.body_seeds("G4")),
            ("Play the 2 runs", "Both kept and answered." if played else None, self.body_g4_runs),
            ("G4.c: replay check", " / ".join("ok" if replay[r["name"]]["ok"] else "FAIL" for r in runs) if replayed else None,
             lambda: self.form("g4_replay", '<button class="go">Replay both logs headless</button>')),
            ("Second grader", ("agrees" if second["agrees"] else f"dissent: {second['dissent']}") if second else None,
             lambda: self.form("second", '<button class="go">Run the second grader</button>', gate="G4")),
            ("Your verdict", None, lambda: self.body_verdict("G4")),
        ])

    def body_g6_runs(self) -> str:
        runs, answers = self.kept_runs("G6")[:3], self.answers_by_slot("G6")
        pending = self.pending_launches("G6")
        out = [f'<p>3 runs on 3 different days. <b>When the street day ends, before the wire screen, alt-tab here</b> and answer. Then finish the darkroom.</p>{self.thor_box()}']
        for r in runs:
            if r["slot"] in answers:
                a = answers[r["slot"]]
                flag = " WIRE WAS WRITTEN BEFORE THESE ANSWERS (flagged in the row)" if self.wire_first(r, a) else ""
                out.append(f'<p class="logged">{h(r["stamp"].date())}: replay now {h(a["replay_now"])}, tense {h(a["tense"])}, show someone {h(a["show"])}{flag}</p>')
        for slot in pending + [r["slot"] for r in runs if r["slot"] not in answers]:
            if slot not in answers:
                out.append(self.form("g6_answers", '<h4>This run, before the wire</h4><p>Replay now? <label><input type="radio" name="replay_now" value="y" required> y</label> <label><input type="radio" name="replay_now" value="n"> n</label></p>'
                                     '<p><label>Tense moments <input name="tense" size="4" required inputmode="numeric"></label></p>'
                                     '<p>Would you show someone? <label><input type="radio" name="show" value="y" required> y</label> <label><input type="radio" name="show" value="n"> n</label></p>'
                                     '<button class="go">Write the answers</button>', slot=slot))
        for slot in pending:
            if slot not in answers:
                out.append(self.void_form("G6", slot))
        today = self.clock().date()
        if not pending and len(runs) < 3:
            if any(r["stamp"].date() == today for r in runs):
                out.append('<p class="warn">Run logged today. Next one is another day.</p>')
            else:
                out.append(self.launch_form("G6", f"Launch run {len(runs) + 1} of 3"))
        return "".join(out)

    def page_g6(self) -> str:
        if self.outcome("G6") in ("PASS", "RETHINK"):
            return self.closed("G6")
        runs, answers = self.kept_runs("G6")[:3], self.answers_by_slot("G6")
        second = Ledger.last(self.ledger.cycle("G6"), "second")
        played = len(runs) == 3 and all(r["slot"] in answers for r in runs)
        return self.flow([
            self.seal_item(),
            ("Seal the seeds", "Sealed." if self.seeds_sealed("G6") else None, lambda: self.body_seeds("G6")),
            ("Play the 3 runs", "All 3 kept and answered." if played else None, self.body_g6_runs),
            ("Second grader", ("agrees" if second["agrees"] else f"dissent: {second['dissent']}") if second else None,
             lambda: self.form("second", '<button class="go">Run the second grader</button>', gate="G6")),
            ("Your verdict", None, lambda: self.body_verdict("G6")),
        ])

    def chip(self, gate: str) -> str:
        out = self.outcome(gate)
        if out:
            return {"PASS": "passed", "FAIL": "failed, retry open", "RETHINK": "RETHINK"}[out]
        if self.blocked(gate) and gate != "G0":
            return "locked"
        days = (DUE[gate] - self.clock().date()).days
        return f"due in {days} d" if days >= 0 else f"{-days} d late" + (": RETHINK review" if days < -7 else "")

    def page(self, gate: str) -> str:
        gate = gate if gate in GATES else next((g for g in GATES if self.outcome(g) in (None, "FAIL") and not self.blocked(g)), "G0")
        tabs = "".join(f'<a class="tab {"on" if g == gate else ""}" href="/?gate={g}"><b>{g}</b> {h(NAMES[g])}<small>{h(self.chip(g))}</small></a>' for g in GATES)
        body = ""
        if self.flash:
            kind, msg = self.flash
            body += f'<p class="flash {kind}">{h(msg)}</p>'
            self.flash = None
        refresh = ""
        if self.job:
            state = self.job["state"]
            if state == "running":
                refresh = '<meta http-equiv="refresh" content="3">'
                body += f'<p class="flash job">Working: {h(self.job["name"])}. This page refreshes itself.</p>'
            else:
                body += f'<p class="flash {"ok" if state == "done" else "err"}">{h(self.job["name"])}: {h(self.job["msg"])}</p>'
                self.job = None
        blocked = self.blocked(gate)
        main = f'<p class="crit">{h(CRITERIA[gate])}</p>'
        if blocked and gate != "G0":
            main += f'<p class="warn">{h(blocked)}</p>'
        else:
            main += getattr(self, f"page_{gate.lower()}")()
        foot = []
        n, p = self.uncommitted(), self.unpushed()
        if n:
            foot.append(self.form("commit", f'<button>Commit {n} evidence change{"s" if n != 1 else ""} as knx</button>'))
        if p:
            foot.append(self.form("push", f'<button>Back up: push {p} commit{"s" if p != 1 else ""} to origin</button>'))
        return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">{refresh}
<title>Gate Desk</title><style>{CSS}</style></head><body><header><h1>STRINGER gate desk</h1><span>{self.clock():%a %Y-%m-%d %H:%M}</span></header>
<nav>{tabs}</nav><main>{body}{main}</main><footer>{"".join(foot)}<span>Ledger: docs/gate_ledger.jsonl. Verdicts: docs/GATES.md.</span></footer></body></html>"""


CSS = """
:root{--bg:#161616;--panel:#1f1f1f;--line:#333;--ink:#e6e6e6;--dim:#9a9a9a;--go:#c8452f;--ok:#7fae7f;--bad:#d9705f;--warn:#d6a84f}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
header{display:flex;justify-content:space-between;align-items:baseline;padding:16px 24px 8px;gap:16px;flex-wrap:wrap}h1{font-size:18px;margin:0;letter-spacing:.04em}header span{color:var(--dim);font-size:14px}
nav{display:flex;gap:8px;padding:0 24px;border-bottom:1px solid var(--line);flex-wrap:wrap}.tab{padding:10px 14px;color:var(--dim);text-decoration:none;border-bottom:2px solid transparent;min-width:150px}
.tab b{color:var(--ink)}.tab small{display:block;font-size:12.5px}.tab.on{border-color:var(--go);color:var(--ink)}
main{max-width:1180px;margin:0 auto;padding:20px 24px 48px}.crit{color:var(--dim);border-left:2px solid var(--line);padding-left:12px;margin:0 0 20px}
.step{border-top:1px solid var(--line);padding:12px 0}.step h3{font-size:16px;margin:0;font-weight:600}.mark{display:inline-block;width:24px;color:var(--dim)}.step.now .mark{color:var(--go)}.step.done .mark{color:var(--ok)}.step.later h3{color:#666;font-weight:400}.step.now{padding-bottom:24px}
.logged{color:var(--dim);margin:4px 0 0 24px;font-size:14.5px}p{margin:10px 0}.warn{color:var(--warn)}.flag{border:1px solid var(--warn);padding:10px 12px;color:var(--ink)}
figure{margin:18px 0}figcaption{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;font-size:17px}figure img{width:100%;display:block;border:1px solid var(--line)}
button,.btn{font:inherit;background:#2c2c2c;color:var(--ink);border:1px solid #4a4a4a;padding:8px 14px;border-radius:3px;cursor:pointer;text-decoration:none;display:inline-block}button:hover,.btn:hover{border-color:#777}
button.go{background:var(--go);border-color:var(--go);color:#fff}button.go:hover{background:#d9553e}button.stop{border-color:var(--bad);color:var(--bad)}
input,textarea{font:inherit;background:#111;color:var(--ink);border:1px solid #444;padding:7px 9px;border-radius:3px;max-width:100%}textarea{display:block;width:100%;margin-top:4px}label{display:inline-block;margin:4px 0}label:has(textarea){display:block}
.shot{margin:0 0 28px}.frame{display:block;margin-top:8px;font-size:17px}.frame b{display:inline-block;min-width:24px;margin:0 4px}
table{border-collapse:collapse;margin:12px 0;width:100%}td{border-top:1px solid var(--line);padding:7px 10px 7px 0;vertical-align:top}.num{font-variant-numeric:tabular-nums;white-space:nowrap}.ok{color:var(--ok)}.bad{color:var(--bad)}
pre{white-space:pre-wrap;word-break:break-word;background:#111;border:1px solid var(--line);padding:12px;font:13.5px/1.5 Consolas,monospace;overflow:auto}.doc{max-height:420px}
video{width:100%;display:block;background:#000}details{margin:10px 0;color:var(--dim)}summary{cursor:pointer}
.flash{padding:10px 12px;border:1px solid var(--line);margin:0 0 16px}.flash.err{border-color:var(--bad);color:var(--bad)}.flash.ok{border-color:var(--ok);color:var(--ok)}.flash.job{border-color:var(--warn);color:var(--warn)}
.result{border:1px solid var(--line);padding:4px 16px;margin:0 0 20px}.result.pass{border-color:var(--ok)}.result.fail,.result.rethink{border-color:var(--bad)}.result h3{margin:10px 0 0}
footer{display:flex;gap:12px;align-items:center;flex-wrap:wrap;padding:12px 24px;border-top:1px solid var(--line);color:var(--dim);font-size:14px}footer span{margin-left:auto}
@media(max-width:600px){header,nav,main,footer{padding-left:16px;padding-right:16px}.tab{min-width:0;flex:1}}
"""


def handler_for(desk: Desk, port: int):
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send_body(self, code: int, body: bytes, ctype: str = "text/html; charset=utf-8"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def allowed_host(self) -> bool:
            return self.headers.get("Host") in hosts

        def do_GET(self):
            if not self.allowed_host():
                return self.send_body(403, b"bad host")
            url = urllib.parse.urlparse(self.path)
            try:
                if url.path == "/":
                    gate = urllib.parse.parse_qs(url.query).get("gate", [""])[0]
                    with desk.lock:
                        return self.send_body(200, desk.page(gate).encode("utf-8"))
                if url.path.startswith("/file/"):
                    with desk.lock:
                        path, ctype = desk.file_for(url.path[len("/file/"):])
                    return self.send_file(path, ctype)
            except Refuse as e:
                return self.send_body(403, str(e).encode("utf-8"), "text/plain; charset=utf-8")
            except Exception:
                traceback.print_exc()
                return self.send_body(500, traceback.format_exc().encode("utf-8"), "text/plain; charset=utf-8")
            self.send_body(404, b"not found")

        def send_file(self, path: Path, ctype: str):
            if not path.exists():
                return self.send_body(404, f"missing {path.name}".encode("utf-8"), "text/plain; charset=utf-8")
            size = path.stat().st_size
            start, end, code = 0, size - 1, 200
            m = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
            if m and m[1]:
                start, code = int(m[1]), 206
                end = min(int(m[2]), size - 1) if m[2] else size - 1
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(end - start + 1))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Cache-Control", "no-store")
            if code == 206:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            try:
                with path.open("rb") as f:
                    f.seek(start)
                    left = end - start + 1
                    while left > 0:
                        chunk = f.read(min(1 << 20, left))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        left -= len(chunk)
            except (BrokenPipeError, ConnectionError):
                pass

        def do_POST(self):
            if not self.allowed_host():
                return self.send_body(403, b"bad host")
            size = int(self.headers.get("Content-Length", "0"))
            raw = urllib.parse.parse_qs(self.rfile.read(size).decode("utf-8"), keep_blank_values=True)
            form = {k: (v if k == "frame" else v[0]) for k, v in raw.items()}
            if not secrets.compare_digest(form.get("token", ""), desk.token):
                return self.send_body(403, b"bad token")
            gate = form.get("gate") or {"seal": "G0", "pick": "G0", "g0a": "G0", "g0b": "G0", "g0c": "G0",
                                        "clip_failed": "G0", "g2_score": "G2", "g4_replay": "G4", "run_answers": "G4",
                                        "g6_answers": "G6"}.get(form.get("do", ""), "")
            try:
                sha = desk.act(form)
                if sha:
                    desk.flash = ("ok", f"Logged and committed as knx: {sha}")
            except Refuse as e:
                desk.flash = ("err", str(e))
            except Exception as e:
                traceback.print_exc()
                desk.flash = ("err", f"{type(e).__name__}: {e}")
            self.send_response(303)
            self.send_header("Location", f"/?gate={gate}")
            self.send_header("Content-Length", "0")
            self.end_headers()

    return Handler


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--root", type=Path, default=HERE.parent)
    ap.add_argument("--capture", default="g0c")
    ap.add_argument("--no-open", action="store_true")
    a = ap.parse_args()
    desk = Desk(a.root, a.capture)
    server = ThreadingHTTPServer(("127.0.0.1", a.port), handler_for(desk, a.port))
    url = f"http://127.0.0.1:{a.port}/"
    print(f"gate desk: {url}  (Ctrl+C stops it; everything is already saved)")
    if not a.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
