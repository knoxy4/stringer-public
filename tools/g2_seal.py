"""Hidden gate seeds, sealed before the gate (GATES.md G2: 5 seeds picked by the bench, hidden from Knox; G4/G6: hidden).

    C:/Python313/python.exe tools/g2_seal.py seal [--n 5]   draw seeds, write runs/g2/seeds.json (gitignored)
                                                            and runs/g2/commitment.txt (commit this one)
    C:/Python313/python.exe tools/g2_seal.py seed <i>       seed i (1-based) on stdout, for run_stringer.ps1 only
    C:/Python313/python.exe tools/g2_seal.py verify         seeds.json still matches the committed commitment
    C:/Python313/python.exe tools/g2_seal.py reveal         after G2: print the seeds and verify

Every command takes --gate <set> (default g2): g4, g6, or g2r1/g2r2 for the G2 retune cycles, each with its own folder
under runs/. Seeds come from the OS CSPRNG, above every range the cues were tuned or regression-tested on (1-60), so tuning
can't have fitted them. The commitment is sha256 over the canonical JSON (seeds + salt). Committing it before
the first run means the seed set can't be swapped after a bad draw without the history showing it.
"""
import hashlib
import json
import re
import secrets
import sys
from pathlib import Path

GATE = sys.argv[sys.argv.index("--gate") + 1] if "--gate" in sys.argv else "g2"
if not re.fullmatch(r"g\d(r\d)?", GATE):
    sys.exit(f"g2_seal: bad seed set {GATE}")
ROOT = Path(__file__).resolve().parent.parent / "runs" / GATE
SEEDS = ROOT / "seeds.json"
COMMIT = ROOT / "commitment.txt"
FLOOR = 1001                 # tuned / golden seeds live in 1-60; keep well clear
CEIL = 2**31


def digest(doc: dict) -> str:
    return hashlib.sha256(json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def load() -> dict:
    if not SEEDS.exists():
        sys.exit(f"g2_seal: no {SEEDS} (run: g2_seal.py seal)")
    return json.loads(SEEDS.read_text())


def committed() -> str:
    if not COMMIT.exists():
        sys.exit(f"g2_seal: no {COMMIT}")
    return COMMIT.read_text().split()[0]


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "seal":
        n = int(sys.argv[sys.argv.index("--n") + 1]) if "--n" in sys.argv else 5
        if SEEDS.exists() or COMMIT.exists():
            sys.exit("g2_seal: already sealed. A re-seal is a re-draw: log why in GATES.md before deleting anything.")
        seeds = []
        while len(seeds) < n:
            s = FLOOR + secrets.randbelow(CEIL - FLOOR)
            if s not in seeds:
                seeds.append(s)
        doc = {"seeds": seeds, "salt": secrets.token_hex(16)}
        ROOT.mkdir(parents=True, exist_ok=True)
        SEEDS.write_text(json.dumps(doc, sort_keys=True, separators=(",", ":")))
        COMMIT.write_text(f"{digest(doc)}  sha256(seeds.json canonical)  {n} seeds\n")
        print(f"sealed {n} seeds. Commit {COMMIT.relative_to(ROOT.parent.parent)} now; never open seeds.json before the gate.")
        return 0
    if cmd == "seed":
        doc = load()
        if digest(doc) != committed():
            sys.exit("g2_seal: seeds.json doesn't match the commitment")
        i = int(sys.argv[2])
        if not 1 <= i <= len(doc["seeds"]):
            sys.exit(f"g2_seal: seed index 1..{len(doc['seeds'])}")
        print(doc["seeds"][i - 1])
        return 0
    if cmd in ("verify", "reveal"):
        doc = load()
        ok = digest(doc) == committed()
        if cmd == "reveal":
            print("seeds:", " ".join(str(s) for s in doc["seeds"]))
        print("commitment:", "ok" if ok else "MISMATCH")
        return 0 if ok else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
