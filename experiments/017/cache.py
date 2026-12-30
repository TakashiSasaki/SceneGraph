"""Write only the four verified model/projector files into private temporary storage."""


def cached_inputs(root,source,out):
    expected=assets(root)
    require(load_json(source/"verified-assets.json")==expected,"wrong model inventory")
    needed=sum(row["size"] for key,row in expected.items() if key.endswith(".gguf"))
    free=shutil.disk_usage(root).free
    meta=out["cache"]=dict(required=needed,free_before=free,files={})
    print("SCRATCH",free,"need",needed,flush=True)
    require(free>=needed+2*1024**3,"insufficient temporary space")
    pins={}
    for key,row in expected.items():
        p=source/key
        require(p.is_file() and p.stat().st_size==row["size"],"size "+key)
        copy=key.endswith(".gguf")
        if not key.startswith("runtime/"):
            path=root/".local/weights"/key
            path.parent.mkdir(parents=True,exist_ok=True)
        if copy:
            t=time.perf_counter()
            h=hashlib.sha256()
            with p.open("rb") as src,path.open("xb") as dst:
                while data:=src.read(4*1024**2):
                    h.update(data)
                    dst.write(data)
            elapsed=time.perf_counter()-t
            require(h.hexdigest()==row["sha256"] and path.stat().st_size==row["size"] and
                    not path.is_symlink() and file_hash(path)==row["sha256"],"copy mismatch "+key)
            meta["files"][key]=dict(bytes=row["size"],copy_s=elapsed,
                                    recheck_s=time.perf_counter()-t-elapsed)
        else:
            require(file_hash(p)==row["sha256"],"file mismatch "+key)
            if not key.startswith("runtime/"):
                path.symlink_to(p)
        pins[key]=row["sha256"]
    require(len(meta["files"])==4 and needed==9301006176,"model set")
    meta["free_after"]=shutil.disk_usage(root).free
    print("VERIFIED temporary model copies",len(meta["files"]),flush=True)
    return pins
