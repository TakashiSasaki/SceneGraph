"""Single-owner llama.cpp server and vision requests. No evaluation input."""
import base64
from contextlib import contextmanager
import io
import json
import math
import socket
import subprocess
import time
import uuid
from PIL import Image
import requests
from sg_log import HERE, ROOT, read, digest, packed, write, utc

BINARY = ROOT / ".local/runtime/b13056/llama-server.exe"
WEIGHTS = read(HERE.parent/"014/preflight.json")["weights"]
CLASSES = read(HERE.parent/"003/config.json")["classes"]
PREDS = ["on", "holding", "wearing", "riding"]
IDS = [f"n{i}" for i in range(1, 13)]
SETTINGS = dict(temperature=0,seed=20261208,max_tokens=4096,cache_prompt=False,repeat_penalty=1.0)
DESC = ("Describe the visible objects and their relationships in this image in plain English. "
        "Explain who does what to whom. If uncertain, say so. Do not invent details.")


def obj(**props):
    return dict(type="object", properties=props, required=list(props), additionalProperties=False)


def arr(item, cap):
    return dict(type="array", items=item, maxItems=cap)


def enum(values):
    return dict(type="string", enum=values)


def edges(ids, quote=False):
    fields = dict(subject_id=enum(ids), predicate=enum(PREDS), object_id=enum(ids))
    if quote:
        fields["quote"] = dict(type="string")
    return arr(obj(**fields),30)


def detection(m, joint):
    order = "xmin,ymin,xmax,ymax" if m=="Q" else "ymin,xmin,ymax,xmax"
    fields = dict(id=enum(IDS)) if joint else {}
    fields.update(label=enum(CLASSES),bbox=dict(type="array",items={"type":"integer"},minItems=4,maxItems=4))
    schema = dict(nodes=arr(obj(**fields),12))
    prompt = (f"Detect up to 12 distinct visible objects. Labels: {', '.join(CLASSES)}. "
              f"Report each label and bbox as integers [{order}] in 0 to 1000 in original image coordinates. "
              "Do not invent objects. Return JSON with a nodes array, empty if none are visible.")
    if joint:
        prompt += (" Give each object a unique ID n1 to n12. Also return an edges array of all visible "
                   "directed relationships between different existing objects. Predicates: on, holding, "
                   "wearing, riding. Return an empty edges array if none are supported. Do not guess.")
        schema["edges"] = edges(IDS)
    return prompt, obj(**schema)


def normalize(m, data, joint):
    if not isinstance(data.get("nodes"),list) or len(data["nodes"])>12:
        raise ValueError("invalid nodes")
    out = []
    for k,n in enumerate(data["nodes"]):
        ident = n["id"] if joint else IDS[k]
        b = n["bbox"]
        if (ident not in IDS or any(t["id"]==ident for t in out)
                or n["label"] not in CLASSES or len(b)!=4
                or not all(type(x) is int and 0<=x<=1000 for x in b)):
            raise ValueError("invalid id, label or bbox")
        x,y,r,s = b if m=="Q" else [b[1],b[0],b[3],b[2]]
        if x>=r or y>=s:
            raise ValueError("degenerate bbox")
        out.append(dict(id=ident,label=n["label"],bbox=[a/1000 for a in (x,y,r,s)]))
    if joint and not isinstance(data.get("edges"),list):
        raise ValueError("invalid edges")
    return out


def crop(raw,nodes,margin=.05):
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    w,h = im.size
    x,y,r,s = [op(n["bbox"][j] for n in nodes) for j,op in enumerate((min,min,max,max))]
    dx,dy = (r-x)*margin,(s-y)*margin
    a,b,c,d = max(0,math.floor((x-dx)*w)),max(0,math.floor((y-dy)*h)),min(w,math.ceil((r+dx)*w)),min(h,math.ceil((s+dy)*h))
    out = io.BytesIO()
    im.crop((a,b,c,d)).save(out,format="JPEG",quality=95,subsampling=0)
    boxes = [[round((v*size-offset)/length,5) for v,size,offset,length in
              zip(n["bbox"],(w,h,w,h),(a,b,a,b),(c-a,d-b,c-a,d-b))] for n in nodes]
    return out.getvalue(),[a,b,c,d],boxes


