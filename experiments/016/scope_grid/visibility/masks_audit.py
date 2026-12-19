"""Measure object occlusion for C02 by replaying the same camera on CPU."""
import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import score
from design import EXP, FRAME_IDS, require, s, tsv
sys.path.insert(0, str(EXP / "still_storage" / "visibility"))
import camera
import detail

STORE = EXP / ".local" / "scope-grid-visibility-v1"


def check_mask(key, spec, blob, ref):
    ids = [n["id"] for n in spec["inventory"]]
    hidden = [dict(id=k, reason="zero_pixels") for k in ids if k not in ref["nodes"]]
    with camera.Image.open(camera.SOURCE / (key + ".mask.png")) as img:
        return camera.observations(key, spec, blob, camera.np.asarray(img), dict(ref, hidden=hidden))


def collect(save=False):
    originals = score.references()
    versions = {p.name: s.sha(p) for p in
                (camera.BLENDER, camera.HERE / "masks.py", EXP / "render3d" / "draw.py")}
    old = s.read(camera.HERE / "camera.json")["panels"]["p24"]
    old_rows = detail.load_pixels()
    panels, rows = {}, []
    for idx, key in enumerate(FRAME_IDS):
        ref = originals[key]
        raw = camera.SOURCE / (key + ".json")
        receipt = camera.SOURCE / (key + ".receipt.json")
        spec = s.read(raw)
        seal = s.read(receipt)
        require(seal["spec"] == s.sha(raw) and seal["id"] == key and
                seal["sha256"] == ref["sha256"] and seal["mask"] == s.sha(camera.SOURCE / (key + ".mask.png")),
                "different frame " + key)
        path = STORE / (key + ".u16.gz") if idx else camera.CACHE / "p24.u16.gz"
        if save and idx and not path.exists():
            blob = camera.render(key, raw, spec)
            check_mask(key, spec, blob, ref)
            score.publish(path, blob, True)
        blob = path.read_bytes()
        source = dict(source=s.sha(receipt), spec=s.sha(raw), versions=versions, sha256=s.digest(blob),
                      shape=[1 + len(spec["inventory"]), *reversed(spec["size"])])
        if not idx:
            require(all(old[k] == v for k, v in source.items()) and old == s.read(camera.CACHE / "p24.json"),
                    "changed p24 source")
        values = check_mask(key, spec, blob, ref)
        if not idx:
            for r in values:
                if r["visible_px"]:
                    linked = old_rows["p24", r["id"]]
                    require(all(str(v) == linked[k] for k, v in r.items() if k != "image"), "p24 mismatch")
        panels[key] = source
        rows.extend(values)
        print(key, len(values), sum(r["visible_px"] > 0 for r in values), source["sha256"][:12], flush=True)
    require(len(rows) == len({(r["image"], r["id"]) for r in rows}) == 108 and
            sum(r["visible_px"] > 0 for r in rows) == 72, "unexpected panel")
    data = tsv(rows)
    proof = dict(panels=panels, pixels=s.digest(data), code=s.sha(Path(__file__)),
                 camera=s.sha(Path(camera.__file__)), protocol=s.sha(HERE / "PLAN.md"),
                 original=s.sha(camera.HERE / "camera.json"))
    score.publish(HERE / "pixels.tsv", data, save)
    score.publish(HERE / "masks.json", s.packed(proof) + b"\n", save)
    return {(r["image"], r["id"]): r for r in rows if r["visible_px"]}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    STORE.mkdir(exist_ok=True, parents=True)
    with camera.lock(STORE / "writer.lock"):
        collect(args.save)
