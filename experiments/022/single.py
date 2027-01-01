"""Colab input staging. Joined to the versioned 017 worker by make_speed.py."""


def download(root,report):
    start=time.perf_counter()
    base=root.parent/"input"
    base.mkdir()
    files=assets(root)
    from restore import fetch
    require(shutil.disk_usage(root).free>sum(x["size"] for x in files.values())+8*1024**3,"free space")
    def one(key):
        item=files[key]
        fetch(item["url"],base/key,item["size"],item["sha256"])
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(one,sorted(files,key=lambda x:-files[x]["size"])))
    marker=base/"verified-assets.json"
    require(save(marker,files)==SPEC["assets_sha256"],"asset list")
    report["outputs"]["download_s"]=time.perf_counter()-start
    print("INPUTS",len(files),round(report["outputs"]["download_s"],2),flush=True)
    return marker


def full_requests(root,read):
    """The 16 entire-image dev8 requests. Keep all, independent of the observed text."""
    jobs={}
    for line in read("attempts.jsonl").splitlines():
        ev=json.loads(line)
        if ev["event"]!="end" or not ev["task_id"].startswith(("Q/joint/","G/joint/")):
            continue
        m,_,image=ev["task_id"].split("/")
        require(ev["run_id"]=="dev8-v1" and (image,m) not in jobs and image in IMAGES,"direct identity")
        src=ev["log_ref"]+"/"
        spec=json.loads(read(src+"input.json"))
        raw=(root/"experiments/003/images"/(image+".jpg")).read_bytes()
        require(digest(raw)==spec["image_sha256"] and spec["model"]==m and
                not spec["settings"]["cache_prompt"],"direct input bytes")
        row=dict(image=image,task=ev["task_id"],model=m,attempt=ev["attempt_id"],
                 payload=json.loads(read(src+"output.json"))["result"]["payload_sha256"])
        jobs[image,m]=(row,spec,raw)
    require(len(jobs)==16,"direct coverage")
    return [jobs[image,m] for i,image in enumerate(IMAGES) for m in ("GQ" if (i//2)%2 else "QG")]


def full_measure(work,target,servers,jobs,out):
    trace=[]
    start=time.perf_counter()
    try:
        for row,spec,raw in jobs:
            folder=work/("direct-"+row["attempt"])
            folder.mkdir()
            begin=time.perf_counter()-start
            reply=servers[row["model"]].call(folder,spec,raw,"joint")
            end=time.perf_counter()-start
            data=(folder/"response.bin").read_bytes()
            require(reply["payload_sha256"]==row["payload"] and reply["response_sha256"]==digest(data),
                    "direct request changed")
            trace.append(dict(row,begin_s=begin,end_s=end,http_s=reply["seconds"],response=digest(data),
                              outcome=reply.get("_outcome","ok"),finish=reply.get("finish_reason"),
                              usage=reply.get("usage"),raw=base64.b64encode(data).decode("ascii")))
            print("DIRECT",len(trace),row["model"],round(reply["seconds"],3),trace[-1]["outcome"],flush=True)
    finally:
        out["direct_seconds"]=time.perf_counter()-start
        out["direct_sha256"]=save(target/"direct.json",trace)
        out["direct_count"]=len(trace)
    require(len(trace)==16,"direct count")


if __name__=="__main__":
    target=Path("/content")/SPEC["run_id"]
    target.mkdir()
    with tempfile.TemporaryDirectory(prefix="sg022-") as d:
        run(Path(d),target)
