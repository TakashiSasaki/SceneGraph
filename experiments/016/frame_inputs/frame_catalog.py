"""Build an image-free, content-addressed index for the six development schedules."""
from collections import Counter,defaultdict
from fractions import Fraction
import argparse
import csv
import gzip
import io
import json
import platform
import zlib

from scan_inputs import (CACHE,DATASETS,EXP,HERE,METHODS,PILLOW,ROOT,av,encode,frames,hash_bytes,
                         registry,require,write_once)

OUT = HERE/"reports"
FIELDS = ("clip_id","frame_id","number","t_ms","pts","time_base","rotation_ccw","size","rgb_sha256","k4_order")


def schedule(entries,method):
    require(method in METHODS,"unknown selection")
    selected = [r for r in entries if method in r["selected"]]
    if method=="K4":
        selected.sort(key=lambda r:r["k4_order"])
    return selected


def check_group(entries):
    cid = entries[0]["clip_id"]
    require([r["number"] for r in entries]==list(range(len(entries))) and
            all(r["frame_id"]==f"{cid}:{r['number']:08d}" for r in entries),"display sequence "+cid)
    groups = {k:schedule(entries,k) for k in METHODS}
    keys = {k:{r["frame_id"] for r in group} for k,group in groups.items()}
    require(len(groups["K1_equal"])==len(groups["K1"]) and keys["K0"]|keys["K1"]==keys["K2"]
            and keys["K4"]==keys["K2"] and len(keys["K3"])==len(entries),"selection "+cid)
    ordered = sorted(groups["K2"],key=lambda r:hash_bytes(r["frame_id"].encode()))
    require(groups["K4"]==ordered and [r["k4_order"] for r in ordered]==list(range(len(ordered)))
            and all((r["k4_order"] is None)==("K2" not in r["selected"]) for r in entries),
            "shuffled order "+cid)
    origin=Fraction(entries[0]["time_base"])*entries[0]["pts"]
    for r in entries:
        relative = Fraction(r["time_base"])*r["pts"]-origin
        require(r["t_ms"]==r["offset_ms"]+round(1000*relative),"millisecond offset "+r["frame_id"])
        if r["dataset"]=="ego":
            require(r["pts"]==round(Fraction(r["timestamp_ns"]-entries[0]["timestamp_ns"],1000))
                    and r["time_base"]=="1/1000000","camera timestamp "+r["frame_id"])
        require((r["storage"]=="stream")== (r["path"] is None)
                and (r["storage"]=="K2")==("K2" in r["selected"])
                and r["storage"] in ("K2","gap","stream") and r["bytes"]>0 and
                len(r["sha256"])==len(r["rgb_sha256"])==64, "input descriptor "+r["frame_id"])
    return groups


def camera(clip,records,attr):
    movie=(EXP/clip["path"]).resolve()
    require(movie.is_relative_to(ROOT) and movie.stat().st_size==clip["bytes"]
            and frames.digest(movie)==clip["sha256"],"movie changed")
    info = dict(path=movie.relative_to(ROOT).as_posix(),sha256=clip["sha256"],clip_id=clip["clip_id"],
                offset_ms=clip["offset_ms"],bytes=clip["bytes"],time_scope=clip["time_scope"],
                camera_id=clip["camera_id"],frames=len(records),decoder=records[0]["decoder"])
    if "original" not in clip:
        require(movie.suffix==".avi","TUM AVI")
        return info,[{} for r in records]
    from ego_video import packets, TOPIC
    metadata = attr[clip["original"]]
    raw,stamp = movie.with_suffix(".mcap"),movie.with_suffix(".jsonl")
    require(movie.stem==clip["original"] and frames.digest(raw)==metadata["sha256"] and
            raw.stat().st_size==metadata["bytes"] and frames.digest(stamp)==clip["timeline_sha256"],
            "MCAP origin "+clip["clip_id"])
    timeline = list(frames.lines(stamp))
    require(len(timeline)==len(records)==metadata["frames"] and clip["topic"]==TOPIC,"MCAP timeline")
    stamps = []
    for r,t,(stamp_ns,log_ns,payload) in zip(records,timeline,packets(raw),strict=True):
        require(stamp_ns==t["timestamp_ns"] and log_ns==t["log_time_ns"] and
                t["number"]==r["number"] and t["pts_us"]==r["pts"] and
                t["pts_us"]==round((t["timestamp_ns"]-timeline[0]["timestamp_ns"])/1000),
                "MCAP/MP4 link "+r["frame_id"])
        stamps.append(dict(timestamp_ns=stamp_ns,log_time_ns=log_ns,h264_sha256=hash_bytes(payload),
                           h264_bytes=len(payload)))
    return dict(info,topic=clip["topic"],mcap=raw.relative_to(ROOT).as_posix(),mcap_sha256=metadata["sha256"],
                timeline=stamp.relative_to(ROOT).as_posix(),timeline_sha256=clip["timeline_sha256"]),stamps