def request(m, prompt, raw=None, schema=None, **opts):
    return dict(model=m,prompt=prompt,image_sha256=digest(raw) if raw is not None else None,
                schema=schema,settings={**SETTINGS,**opts})


class Server:
    def __init__(self, m, root):
        self.m = m
        self.folder = root / "servers" / (m+"-"+uuid.uuid4().hex[:12])
        self.folder.mkdir(parents=True)
        self.client = requests.Session()
        self.client.trust_env = False

    @contextmanager
    def running(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port = sock.getsockname()[1]
        self.url = f"http://127.0.0.1:{port}"
        i = 0 if self.m=="Q" else 2
        cmd = [str(BINARY),"-m",WEIGHTS[i]["path"],"--mmproj",WEIGHTS[i+1]["path"],
               "-ngl","99","--reasoning","off","-c","8192","-np","1","--host","127.0.0.1",
               "--port",str(port),"--no-webui"]
        with (self.folder/"server.log").open("xb") as log:
            start = time.monotonic()
            proc = subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,
                                    creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            try:
                write(self.folder/"start.json",dict(cmd=cmd,pid=proc.pid,utc=utc()))
                while time.monotonic()-start < 180:
                    if proc.poll() is not None:
                        raise RuntimeError(f"server exited, see {self.folder}")
                    try:
                        if self.client.get(self.url+"/health",timeout=2).ok:
                            break
                    except requests.RequestException:
                        pass
                    time.sleep(.5)
                else:
                    raise TimeoutError("server not ready")
                props=self.client.get(self.url+"/props",timeout=10).json()
                write(self.folder/"props.json",props)
                if props["default_generation_settings"]["n_ctx"]!=8192 or props["total_slots"]!=1:
                    raise ValueError("slot settings differ")
                write(self.folder/"ready.json",dict(seconds=time.monotonic()-start,utc=utc()))
                yield self
            finally:
                self.client.close()
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=20)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()
                write(self.folder/"stop.json",dict(exit=proc.returncode,utc=utc()))

    def call(self, folder, spec, raw, stage):
        if spec["model"]!=self.m or spec["image_sha256"] != (digest(raw) if raw is not None else None):
            raise ValueError("wrong image/model")
        msg = []
        if raw is not None:
            msg.append({"type":"image_url","image_url":{"url":"data:image/jpeg;base64,"+base64.b64encode(raw).decode()}})
        msg.append({"type":"text","text":spec["prompt"]})
        payload = dict(model="local",messages=[dict(role="user",content=msg)],**spec["settings"])
        if spec["schema"]:
            payload["response_format"]=dict(type="json_schema",json_schema=dict(name="scene",schema=spec["schema"]))
        begin = time.monotonic()
        res = self.client.post(self.url+"/v1/chat/completions",data=packed(payload),
                               headers={"Content-Type":"application/json"},timeout=240)
        seconds = time.monotonic()-begin
        write(folder/"response.bin",res.content)
        obj = dict(server=self.folder.name,http_status=res.status_code,seconds=seconds,
                   payload_sha256=digest(payload),response_sha256=digest(res.content))
        if not res.ok:
            if res.status_code>=500:
                res.raise_for_status()
            return {**obj,"_outcome":"http_error"}
        try:
            v=res.json()
            choice=v["choices"][0]
            content=choice["message"]["content"]
            obj.update(finish_reason=choice["finish_reason"],usage=v.get("usage"),text=content)
            if choice["finish_reason"]!="stop":
                return {**obj,"_outcome":"truncated"}
            if spec["schema"]:
                data=json.loads(content)
                obj["data"]=data
                if stage in ("joint","objects"):
                    obj["nodes"]=normalize(self.m,data,stage=="joint")
                elif stage in ("F","P","text") and not isinstance(data.get("edges"),list):
                    raise ValueError("missing edges")
            elif not content.strip():
                raise ValueError("empty description")
        except (KeyError,ValueError,IndexError,TypeError,AttributeError) as exc:
            return {**obj,"_outcome":"invalid","error":str(exc)}
        return obj
