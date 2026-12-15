"""Link the sealed canonical 144 records to the independent all-visible positive control."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
from types import SimpleNamespace

from audit import CONTROL, DATA, HERE, catalog, digest, packed, read, require, rest_seal, sha, stream_rows, write


def verify():
    folder = HERE/"reports/reference-144-v1"
    canonical = DATA/"canonical"
    original = read(DATA/"complete.json")
    seal = read(canonical/"complete.json")
    require(original["total"]==seal["total"]==144 and original["plan"]==sha(DATA/"plan.json"), "bad plan")
    frames,_ = catalog()
    records = {}
    for key in ("inputs","receipts"):
        name = key+".jsonl"
        values = list(stream_rows(canonical/name))
        require([r["id"] for r in values]==sorted(frames) and sha(canonical/name)==seal[key]
                and original[key]==sha(DATA/name)==digest(b"".join(packed(r) for r in values)),
                "canonical/original mismatch "+key)
        records[key] = values
    sources = {s["id"]:s for s in records["inputs"] if s["clip_id"]!="r22"}
    require(len(sources)==138,"wrong split")
    rest_seal(dict(seal=sha(canonical/"complete.json")),SimpleNamespace(sources=sources),frames)
    report = read(folder/"summary.json")
    require(report["plan"]==original["plan"] and report["scope"]=="all" and report["conditions"]==[]
            and report["exr_verified"] and report["intended"]==144 and set(report["inputs"])==set(frames),
            "wrong reference control")
    for name,value in report["sha256"].items():
        require(value==sha(folder/name),"changed positive control "+name)
    details = [json.loads(row) for row in gzip.decompress((folder/"matches.jsonl.gz").read_bytes()).splitlines()]
    require(len(details)==144,"bad result count")
    counts = Counter()
    for rec, frame, source in zip(records["receipts"],details,records["inputs"],strict=True):
        ident = rec["id"]
        refs = report["inputs"][ident]
        require(refs["receipt"]==digest(packed(rec)+b"\n") and refs["image"]==rec["sha256"]
                and refs["mask"]==rec["mask"] and source["time_s"] == rec["t_ms"]/1000,
                "unlinked receipt "+ident)
        require(frame["condition"]==CONTROL and frame["meta"]==frames[ident] and frame["ready"]
                and frame["outcome"]=="ok" and not frame["leftovers"], "non-oracle output")
        for object_ref,result in zip(rec["visible"],frame["details"],strict=True):
            require(object_ref == dict(id=result["truth_id"],pixels=result["pixels"],bbox=result["rect"]),
                    "pixel or rectangle mismatch")
            visible = bool(result["pixels"])
            require(visible == (result["prediction"] is not None) == result["eligible"], "visibility mismatch")
            counts.update(present=1, visible=int(visible), zero=int(not visible))
            if visible:
                require(result["iou"]==1 and result["surface_pixels_covered"]==result["pixels"]
                        and result["name_correct"] and bool(result["code"])==result["code_correct"],"failed control")
                counts.update(edge_correct=int(result["edge_correct"]), code_exact=int(result["code_correct"]))
    truth = report["results"][CONTROL]["groups"]["all"]
    require(all(truth[k]==v for k,v in counts.items()), "positive control totals")
    return dict(canonical=sha(canonical/"complete.json"),inputs=seal["inputs"],receipts=seal["receipts"],
        parent=seal["parent"],control_sha256=sha(folder/"summary.json"),verifier=sha(Path(__file__)),
        images=len(details),rest=len(sources),pilot=144-len(sources),verified=counts)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save",action="store_true")
    a=p.parse_args()
    path=HERE/"reports/canonical-144.json"
    result=verify()
    if a.save:
        with path.open("xb") as file:
            file.write(packed(result)+b"\n")
    else:
        require(read(path)==result,"changed canonical data or verification")
    print(packed(result).decode())
