from pathlib import Path
import requests
import os
from frames import digest,save,load,HERE

REV="87416418657359cb625c412a48b6e1d6d41c29bd"
DIR=HERE/".local/tessdata"
MANIFEST=HERE/"ocr_assets.json"


def fetch():
    DIR.mkdir(exist_ok=True,parents=True)
    files=[]
    for name in ["eng.traineddata","jpn.traineddata","jpn_vert.traineddata","LICENSE"]:
        url=f"https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/{REV}/{name}"
        p=DIR/name
        if not p.is_file():
            res=requests.get(url,timeout=60)
            res.raise_for_status()
            if name!="LICENSE" and len(res.content)<500000:
                raise IOError("invalid binary response")
            tmp=p.with_suffix(p.suffix+".part")
            tmp.write_bytes(res.content)
            os.replace(tmp,p)
        files.append(dict(name=name,url=url,sha256=digest(p),size=p.stat().st_size))
    config=dict(repo="tesseract-ocr/tessdata_fast",revision=REV,files=files,
                binding="tesserocr==2.13.0",engine="Tesseract 5.5.4")
    if MANIFEST.exists():
        if config!=load(MANIFEST):
            raise ValueError("wrong OCR asset")
    else:
        save(MANIFEST,config)
    print([(r["name"],r["size"]) for r in files])


if __name__=="__main__":
    fetch()
