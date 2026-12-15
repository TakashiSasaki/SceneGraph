"""Decode every sample again, checking timestamps, frame pixels and cached preview bytes."""
from io import BytesIO
from hashlib import sha256
from probe_video_index import SOURCE,chunks,p
from probe_video_rank import images
from protocol import require,load,digest,create


def build():
    path=p.run_folder("video-index-v1")
    frames,_=images(path)
    root=path/"thumbnails"
    root.mkdir(exist_ok=True)
    output={}
    refs={c["clip_id"]:c for c in load(SOURCE/"verification.json")["videos"]}
    for clip in load(SOURCE/"sources.json")["clips"]:
        cid=clip["clip_id"]
        for batch in chunks(clip,refs[cid]):
            for row,im in batch:
                idx=len(output)
                require(frames[idx]==row,"index mismatch")
                im.thumbnail((480,320))
                f=root/(str(idx)+".jpg")
                buf=BytesIO()
                im.save(buf,"JPEG",quality=86,subsampling=0)
                data=buf.getvalue()
                if not f.exists():
                    with f.open("xb") as dest:
                        dest.write(data)
                output[f.name]=sha256(data).hexdigest()
                require(digest(f)==output[f.name],"invalid thumbnail")
        print(cid,len(output),flush=True)
    require(len(frames)==len(output),"missing frames")
    seal=dict(index=digest(path/"complete.json"),files=output)
    if (root/"done.json").exists():
        require(load(root/"done.json")==seal,"existing seal mismatch")
    else:
        create(root/"done.json",seal)


if __name__=="__main__":
    build()
