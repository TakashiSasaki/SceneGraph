"""Stage source-verified artifacts once on CPU. Private outputs used only as Kaggle inputs."""
PATTERNS=ASSET_PATTERNS


def task(root,target,report):
    report["device"]="cpu"
    items=assets(root)
    from restore import fetch
    before=shutil.disk_usage(target).free
    report["disk_before"]=before
    dest=target/"scenegraph-017"
    need=sum(i["size"] for i in items.values())
    require(before>need,"insufficient space for staged files")
    times={}
    def one(k):
        a=items[k]
        start=time.perf_counter()
        path=fetch(a["url"],dest/k,a["size"],a["sha256"])
        times[k]=time.perf_counter()-start
        print("ASSET",k,path.stat().st_size,round(times[k],2),flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        futures=[pool.submit(one,k) for k in sorted(items,key=lambda k:-items[k]["size"])]
        for f in futures:
            f.result()
    out=report["outputs"]
    out.update(count=len(items),bytes=need,times=times,
               manifest_sha256=save(dest/"verified-assets.json",items))
    server,env=unpack(dest,root.parent)
    probe=subprocess.run([str(server),"--version"],env={**os.environ,**env},
                         capture_output=True,text=True,timeout=45)
    out.update(version=(probe.stdout+probe.stderr)[-1600:],version_exit=probe.returncode,
               binary_sha256=file_hash(server))
    print("PROBE",probe.returncode,out["version"],flush=True)
    require(probe.returncode==0 and "13056" in out["version"],"Linux server version")
