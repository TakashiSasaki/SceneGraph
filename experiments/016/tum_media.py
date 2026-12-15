"""Acquire public RGB movies and record source bytes. No location ground truth."""
from pathlib import Path
import hashlib
import json
import requests

HERE = Path(__file__).resolve().parent
CACHE = HERE.parents[1]/".local/data/tum016"
BASE = "https://webshare.cvg.cit.tum.de/g/rgbd/dataset/"
CREDIT = "J. Sturm, N. Engelhard, F. Endres, W. Burgard, D. Cremers. A Benchmark for the Evaluation of RGB-D SLAM Systems, IROS 2012."
CLIPS = [("freiburg1_desk","f1office","T0"),("freiburg1_desk2","f1office","T1"),
         ("freiburg2_desk","f2office","T0"),("freiburg3_long_office_household","f3office","T0"),
         ("freiburg3_cabinet","f3cabinet","T0"),("freiburg3_cabinet_validation","f3cabinet","T1")]


def main():
    CACHE.mkdir(parents=True,exist_ok=True)
    rows=[]
    for name,scene,session in CLIPS:
        url=BASE+name.split("_")[0]+"/rgbd_dataset_"+name+"-rgb.avi"
        dst=CACHE/(name+".avi")
        if not dst.exists():
            r=requests.get(url,timeout=60)
            if not r.ok or r.content[:4]!=b"RIFF" or r.content[8:12]!=b"AVI ":
                print("unavailable",name,r.status_code)
                continue
            with dst.open("xb") as f:
                f.write(r.content)
        data=dst.read_bytes()
        if data[:4]!=b"RIFF" or len(data)<int.from_bytes(data[4:8],"little")+8:
            raise ValueError("bad AVI "+name)
        row=dict(scene_id=scene,session_id=session,clip_id=name,camera_id="rgb",kind="video",
                 path="../../.local/data/tum016/"+dst.name,sha256=hashlib.sha256(data).hexdigest(),
                 bytes=len(data),url=url,offset_ms=0,time_scope="relative to this clip only",
                 use="development; no verified cross-clip chronology or object inventory")
        rows.append(row)
        print(name,len(data),flush=True)
    manifest=dict(split="development",clips=rows,credit=CREDIT,license="CC BY 4.0",
                  license_url="https://creativecommons.org/licenses/by/4.0/",
                  attribution_source="https://cvg.cit.tum.de/data/datasets/rgbd-dataset",
                  index=BASE,modifications="Original RGB AVI unchanged. Frames derived separately.")
    path=HERE/"tum_sources.json"
    if path.exists() and json.loads(path.read_text())!=manifest:
        raise ValueError("source list changed; use a new manifest")
    path.write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    main()
