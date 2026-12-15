"""Single-thread Tesseract on full frames and exact detector crops. No scoring data."""
from evidence import (EXP, SOURCE, compressed, digest, inputs, observation_plan, parse,
                      provenance, publish, read, require, sha, unpacked, validate)
import math
from pathlib import Path
from PIL import Image
import ocr

PARAMS = dict(languages="eng", psm=int(ocr.t.PSM.SPARSE_TEXT), angles=[0,90,270],
              crop_scale=2, frame_scale=3, rectangle="floor_min_ceil_max_exclusive", adaptive_reset=True)


def assets():
    asset = read(ocr.MANIFEST)
    expected = next(row for row in asset["files"] if row["name"]=="eng.traineddata")
    engine = ocr.t.tesseract_version()
    require(sha(ocr.DIR/expected["name"])==expected["sha256"] and
            engine.splitlines()[0].casefold()==asset["engine"].casefold(),"OCR engine mismatch")
    lib, = Path(ocr.t.__file__).parent.glob("*.pyd")
    return dict(language=expected["sha256"],revision=asset["revision"],engine=engine,
                binding=sha(lib),module=sha(ocr.t.__file__),assets=sha(ocr.MANIFEST),
                ocr_py=sha(EXP/"ocr.py"),pillow=Image.__version__)


def rect(bbox,size):
    dims = size*2
    r = [int((math.floor if i<2 else math.ceil)(v*dims[i])) for i,v in enumerate(bbox)]
    require(0<=r[0]<r[2]<=size[0] and 0<=r[1]<r[3]<=size[1],"invalid crop")
    return tuple(r)


def inventory(obs,images):
    boxes = {k:set() for k in images}
    for row in obs:
        frame = row["frame"]
        boxes[frame].update(rect(n["bbox"],images[frame].size) for n in row["nodes"])
    jobs = []
    for f,im in sorted(images.items()):
        for crop in [None,*sorted(boxes[f])]:
            for angle in PARAMS["angles"]:
                jobs.append(dict(frame=f,rect=list(crop) if crop else None,angle=angle,
                                 scale=PARAMS["crop_scale" if crop else "frame_scale"]))
    return jobs


def resized(im,job):
    if job["rect"]:
        im = im.crop(job["rect"])
    angle = job["angle"]
    if angle:
        im = im.transpose({90:Image.Transpose.ROTATE_90,270:Image.Transpose.ROTATE_270}[angle])
    return im.resize(tuple(d*job["scale"] for d in im.size),Image.Resampling.LANCZOS)


def run(jobs,images):
    # The 016 engine, TSV parser and orientation transform. Reset between unrelated crops.
    with ocr.t.PyTessBaseAPI(path=str(ocr.DIR),lang=PARAMS["languages"],psm=PARAMS["psm"]) as api:
        for i,job in enumerate(jobs):
            page = resized(images[job["frame"]],job)
            record = dict(job,ordinal=i,processed_sha256=digest(page.tobytes()),size=list(page.size))
            api.Clear()
            api.ClearAdaptiveClassifier()
            raw = ""
            try:
                api.SetImage(page)
                api.Recognize()
                raw = api.GetTSVText(0)
                words = ocr.words(raw,*page.size,job["angle"])
                yield dict(record,raw=raw,word_count=len(words),status="ok",words_sha256=digest(words))
            except (RuntimeError,ValueError) as exc:
                yield dict(record,raw=raw,word_count=0,status="failed",error=str(exc))
            if (i+1)%500==0:
                print("OCR",i+1,len(jobs),flush=True)


def metadata(jobs,rows,obs):
    return dict(inputs=inputs(obs),parameters=PARAMS,assets=assets(),jobs=len(jobs),
                jobs_sha256=digest(jobs),raw_words=sum(r["word_count"] for r in rows),
                failures=sum(r["status"]!="ok" for r in rows),frames=len({x["frame"] for x in jobs}),
                unique_crops=sum(x["rect"] is not None and not x["angle"] for x in jobs),
                observations=sum(len(r["nodes"]) for r in obs),
                code=provenance(["read_text.py"]))


def load(folder,images,obs):
    saved = validate(folder,["raw.jsonl.gz"])
    rows = unpacked(folder/"raw.jsonl.gz")
    jobs = inventory(obs,images)
    expected = metadata(jobs,rows,obs)
    require(saved==dict(expected,files=saved["files"]),"changed OCR inputs, assets or recipe")
    for i,(job,row) in enumerate(zip(jobs,rows,strict=True)):
        require(row["ordinal"]==i and all(row[k]==v for k,v in job.items()) and
                row["status"] in ("ok","failed"), "job mismatch")
        page = resized(images[job["frame"]],job)
        require(list(page.size)==row["size"] and digest(page.tobytes())==row["processed_sha256"],
                "OCR page changed")
        if row["status"]=="ok":
            words = ocr.words(row["raw"],*row["size"],row["angle"])
            require(len(words)==row["word_count"] and digest(words)==row["words_sha256"],"TSV changed")
    return rows


def main():
    folder,check = parse(__doc__)
    _,images,obs = observation_plan()
    assets()
    jobs = inventory(obs,images)
    print("planned",len(jobs),flush=True)
    rows = list(run(jobs,images))
    meta = metadata(jobs,rows,obs)
    publish(folder/"ocr",meta,{"raw.jsonl.gz":compressed(rows)},check)
    print("failures",meta["failures"],"words",meta["raw_words"])


if __name__=="__main__":
    main()
