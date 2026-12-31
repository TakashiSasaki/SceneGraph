"""Reuse a preceding run's immutable files on the same dedicated VM. No session secrets."""

def restore_cached(root,target,report):
    cache=Path("/content/sg021-assets")
    base=root.parent/"input"
    base.mkdir()
    packages=assets(root)
    from restore import fetch
    out=report["outputs"]
    payload=base64.b64decode(SPEC["prior_b64"],validate=True)
    parent=json.loads(payload)
    rid=parent["run_id"]
    require(parent["success"] and digest(payload)==SPEC["resume"][rid],"predecessor")
    (base/"result.json").write_bytes(payload)
    prior,=[j for j in parent["outputs"]["staged"] if j["number"]==SPEC["jobs"][0]]
    arc=prior["archive"]
    require(Path(arc["name"]).name==arc["name"] and arc["name"].endswith(".zip"),"archive")
    def link(p,dest,expected=None):
        require(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(Path("/content")),
                "unknown cached file "+p.name)
        if expected:require(file_hash(p)==expected,"changed cached file "+p.name)
        dest.parent.mkdir(exist_ok=True,parents=True)
        if p.stat().st_dev==dest.parent.stat().st_dev:os.link(p,dest)
        else:shutil.copyfile(p,dest)
    latest=Path("/content")/rid/arc["name"]
    if latest.exists():
        link(latest,base/arc["name"],arc["sha256"])
    else:
        url="https://github.com/TakashiSasaki/SceneGraph/releases/download/evidence-"+rid[2:]+"/"+arc["name"]
        fetch(url,base/arc["name"],arc["bytes"],arc["sha256"])
    print("RESUME",rid,prior["number"],prior["records"]//2,flush=True)
    # bind_inputs checks all 14 hashes before the server starts.
    for k in packages:link(cache/"input"/k,base/k)
    require(save(base/"verified-assets.json",packages)==SPEC["assets_sha256"],"assets index")
    frozen=SPEC["reuse"]
    wheels=root.parent/"wheels"
    for name,h in frozen["wheels"].items():
        require(name==Path(name).name and name.endswith(".whl"),"unexpected wheel")
        link(cache/"wheels"/name,wheels/name,h)
    out["wheels"]=frozen["wheels"]
    out["zlib_ng"]=frozen["zlib_ng"]
    out["reused_from"]=frozen["from"]
    old=SPEC["media_index"]
    require(save(base/("verified-"+SPEC["dataset"]+".json"),old)==SPEC["media_sha256"],"media index")
    if frozen["dataset"]!=SPEC["dataset"]:
        fetch_media(root,base)
    for name,h in old["files"].items():
        require(name==Path(name).name,"unexpected filename")
        if name=="libz.so.1":h=out["zlib_ng"]["library_sha256"]
        if (base/name).exists():
            require(file_hash(base/name)==h,"changed video")
        else:
            link(cache/"input"/name,base/name,h)
    out["source_libz_sha256"]=old["files"]["libz.so.1"]
    out["different_build"]=out["zlib_ng"]["library_sha256"]!=out["source_libz_sha256"]
    print("CACHED_INPUTS",len(packages),len(frozen["wheels"]),out["reused_from"],flush=True)
    return base
