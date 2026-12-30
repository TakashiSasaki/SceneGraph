"""Exact file set, including the Linux build corresponding to the Windows version."""
import concurrent.futures
import shutil
import tarfile

RUNTIME = {
    "llama-b13056-bin-ubuntu-cuda-12.8-x64.tar.gz":
        (230488143,"aded859cd02d2a5d3f3b55373087c2176ba2ae7ec9c2a6dec35d23d64943cd51"),
    "cudart-llama-b13056-bin-ubuntu-cuda-12.8-x64.tar.gz":
        (594379654,"9288e401a94b025bf1d4e3b7deb97d64b0f3c4d142fd5f9068511c77e44bff6a")
}
ASSET_PATTERNS = [
    "/reproduce/models.py","/reproduce/restore.py","/reproduce/evidence_layout.py",
    "/experiments/001/results/*/model.json","/experiments/013/model.json",
    "/experiments/analysis/model-files.tsv"]


def assets(root):
    sys.path.insert(0,str(root/"reproduce"))
    import models
    rows={}
    for k,p,r in models.models():
        if k in ("D","Q","G"):
            key=p.relative_to(models.WEIGHTS).as_posix()
            require(r['url'].startswith("https://huggingface.co/"),key)
            rows[key]=dict(size=r["bytes"],sha256=r["sha256"],url=r["url"])
    with (root/"experiments/analysis/model-files.tsv").open(encoding="utf-8-sig") as f:
        known={r["key"]:r["sha256"] for r in csv.DictReader(f,delimiter="\t")
               if r["model"] in {"Qwen3-VL 4B","Gemma 4 E4B","Grounding DINO Tiny"}}
    require(len(rows)==12 and {k:r["sha256"] for k,r in rows.items()}==known,"model pins")
    for name,(n,h) in RUNTIME.items():
        rows["runtime/"+name]=dict(size=n,sha256=h,
            url="https://github.com/ggml-org/llama.cpp/releases/download/b13056/"+name)
    return rows


def unpack(base,work):
    folder=work/"runtime"
    folder.mkdir()
    for name in RUNTIME:
        with tarfile.open(base/"runtime"/name,"r:gz") as archive:
            archive.extractall(folder,filter="data")
    server,=folder.rglob("llama-server")
    server.chmod(0o755)
    dirs=sorted({str(p.parent) for p in folder.rglob("*.so*")})
    env={"LD_LIBRARY_PATH":os.pathsep.join(dirs+[os.environ.get("LD_LIBRARY_PATH","")])}
    env["LC_ALL"]="C"
    return server,env
