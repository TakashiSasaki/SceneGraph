"""Image-only manifests. Never read questions, reference boxes or inventory IDs."""
import argparse
from pathlib import Path
from frames import catalog, digest, lines, load, save

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
DATASETS={
    "tum":(HERE/"tum_sources.json",HERE/"tum_frames.jsonl"),
    "ego":(HERE/"ego_sources.json",HERE/"ego_frames.jsonl"),
    "synthetic":(HERE/".local/demo-v2/sources.json",HERE/"inputs/synthetic_frames.jsonl"),
    "public":(HERE/"public_media/still_sources.json",HERE/"public_media/still_frames.jsonl"),
}


def freeze(path,rows):
    if path.exists():
        if list(lines(path))!=rows:
            raise ValueError(f"Manifest changed: {path}")
    else:
        save(path,rows,many=True)


def prepare(name):
    manifest,records=DATASETS[name]
    catalog_id=digest(manifest)
    clips={clip["clip_id"]:clip for clip in load(manifest)["clips"]}
    if name=="synthetic":
        freeze(records,[dict(r,size=list(r["size"])) for r in catalog(manifest)])
    inputs=[]
    for f in lines(records):
        if f["sources_sha256"]!=catalog_id:
            raise ValueError("Source catalog changed")
        cid=f["clip_id"]
        n=f["number"]
        clip=clips[cid]
        if name in ("tum","ego"):
            if "K2" not in f["selected"]:
                continue
            image=ROOT/f".local/data/{name}016/K2/{cid}_{n:08d}.png"
        else:
            image=(manifest.parent/clip["photos"][n]["path"]).resolve()
        content=digest(image)
        if name not in ("tum","ego") and content!=f["photo_sha256"]:
            raise ValueError(f"Image changed: {image}")
        inputs.append(dict(id=f"{cid}_{n:08d}",sha256=content,path=image.relative_to(ROOT).as_posix(),
                           clip_id=cid,frame_id=f["frame_id"],time_s=(f["t_ms"]-clip["offset_ms"])/1000,
                           t_ms=f["t_ms"]))
    if len({r["id"] for r in inputs})!=len(inputs) or not inputs:
        raise ValueError("Invalid input IDs")
    freeze(HERE/f"inputs/{name}.jsonl",inputs)
    print(name,len(inputs),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("datasets",nargs="+",choices=list(DATASETS))
    for dataset in parser.parse_args().datasets:
        prepare(dataset)
