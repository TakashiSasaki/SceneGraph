"""Restore the Kaggle job's registered files on a dedicated Colab VM."""
import base64

def dependencies(root, marker):
    """Install only version differences, in an isolated path. Record wheel digests."""
    wheelhouse=root.parent/"wheels"
    wheelhouse.mkdir()
    versions=SPEC["packages"]
    wanted=[]
    for name,v in versions.items():
        try:
            if importlib.metadata.version(name)==v:continue
        except importlib.metadata.PackageNotFoundError:
            pass
        wanted.append(name+"=="+v)
    print("ENV_TARGET",wanted,flush=True)
    def grab(pkgs,index=None):
        args=[sys.executable,"-m","pip","download","--disable-pip-version-check","--no-deps",
              "--only-binary=:all:","--dest",wheelhouse]
        if index:args+=["--index-url",index]
        cmd(args+pkgs,root,timeout=540)
    grab(["av==19.1.0"]+[p for p in wanted if not p.startswith("torch==")])
    for pkg in wanted:
        if pkg.startswith("torch=="):grab([pkg],"https://download.pytorch.org/whl/cu130")
    wheel,=wheelhouse.glob("av-*.whl")
    require(file_hash(wheel)==AV_SHA,"decoder version")
    shutil.copyfile(wheel,marker/wheel.name)
    return {p.name:file_hash(p) for p in sorted(wheelhouse.glob("*.whl"))}


def fetch_media(root,marker):
    exp=root/"experiments/016"
    dataset=SPEC["dataset"]
    names=["016-requery-media","k2-videos-"+dataset]
    cache=root/".local/evidence"
    clips=load_json(exp/(dataset+"_sources.json"))["clips"]
    wanted={(exp/c["path"]).resolve().relative_to(root).as_posix():c for c in clips}
    cmd([sys.executable,"-S","-B","reproduce/restore.py","--cache",cache,"--download-only",*names],
        root,timeout=900)
    for name in names:
        with zipfile.ZipFile(cache/(name+".zip")) as z:
            for fname,h,n in json.loads(z.read("index.json")):
                if fname not in wanted:continue
                c=wanted[fname]
                require((c["sha256"],c["bytes"])==(h,n),"video metadata")
                raw=z.read("sha256/"+h)
                require(len(raw)==n and digest(raw)==h,"video content")
                with (marker/Path(fname).name).open("xb") as fp:fp.write(raw)
    print("MEDIA",dataset,len(clips),flush=True)


def restore_work(root,target,report):
    """Same hashes for all videos, decoder wheel, prior result, models and executable."""
    from importlib.metadata import version
    base=root.parent/"input"
    base.mkdir()
    packages=assets(root)
    from restore import fetch
    out=report["outputs"]
    need=sum(i["size"] for i in packages.values())
    require(shutil.disk_usage(target).free>need+8*1024**3,"free space")
    payload=base64.b64decode(SPEC["prior_b64"],validate=True)
    parent=json.loads(payload)
    rid=parent["run_id"]
    require(parent["success"] and digest(payload)==SPEC["resume"][rid],"predecessor")
    (base/"result.json").write_bytes(payload)
    prior,=[j for j in parent["outputs"]["staged"] if j["number"]==SPEC["jobs"][0]]
    arc=prior["archive"]
    require(Path(arc["name"]).name==arc["name"] and arc["name"].endswith(".zip"),"name")
    url="https://github.com/TakashiSasaki/SceneGraph/releases/download/evidence-"+rid[2:]+"/"+arc["name"]
    fetch(url,base/arc["name"],arc["bytes"],arc["sha256"])
    print("RESUME",rid,prior["number"],prior["records"]//2,flush=True)
    def one(k):
        a=packages[k]
        start=time.monotonic()
        fetch(a["url"],base/k,a["size"],a["sha256"])
        print("ASSET",k,a["size"],round(time.monotonic()-start,2),flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        deps=pool.submit(dependencies,root,base)
        videos=pool.submit(fetch_media,root,base)
        build=pool.submit(codec,root.parent,out)
        files=[pool.submit(one,k) for k in sorted(packages,key=lambda k:-packages[k]["size"])]
        out["wheels"]=deps.result()
        videos.result()
        compiled=Path(build.result())
        for f in files:f.result()
    require(save(base/"verified-assets.json",packages)==SPEC["assets_sha256"],"assets index")
    old=SPEC["media_index"]
    require(save(base/("verified-"+SPEC["dataset"]+".json"),old)==SPEC["media_sha256"],"reference index")
    for name,h in old["files"].items():
        if name!="libz.so.1":
            require(Path(name).name==name and file_hash(base/name)==h,"media or wheel changed")
    shutil.copyfile(compiled,base/"libz.so.1")
    out["source_libz_sha256"]=old["files"]["libz.so.1"]
    out["different_build"]=file_hash(compiled)!=old["files"]["libz.so.1"]
    print("COLAB_INPUTS",len(packages),out["different_build"],flush=True)
    return base


def install_and_check(root,wheel,report):
    extra=av_install(root,wheel)
    packages=sorted(p for p in (root.parent/"wheels").glob("*.whl") if p.name!=wheel.name)
    if packages:
        cmd([sys.executable,"-m","pip","install","--disable-pip-version-check","--no-index","--no-deps",
             "--target",extra,*packages],root,timeout=420)
    lib=root.parent/"input/libz.so.1"
    code=("import json, av, numpy, requests, PIL, zlib; from importlib.metadata import version; "
          "print(json.dumps({k:version(k) for k in "+repr(list(SPEC["packages"]))+"}))")
    env=decoder_env(lib,extra)
    installed=json.loads(subprocess.check_output([sys.executable,"-B","-c",code],cwd=root,env=env,timeout=90))
    require(installed==SPEC["packages"],"installed runtime differs")
    report["outputs"]["installed"]=installed
    print("ENV_CHECK",installed,flush=True)
    return extra


def launch():
    target=Path("/content")/SPEC["run_id"]
    target.mkdir()
    with tempfile.TemporaryDirectory(prefix="sg021-") as d:
        run(Path(d),target)
