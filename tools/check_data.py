"""Validate every JSON file under data/: it must parse, and if data/schema/<lane>/<stem>.schema.json exists it must
validate against it (jsonschema, when installed). Exit code = number of bad files.

Files without a schema are only parse-checked here. Their structure is enforced by the sim's strict loader
(serde deny_unknown_fields), which `cargo test` exercises on the embedded data; the summary says which is which.

    C:/Python313/python.exe tools/check_data.py data
"""
import json
import sys
from pathlib import Path

try:
    import jsonschema
except ImportError:
    jsonschema = None


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "data")
    schemas = {p.name.removesuffix(".schema.json"): p for p in (root / "schema").rglob("*.schema.json")}
    bad = checked = validated = 0
    unschema = []
    for f in sorted(root.rglob("*.json")):
        if "schema" in f.relative_to(root).parts:
            continue
        checked += 1
        try:
            doc = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"BAD  {f}: {e}")
            bad += 1
            continue
        schema = schemas.get(f.stem) or schemas.get(f.stem.rstrip("0123456789"))    # desk01 -> desk.schema.json
        if not schema:
            unschema.append(str(f.relative_to(root)))
        if schema and jsonschema:
            validated += 1
            try:
                jsonschema.validate(doc, json.loads(schema.read_text(encoding="utf-8")))
            except jsonschema.ValidationError as e:
                print(f"BAD  {f}: {e.message} at {list(e.absolute_path)}")
                bad += 1
                continue
    for cues in sorted((root / "cues").glob("*.json")):
        if cues.name.startswith("lines_"):
            continue
        text = root / "cues" / f"lines_{cues.stem}.json"
        if not text.exists():
            continue
        spoken = set()
        for c in json.loads(cues.read_text(encoding="utf-8"))["cues"]:
            if c["kind"] in ("radio", "vehicle"):
                spoken |= set(c.get("lines", []))
                for v in c.get("lines_by_site", {}).values():
                    spoken |= set(v)
        have = set(json.loads(text.read_text(encoding="utf-8")).get("lines", {}))
        if spoken - have:
            print(f"BAD  {text}: no caption for {sorted(spoken - have)}")
            bad += 1
        placeholders = sum(1 for v in json.loads(text.read_text(encoding="utf-8"))["lines"].values() if v.startswith("[PH]"))
        if placeholders:
            print(f"  note: {text.name} has {placeholders} Spec placeholder lines ([PH]); the copy is Knox's")
    mode = "" if jsonschema else " (jsonschema missing: pip install jsonschema)"
    print(f"check_data: {checked} files parsed, {validated} schema-validated{mode}, {bad} bad")
    if unschema:
        print(f"  parse-only here (sim data: structure via its strict loader; captions: coverage check above): {', '.join(unschema)}")
    return bad


if __name__ == "__main__":
    sys.exit(main())
