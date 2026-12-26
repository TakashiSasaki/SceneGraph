"""Package terminal 016 recognition runs separately from snapshots taken at earlier stages."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import shutil

import recognition_chain as chain
from build_evidence import ROOT, OUT, journals, artifacts, make, plain, rows, require, sha
from extend_evidence import closed_logs, extend, read
from restore import catalog, destination, restore


def replay_vectors(folder,out):
    """Recompute the original rankings with the recorded vectors, without loading media or model weights."""
    import scene_search as scene
    import numpy as np
    inputs,qs,_ = scene.metadata()
    data = scene.search.build_index(inputs,scene.rows(folder/"predictions.jsonl"))
    require(read(out/"index.json")==data and read(out/"environment.json")["device"]=="cpu",
            "index or search device differs")
    counts = {"documents":len(data["passages"]),"e5_ja":len(qs),"e5_en":len(qs)}
    vectors = {}
    lengths = read(out/"tokens.json")
    for name,n in counts.items():
        a = np.load(out/(name+".npy"),allow_pickle=False)
        require(len(lengths[name])==n and a.shape==(n,384) and np.isfinite(a).all() and
                np.allclose(np.linalg.norm(a,axis=1),1,atol=1e-4),"invalid saved vectors")
        vectors[name] = a
    expected = scene.search.rankings(inputs,qs,data,vectors)
    checked = 0
    for row,other in zip(rows(out/"rankings.jsonl"),expected,strict=True):
        require(row==other,"rank, candidate or score differs")
        checked += 1
    require(checked==16632,"incomplete vector replay")
    print("Matched",checked,"rankings using",counts["documents"],"document vectors")


def search_files(folder,pixels):
    import scene_search as scene
    out = scene.search.search_folder(folder,"search-v1")
    scene.plan.verify_frozen(folder)
    result = scene.verify(folder,out)
    saved = read(out/"complete.json")
    for k,h in saved["files"].items():
        require(sha(out/k)==h,"changed vector search "+k)
    require(sha(out/"matches.jsonl")==result["detail_sha256"],"missing matches")
    if pixels:
        inputs,qs,data,records = scene.score.replay(folder,out)
        require(len(records)==16632 and len(inputs)==36 and len(qs)==72,"search drift")
    else:
        replay_vectors(folder,out)
    return [out/k for k in sorted(scene.search.OUTPUTS|{"complete.json","matches.jsonl","evaluation.json"})]


def verify(folder,pixels,offline):
    chain.replay(folder,pixels=pixels,offline=offline)
    servers = list((folder/"servers").glob("*/stop.json"))
    n = 3 if folder.name=="render-pilot-v1" else 2
    require(len(servers)==2*n and Counter(p.parent.name[0] for p in servers)=={"Q":n,"G":n},
            "missing or extra server sessions")
    if folder.name=="scene-v1":
        search_files(folder,pixels)


def source_files(folder):
    validate = list(journals(folder))
    validate.extend(artifacts(folder))
    validate.extend(closed_logs(folder))
    if folder.name=="scene-v1":
        validate.extend(plain(search_files(folder,False)))
    seen = set()
    for path,key,n in validate:
        require(path.is_relative_to(folder) and path.resolve()==path and path.is_file() and path not in seen,
                "duplicate or unsafe input "+str(path))
        seen.add(path)
        if key is not None:
            require(path.stat().st_size==n and sha(path)==key,"changed attachment")
        yield path,key or sha(path),path.stat().st_size


def stage(folder):
    target = chain.SNAPSHOTS/folder.name
    for src,key,n in source_files(folder):
        out = target/src.relative_to(folder)
        require(out==destination(ROOT,out.relative_to(ROOT).as_posix()),"invalid staging target")
        if not out.exists():
            out.parent.mkdir(parents=True,exist_ok=True)
            with src.open("rb") as a, out.open("xb") as b:
                shutil.copyfileobj(a,b)
        require(out.stat().st_size==n and sha(out)==key,"staging mismatch")
        yield out,key,n


def package(name):
    folder = chain.audit.run_path(name)
    verify(folder,pixels=True,offline=True)
    yield from package_records(folder,"016-snapshots")


def package_records(folder,base_group):
    name = folder.name
    records = list(stage(folder))
    require(len(set(p for p,k,n in records))==len(records),"two sources for one record")
    for is_log in (False,True):
        key = "016-snapshot-"+name+("-logs" if is_log else "")
        group = "logs" if is_log else base_group
        items = [(p,h,n) for p,h,n in records if (p.suffix==".log")==is_log]
        make(key,items)
        meta = read(OUT/(key+".json"))
        require(not (OUT/(key+".review")).exists() and meta["files"]==len(items),"review "+key)
        archive = OUT/(key+".zip")
        restore(archive,meta,ROOT,verify=True)
        from zipfile import ZipFile
        with ZipFile(archive) as z:
            require(json.loads(z.read("index.json"))==[[p.relative_to(ROOT).as_posix(),h,n] for p,h,n in items],
                    "stale snapshot index")
        yield key,meta,[group]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("runs",nargs="+",choices=tuple(chain.RUNS))
    cli.add_argument("--offline",action="store_true")
    cli.add_argument("--pixels",action="store_true",help="rebuild requests and scene vectors with source frames")
    cli.add_argument("--tag",help="maintainer only, build local archives")
    cli.add_argument("--output",type=Path,help="new catalog for local review")
    a = cli.parse_args()
    require(len(a.runs)==len(set(a.runs)),"duplicate run")
    if a.tag:
        require(a.output and not a.output.exists() and re.fullmatch("evidence-recognition-[0-9]{8}",a.tag),
                "use a new destination and date")
        before = catalog()
        require(a.tag not in [r["release"] for r in before["files"].values()],"published tag")
        additions = [item for name in a.runs for item in package(name)]
        if "household-common-v1" in a.runs:
            from household_masks import package as masks
            additions.append(masks())
            from household_lookup import package as lookup
            additions.append(lookup())
        after = extend(before,a.tag,additions)
        with a.output.open("x",encoding="utf8",newline="\n") as file:
            json.dump(after,file,indent=2)
            file.write("\n")
    else:
        require(not a.output,"unexpected output")
        for name in a.runs:
            verify(chain.SNAPSHOTS/name,a.pixels,a.offline)


if __name__=="__main__":
    main()
