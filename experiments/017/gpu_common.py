"""Run the 36 registered core conditions on dev8. Original prompts and scoring only."""
import contextlib
import gc
import re
import shlex
import signal
import zipfile

IMAGES = ("154bf3c92a7c6d27","ec724ef6386c46fd","a9e4e1c802bcaee5","30bb036c85129c7d",
          "0be6fd5c4b8b2f0c","44c70f423305ccde","9d7b2b69e8859bc9","1d7929b66a611ea8")
PATTERNS = ASSET_PATTERNS+[
    "/experiments/003/config.json","/experiments/014/preflight.json",
    "/experiments/015/*.py","/experiments/015/*.md","/experiments/015/conditions.tsv",
    "/experiments/015/dataset/dev8.jsonl","/experiments/015/dataset/dev40.jsonl",
    "/experiments/015/dataset/evaluation/dev40-annotations.jsonl",
    "/experiments/015/measurements/dev8-v1.json",
]+["/experiments/003/images/"+k+".jpg" for k in IMAGES]


def load_json(p):
    return json.loads(p.read_bytes())


def bind_inputs(root,source):
    expected=assets(root)
    require(load_json(source/"verified-assets.json")==expected,"wrong model inventory")
    pins={}
    for key,row in expected.items():
        p=source/key
        require(p.is_file() and p.stat().st_size==row["size"] and file_hash(p)==row["sha256"],"asset mismatch "+key)
        pins[key]=row["sha256"]
        if not key.startswith("runtime/"):
            link=root/".local/weights"/key
            link.parent.mkdir(parents=True,exist_ok=True)
            link.symlink_to(p)
    return pins


def adapt(root,server,pins):
    sys.path.insert(0,str(root/"experiments/015"))
    import run_core as core, vision as v
    v.BINARY=core.BINARY=server
    require([r["id"] for r in core.select("dev8")]==list(IMAGES),"dev8 identity")
    for row in v.WEIGHTS:
        key=next(k for k in pins if k.split("/")[-1]==Path(row["path"].replace("\\","/")).name)
        require(pins[key]==row["expected"],"wrong VLM weight")
        row["path"]=str(root/".local/weights"/key)
    # The original verifier requires a .exe and Windows DLLs. Verify the
    # authenticated Linux archives and resolved weights in this worker instead.
    def check_inputs():
        for row in v.WEIGHTS:
            require(Path(row["path"]).is_file(),"model link")
        require(file_hash(server)==pins["linux/llama-server"],"Linux binary changed")
        return dict(pins)
    core.check_model_files=check_inputs
    return core,v
