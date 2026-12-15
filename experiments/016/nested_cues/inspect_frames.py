"""Export five native-resolution RGB evidence frames from the verified index."""
from cues import v

TIMES = {148000,217000,375000,379000,422000}


def main():
    clip,clock = next((c,key) for c,key in v.sources() if c["clip_id"]=="n02")
    source = {q["number"]:q for q in v.load()[0] if q["clip_id"]=="n02"}
    done = set()
    for batch in v.chunks(clip,clock):
        for f,img in batch:
            if f["t_ms"] not in TIMES:
                continue
            v.require(source[f["number"]]==f,"time, source or RGB changed")
            path = v.EXP/"nested_cues/.local"/(str(f["t_ms"])+".png")
            path.parent.mkdir(exist_ok=True,parents=True)
            if not path.exists():
                img.save(path,"PNG")
            with v.Image.open(path) as saved:
                v.require(saved.mode=="RGB" and saved.size==img.size and
                          v.digest(saved.tobytes())==f["rgb_sha256"],"stored frame differs")
            done.add(f["t_ms"])
            print(f["number"],f["t_ms"],f["rgb_sha256"])
    v.require(done==TIMES,"missing selected frame")


if __name__=="__main__":
    main()
