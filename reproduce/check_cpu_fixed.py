"""Use archived responses to test all frozen relationship calls without starting a model."""
from types import SimpleNamespace
from unittest.mock import patch
from contextlib import contextmanager
from pathlib import Path
import collections
import json
import tempfile
from restore import require
import cpu_fixed as f
from cpu_still import v


def main():
    _,_,cases=f.frozen()
    samples=collections.defaultdict(collections.deque)
    for c in cases.values():
        samples[c["model"],c["result"]["payload_sha256"]].append((c["base"]/"response.bin").read_bytes())
    original=v.Server
    calls=[]
    @contextmanager
    def archived(model,folder,threads):
        calls.append(model)
        obj=original(model,folder)
        obj.url="http://127.0.0.1:0"
        def post(url, data, **kwargs):
            blob=samples[model,f.log.digest(data)].popleft()
            return SimpleNamespace(ok=True,status_code=200,content=blob,json=lambda:json.loads(blob))
        obj.client.post=post
        try:yield obj
        finally:obj.client.close()
    with tempfile.TemporaryDirectory() as tmp, patch.object(f,"setup",lambda *a,**kw: None),patch.object(f,"server",archived):
        base=Path(tmp).resolve()
        opts=SimpleNamespace(verify=False,prepare_only=False,threads=4)
        f.run(base,opts)
        require(not any(samples.values()) and calls==["G","Q"],"wrong number of requests or server starts")
        out=f.log.read(base/"comparison.json")
        bad=[x['task_id'] for x in out['rows'] if not(x['same_text'] and x['same_edges'])]
        print(len(bad),"different",bad[:3],flush=True)
        require(len(out["rows"])==966 and not bad,"different generated text or normalized edges")
        opts.verify=True
        f.run(base,opts)
        require(calls==["G","Q"],"unexpected server start")
        from compare_fixed import reconstruct
        graphs=reconstruct(base)
        require(all(x["gpu"]==x["fixed"] for x in graphs["conditions"].values()),"graph control")
        print("archive control matched",len(cases),"requests and edge sets, 36 graphs",graphs["counts"])


if __name__=="__main__":
    main()
