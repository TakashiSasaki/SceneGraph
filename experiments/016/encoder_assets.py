"""Pin locally evaluated, offline retrieval baselines. No remote inference or uploads."""
import hashlib
import huggingface_hub as hf
from frames import HERE,save,digest,load
from pathlib import Path

ROOT=HERE.parents[1]
ASSETS=ROOT/".local/weights/016"
MODELS=[
    ("intfloat/multilingual-e5-small","614241f622f53c4eeff9890bdc4f31cfecc418b3","mit"),
    ("google/siglip-base-patch16-224","7fd15f0689c79d79e38b1c2e2e2370a7bf2761ed","apache-2.0"),
]
INCLUDE={"config.json","README.md","tokenizer.json","special_tokens_map.json","tokenizer_config.json",
         "model.safetensors","preprocessor_config.json","spiece.model","sentencepiece.bpe.model"}


def fetch():
    rows=[]
    for repo,rev,license_id in MODELS:
        info=hf.model_info(repo,revision=rev,files_metadata=True,token=False)
        if info.sha!=rev:
            raise ValueError(repo)
        files=[]
        for f in info.siblings:
            name=f.rfilename
            if name not in INCLUDE:
                continue
            path=Path(hf.hf_hub_download(repo,name,revision=rev,token=False,local_dir=ASSETS/repo))
            check=digest(path)
            if f.size!=path.stat().st_size or (f.lfs and f.lfs.sha256!=check):
                raise ValueError(name)
            files.append(dict(path=path.relative_to(ROOT).as_posix(),sha256=check,size=f.size))
            print(repo,name,f.size,flush=True)
        rows.append(dict(repo=repo,revision=rev,license=license_id,files=files))
    out=HERE/"encoder_assets.json"
    if out.exists():
        if load(out)!=rows:
            raise ValueError("different retrieval assets")
    else:
        save(out,rows)


if __name__=="__main__":
    fetch()
