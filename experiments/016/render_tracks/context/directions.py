"""Detect splits and cross-identity contamination in actual short tracks only."""
from collections import Counter, defaultdict
from pathlib import Path
import sys
import gzip
import io
import score_marks as s
from score_marks import pd, rm, original, DEST, REPORTS, SHORT, sha, packed, digest, require, stable

OUT = REPORTS/"directions"


def audit():
    proof = pd.read(REPORTS/"receipt.json")
    require(sha(DEST/"proof.json")==proof["prediction"] and
            sha(DEST/"links.jsonl.gz")==pd.read(DEST/"proof.json")["files"]["links.jsonl.gz"],
            "changed tracking")
    require(all(sha(pd.HERE/"reports"/k)==v for k,v in proof["labels"].items()),"changed mapping")
    require(sha(REPORTS/"evidence.jsonl.gz")==proof["files"]["evidence.jsonl.gz"], "changed short edges")
    truth = {(name,y["clip"]):y for name in rm.PIN for y in s.rows(pd.folder(name)/"details.jsonl.gz")}
    sources, options, *_ = rm.checked()
    ready = {(cell["detector"],cell["ocr"],cell["mode"],cid)
             for cell in options for cid in sources[cell["detector"]]["clips"]}
    stats, seen = defaultdict(Counter), Counter()
    output = io.BytesIO()
    with gzip.GzipFile(fileobj=output,mode="wb",mtime=0) as stream:
        for stored, row in zip(s.rows(REPORTS/"evidence.jsonl.gz"),s.rows(DEST/"links.jsonl.gz"),strict=True):
            label = {k:row[k] for k in ("detector","ocr","mode","clip")}
            require(all(stored[k]==v for k,v in label.items()), "out of order")
            name, mark, mode, cid = label.values()
            ready.remove((name,mark,mode,cid))
            meta = truth[name,cid]
            frames = sources[name]["clips"][cid]["frames"]
            obs = {node["uid"]:node for f in frames for node in f["nodes"]}
            for d in SHORT:
                local = row["local"][d]
                table, details = original.evaluate_links(dict(**meta,events=obs),local)
                require(details["links"]==stored["adjacent"][d], "link mismatch")
                if mark=="off" and mode in ("text","appearance") and d=="forward":
                    baseline=meta["modes"]["position" if mode=="text" else mode]
                    require(sorted(details["instances"], key=lambda x:x["instance"]) ==
                            sorted(baseline["instances"], key=lambda x:x["instance"]), "baseline ID drift")
                require(all(x["gap_ms"]<=s.tr.WINDOW for x in details["links"]), "long edge")
                # Across distinct sessions track IDs must be disconnected by construction.
                require(not table["storage/long"]["retained"] and not table["storage/long"]["mixed"],
                        "joined across cut")
                total = stats[name,mark,mode,d]
                seen[name,mark,mode,d] += 1
                short = table["storage/short"]
                any_role = table["any_role"]
                broken = sorted({x["instance"] for x in details["decisions"]
                                 if "short" in x["tags"] and x["state"]=="split"})
                local_ids = {x["instance"] for x in details["decisions"] if "short" in x["tags"]}
                total.update(table["storage"])
                total.update(repeated=meta["upper"]["storage"]["repeated_located_ids"],
                             short_ids=len(local_ids),broken_ids=len(broken),short_pairs=short["matched"],
                             split_pairs=short["split"],retained=short["retained"],mixed_pairs=short["mixed"],
                             wrong_links=any_role["links_wrong"],unknown_links=any_role["links_unknown"])
                stream.write(packed(dict(**label,direction=d,broken=broken,ids=details["instances"],
                                         opposite=[x for x in details["links"] if x["state"]=="wrong"]))+b"\n")
    require(not ready and len(stats)==96 and set(seen.values())=={24}, "unbalanced")
    rows = []
    for (name,mark,mode,d), counts in sorted(stats.items()):
        require(counts["short_pairs"]==sum(counts[k] for k in ("split_pairs","retained","mixed_pairs")),
                "inconsistent pair count")
        require(counts["broken_ids"]<=counts["short_ids"]<=counts["repeated"] and
                counts["split_ids"]<=counts["repeated"], "split denominator")
        rows.append(dict(detector=name,ocr=mark,mode=mode,direction=d,**counts))
    return {"totals.tsv":s.tsv(rows),"instances.jsonl.gz":output.getvalue()}


def run(save=False):
    files = audit()
    proof = dict(source=sha(REPORTS/"receipt.json"),scripts=[sha(Path(__file__)),sha(Path(original.__file__))],
                 cases=2304, cells=96, files={k:digest(v) for k,v in files.items()})
    files["proof.json"]=packed(proof)+b"\n"
    for k, v in files.items():
        stable(OUT/k,v,save)
    print(2304,digest(proof))


if __name__=="__main__":
    run("--save" in sys.argv)
