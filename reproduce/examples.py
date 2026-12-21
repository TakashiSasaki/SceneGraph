"""Rebuild two CPU diagnostics from stored arrays and HTTP bodies, without loading a model."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json

import numpy as np
from scipy.special import expit

from cpu_probe import EX, compare, d, digest, g, identify, read, stream_rows, v
from restore import require, sha

EXAMPLES = Path(__file__).resolve().with_name("examples")


def proposals(folder,sample):
    records = []
    for i,query in enumerate(d.QUERIES):
        path = folder/"D"/f"{i}.npz"
        record = read(path.with_suffix(".json"))
        require(sha(path)==record["raw_sha256"] and record["query"]==query,"array identity")
        with np.load(path,allow_pickle=False) as data:
            require(str(data["image_sha256"])==record["image_sha256"]==sample["sha256"]
                    and str(data["query"])==query, "different detector input")
            scores = expit(data["logits"].max(axis=-1))
            size = data["image_size_wh"]
            require(size.tolist()==[record["width"],record["height"]],"image size")
            indices = np.flatnonzero(scores>record["min_box_threshold"])
            require([r["index"] for r in record["rows"]]==indices.tolist(),"proposal indices")
            for row in record["rows"]:
                k = row["index"]
                center = data["pred_boxes"][k]
                left = center[:2]-center[2:]/2
                right = center[:2]+center[2:]/2
                np.testing.assert_allclose(np.concatenate([left*size,right*size]),row["xyxy"],
                                           rtol=1e-6,atol=2e-4)
                np.testing.assert_allclose(scores[k],row["score"],rtol=1e-6)
        records.append(record)
    result = d.baseline(records)
    require(result==read(folder/"D/D00.json"),"D00 differs")
    return identify("D",result["nodes"])


def decode(directory,temp,model,spec,frame,stage):
    require(read(directory/"request.json")==spec, "different prompt or image")
    result = read(directory/"result.json")
    body = (directory/"response.bin").read_bytes()

    def replay(url, data, **options):
        require(digest(data)==result["payload_sha256"],"different wire payload")
        return SimpleNamespace(content=body,status_code=200,ok=True,json=lambda:json.loads(body))

    local = SimpleNamespace(m=model,url="offline:",folder=Path(result["server"]),
                            client=SimpleNamespace(post=replay))
    actual = v.Server.call(local,temp,spec,frame,stage)
    require({**actual,"seconds":result["seconds"]}==result,"different response")
    return actual


def check(key):
    folder = EXAMPLES/key
    sample = next(r for r in stream_rows(EX/"003/images.jsonl") if r["id"]==key)
    raw = (EX/"003"/sample["path"]).read_bytes()
    config = read(folder/"run.json")
    require(config["image"]==sample and config["device"]=="cpu" and
            digest(raw)==sample["sha256"], "image mismatch")
    found = {"D":proposals(folder,sample)}
    with TemporaryDirectory() as root:
        tmp = Path(root)
        for model in ("Q","G"):
            prompt,schema = v.detection(model,True)
            output = decode(folder/model/"joint",tmp,model,v.request(model,prompt,raw,schema),raw,"joint")
            nodes = identify("J"+model,output["nodes"])
            meta = {"display":{x["id"]:x["uid"] for x in nodes}}
            found[model] = dict(nodes=nodes,**g.decode(output,meta))
            spec,frame,meta = g.make_request(model,key,raw,found["D"],"F")
            reply = decode(folder/model/"D-F",tmp,model,spec,frame,"F")
            found["D-"+model] = dict(nodes=found["D"],**g.decode(reply,meta))
        require(found==read(folder/"predictions.json"),"changed graph")
        compare(tmp,sample,found)
        require(read(tmp/"comparison.json")==read(folder/"comparison.json"),"changed comparison")
    print(key,"matched 10 detector arrays, 4 replies, graphs and scores")


if __name__=="__main__":
    for image in ["1d8e4b82ae2b7cf6","86463a5a7dcb1a69"]:
        check(image)
