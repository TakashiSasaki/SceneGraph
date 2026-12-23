"""Verify unchanged analyses from the first 22 runs and preserve their published provenance."""
from hashlib import sha256
import json
from pathlib import Path

from grid import publish

BASE = Path(__file__).resolve().parent
HISTORY = BASE / "rejections" / "diagnostic_versions.json"
READER = BASE / "context_error.py"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def _mapping(receipt):
    # Only already published, byte-identical receipts can reference the former program.
    data = json.loads(HISTORY.read_bytes())
    key = receipt.relative_to(BASE).as_posix()
    if key not in data["receipts"]:
        return {}
    if digest(receipt) != data["receipts"][key] or digest(READER) != data["reader"]:
        raise ValueError("historical evidence changed: " + key)
    return data["versions"]


def source_matches(path, recorded, receipt):
    """Accept the original or its pinned successor only for an unchanged historical receipt."""
    current = digest(path)
    versions = _mapping(receipt)
    if not versions:
        doc = json.loads(receipt.read_bytes())
        return (recorded == current and doc.get("context_reader") == digest(READER)
                and doc.get("diagnostic_reader") == digest(Path(__file__)))
    approved = versions.get(path.relative_to(BASE).as_posix())
    return current == recorded if not approved else approved == {"before": recorded, "now": current}


def publish_result(path, raw, save):
    """Check the previous metadata byte for byte apart from the explicitly versioned code field."""
    if path.name not in ("receipt.json", "proof.json"):
        return publish(path, raw, save)
    versions = _mapping(path)
    doc = json.loads(raw)
    if not versions:
        doc.update(context_reader=digest(READER), diagnostic_reader=digest(Path(__file__)))
        from design import s
        return publish(path, s.packed(doc)+b"\n", save)
    # No writer for an existing record. Its code hashes describe the original execution.
    prior = json.loads(path.read_bytes())
    code = "script" if "script" in prior else "code"
    before = prior.pop(code)
    now = doc.pop(code)
    if prior != doc:
        raise ValueError("historical result changed: " + str(path))
    changed = {v["before"]: v["now"] for v in versions.values()}
    if isinstance(before, dict):
        expected = {k: changed.get(v, v) for k, v in before.items()}
    else:
        expected = changed[before]
    if expected != now:
        raise ValueError("unregistered diagnostic change: " + str(path))