def combine():
    attribution = EXP/"ego_attribution.json"
    attrs = {d["chunk_id"]:d for d in frames.load(attribution)["files"]}
    meta = dict(clips={},sources={},credit_sha256=frames.digest(attribution),
                remux_sha256=frames.digest(EXP/"ego_video.py"),python=platform.python_version(),
                pyav=av.__version__,pillow=PILLOW,zlib=zlib.ZLIB_RUNTIME_VERSION,codec_threads=1)
    table = []
    for dataset in DATASETS:
        clips,entries,saved,pins=registry(dataset)
        meta["sources"][dataset]=pins
        for cid,clip in clips.items():
            reference = entries[cid]
            receipt = json.loads(gzip.decompress((CACHE/(cid+".json.gz")).read_bytes()))
            require(receipt["spec"]==dict(dataset=dataset,clip=cid,hashes=pins,pyav=av.__version__,
                    pillow=PILLOW,zlib=zlib.ZLIB_RUNTIME_VERSION,threads=1) and
                    hash_bytes(encode(receipt["inputs"]))==receipt["digest"],"scan drift "+cid)
            info,stamps = camera(clip,reference,attrs)
            meta["clips"][cid]=dict(info,dataset=dataset,input_receipt=receipt["digest"])
            for ref,packet,stamp in zip(reference,receipt["inputs"],stamps,strict=True):
                key = ref["frame_id"]
                require(key==packet["frame_id"] and (key in saved)==(packet["storage"]!="stream"),"cache map")
                if key in saved:
                    require(all(packet[k]==v for k,v in saved[key].items()) and
                            frames.digest(ROOT/packet["path"])==packet["sha256"],"archived PNG changed "+key)
                basic = {k:ref[k] for k in FIELDS}
                basic.update(packet)
                table.append(dict(**basic,**stamp,dataset=dataset,offset_ms=clip["offset_ms"],
                                  selected=[k for k in METHODS if k in ref["selected"]]))
            print("linked",cid,len(reference),flush=True)
    return meta,table


def count(values):
    c = Counter(r["storage"] for r in values)
    return dict(total=len(values),k2_png=c["K2"],gap_png=c["gap"],stored=c["K2"]+c["gap"],
                stream=c["stream"],png_bytes=sum(r["bytes"] for r in values),
                rgb_bytes=sum(3*r["size"][0]*r["size"][1] for r in values))


def tab(rows):
    buf=io.StringIO()
    writer=csv.DictWriter(buf,fieldnames=list(rows[0]),delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode()


def summarize(meta,table):
    clips = defaultdict(list)
    for entry in table:
        clips[entry["clip_id"]].append(entry)
    require(set(clips)==set(meta["clips"]) and len(clips)==14 and
            len(table)==len({r["frame_id"] for r in table})==16862,"A02 scope")
    coverage,orders = [],[]
    for cid,records in clips.items():
        info=meta["clips"][cid]
        require(len(records)==info["frames"] and all(r["dataset"]==info["dataset"] for r in records),
                "origin "+cid)
        verified = [{k:r[k] for k in ("frame_id","bytes","path","sha256","storage")} for r in records]
        require(hash_bytes(encode(verified))==info["input_receipt"],"packet order changed "+cid)
        selected=check_group(records)
        for method,data in selected.items():
            coverage.append(dict(dataset=info["dataset"],clip_id=cid,method=method,**count(data)))
            orders.append(dict(dataset=info["dataset"],clip_id=cid,method=method,
                               mode="independent" if method=="K4" else "display_order",
                               ordered_ids=hash_bytes(encode([r["frame_id"] for r in data])),
                               ordered_png=hash_bytes(encode([r["sha256"] for r in data]))))
    totals = []
    for ds in (*DATASETS,"all"):
        for method in METHODS:
            group = [r for r in table if method in r["selected"] and (r["dataset"]==ds or ds=="all")]
            totals.append(dict(dataset=ds,method=method,**count(group)))
    return {"coverage.tsv":tab(coverage),"totals.tsv":tab(totals),"orders.tsv":tab(orders)}


def verify_origins(meta,table):
    """Check the tracked source catalogs. This path does not require the original movies."""
    require(frames.digest(EXP/"ego_attribution.json")==meta["credit_sha256"],"attribution drift")
    require(frames.digest(EXP/"ego_video.py")==meta["remux_sha256"],"camera reader drift")
    origin={r["chunk_id"]:r for r in frames.load(EXP/"ego_attribution.json")["files"]}
    for dataset in DATASETS:
        pins=meta["sources"][dataset]
        group=[e for e in table if e["dataset"]==dataset]
        movie,index,k2=EXP/(dataset+"_sources.json"),EXP/(dataset+"_frames.jsonl"),EXP/("inputs/"+dataset+".jsonl")
        for path in (movie,index,k2,EXP/"frames.py",HERE/"scan_inputs.py"):
            require(frames.digest(path)==pins[path.name],"origin drift "+str(path))
        clips={r["clip_id"]:r for r in frames.load(movie)["clips"]}
        saved={r["frame_id"]:r for r in frames.lines(k2)}
        require(set(saved)=={r["frame_id"] for r in group if r["storage"]=="K2"},"K2 correspondence")
        for r,ref in zip(group,frames.lines(index),strict=True):
            cid = r["clip_id"]
            info=meta["clips"][cid]
            require(all(r[k]==ref[k] for k in FIELDS) and info["sha256"]==ref["video_sha256"]==clips[cid]["sha256"]
                    and r["selected"]==[m for m in METHODS if m in ref["selected"]]
                    and r["offset_ms"]==clips[cid]["offset_ms"]
                    and (EXP/clips[cid]["path"]).resolve()==(ROOT/info["path"]).resolve(),
                    "source correspondence "+r["frame_id"])
            if r["storage"]=="K2":
                old=saved[r["frame_id"]]
                require(all(r[k]==old[k] for k in ("path","sha256","clip_id","t_ms")), "K2 packet "+r["frame_id"])
            if dataset=="ego":
                require(info["mcap_sha256"]==origin[clips[cid]["original"]]["sha256"]
                        and info["timeline_sha256"]==clips[cid]["timeline_sha256"]
                        and r["h264_bytes"]>0 and len(r["h264_sha256"])==64,"camera source "+cid)


def packed_table(table):
    out=io.BytesIO()
    with gzip.GzipFile(filename="",mode="wb",fileobj=out,mtime=0,compresslevel=6) as fp:
        for r in table:
            fp.write(encode(r)+b"\n")
    return out.getvalue()


def publish():
    meta,table=combine()
    verify_origins(meta,table)
    outputs = summarize(meta,table)
    outputs.update({"inputs.jsonl.gz":packed_table(table),"videos.json":encode(meta)+b"\n"})
    lock = dict(files={k:hash_bytes(v) for k,v in outputs.items()},rows=len(table),methods=list(METHODS),
                code={n:frames.digest(HERE/n) for n in ("scan_inputs.py","frame_catalog.py","replay_inputs.py")},
                clips=len(meta["clips"]),all_source_frames_redecoded=True,source_selection_recomputed=True,
                inference_runs=0)
    outputs["lock.json"]=encode(lock)+b"\n"
    for f,b in outputs.items():
        write_once(OUT/f,b)


def read_catalog(root=OUT):
    lock=frames.load(root/"lock.json")
    require(set(lock["files"])=={"videos.json","inputs.jsonl.gz","coverage.tsv","orders.tsv","totals.tsv"}
            and all(frames.digest(root/f)==digest for f,digest in lock["files"].items()),"file checksum")
    meta=frames.load(root/"videos.json")
    with gzip.open(root/"inputs.jsonl.gz","rb") as fp:
        table=[json.loads(line) for line in fp]
    require(len(table)==lock["rows"] and list(METHODS)==lock["methods"] and
            all(frames.digest(HERE/f)==v for f,v in lock["code"].items()),"worker drift")
    verify_origins(meta,table)
    for name,data in summarize(meta,table).items():
        require((root/name).read_bytes()==data,"unstable summary "+name)
    return meta,table


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("stage",choices=("build","check"))
    a=ap.parse_args()
    if a.stage=="build":
        publish()
    metadata,index=read_catalog()
    print(len(metadata["clips"]),"videos",len(index),"frames")
    print((OUT/"totals.tsv").read_text(encoding="utf8"),end="")
