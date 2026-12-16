"""Verify finder anchors against each original stream and add browser playback without changing search."""
import argparse
from collections import defaultdict, Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
FINDER = HERE.parent
EXP = FINDER.parent
ROOT = EXP.parents[1]
OUT = FINDER/".local"
sys.path.insert(0, str(EXP/"nested_lookup/inspect/preview"))
import preview as pv
from preview import av, Image, require, sha


def pack(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, allow_nan=False,
                      separators=(",",":")).encode("utf8")


def digest(buf):
    return hashlib.sha256(buf).hexdigest()


def save_or_check(path, buf, save):
    if save and not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(buf)
    require(path.read_bytes() == buf, "output drift "+str(path))


def catalog():
    manifest = json.loads((FINDER/"receipt.json").read_bytes())
    require(all(sha(OUT/k)==v for k,v in manifest["files"].items()), "check original finder files")
    rows = json.loads((OUT/"catalog.json").read_bytes())
    require(len(rows)==3349, "wrong catalog")
    return rows


def collect(rows):
    groups, owners, counts = defaultdict(dict), {}, Counter()
    for item in rows:
        for role, r in (("direct",item),("parent",item.get("lead"))):
            if not r or not r.get("video"):
                continue
            frame = r["frame"]
            num = int(frame.rsplit(":",1)[1])
            path = r["video"]
            require(owners.setdefault(frame,path)==path, "frame linked to two streams")
            values = {k:r[k] for k in ("video","video_sha256","frame","path","sha256","t","play_ms")}
            require(groups[path].setdefault(num,values)==values, "two records for one frame")
            counts[role,frame] += 1
    return groups, counts


def timing(stamp, begin, end):
    require(0 <= begin < end and abs(Fraction(str(stamp))-begin) <= Fraction(1,2), "timestamp drift")
    # All values in ms. A point inside the interval avoids rounding to the previous picture.
    seek = round(float((begin+end)/2),3)
    require(begin < Fraction(str(seek)) < end, "unsafe seek target")
    return dict(start_ms=round(float(begin),6), end_ms=round(float(end),6),
                original_early=Fraction(str(stamp))<begin, seek_ms=seek)


def clip(rows, file, counts, save):
    vpath = (ROOT/file).resolve()
    require(vpath.is_relative_to(ROOT) and {sha(vpath)}=={x["video_sha256"] for x in rows.values()},
            "changed source "+file)
    legacy = vpath.suffix.lower()==".avi"
    start = min(rows)-45
    limit = max(rows)+(45 if legacy else 1)
    if legacy:
        require(len(rows)==1 and start>=0, "unexpected AVI target")
    excerpt = []
    anchors, end_times = {}, {}
    with av.open(str(vpath)) as movie:
        stream, = movie.streams.video
        stream.codec_context.thread_count = 1
        require(stream.start_time==0, "nonzero origin")
        if legacy:
            require(stream.average_rate==30 and stream.codec_context.name=="mpeg4","different AVI")
        else:
            require(stream.codec_context.name=="h264","unhandled codec")
        for num, frame in enumerate(movie.decode(video=0)):
            require(frame.pts is not None and not frame.rotation, "missing PTS or unexpected rotation")
            now = frame.pts*frame.time_base*1000
            if num-1 in anchors:
                end_times[num-1] = now
            if legacy and start<=num<limit:
                require(now==Fraction(1000*num,30),"wrong rate")
                excerpt.append((num,round(now),frame))
            if num in rows:
                r = rows[num]
                img = (ROOT/r["path"]).resolve()
                require(img.is_relative_to(ROOT) and sha(img)==r["sha256"], "changed ground image")
                rgb = frame.to_image().tobytes()
                with Image.open(img) as im:
                    require(im.size==(frame.width,frame.height) and im.mode=="RGB" and rgb==im.tobytes(),
                            "image differs "+r["frame"])
                anchors[num] = dict(**r, number=num, pts=frame.pts, base=str(frame.time_base),
                    rgb=digest(rgb), direct=counts["direct",r["frame"]], parent=counts["parent",r["frame"]])
                if frame.duration and frame.duration>0:
                    end_times[num] = (frame.pts+frame.duration)*frame.time_base*1000
            if num>=limit:
                break
        require(anchors.keys()==rows.keys()==end_times.keys(),"unresolved anchor "+file)
        for num, a in anchors.items():
            begin = a["pts"]*Fraction(a["base"])*1000
            a.update(timing(a["play_ms"],begin,end_times[num]))
        if legacy:
            target, = rows
            require(len(excerpt)==90 and excerpt[45][0]==target, "incomplete three-second excerpt")
            first = excerpt[0][1]
            durations = {ms-first:round(Fraction((i+1)*1000,30))-ms for i,ms,_ in excerpt}
            movie_bytes = pv.encode(excerpt,durations,stream.average_rate)
            proof = pv.audit(movie_bytes,excerpt,45,durations)
            short = OUT/"video"/(vpath.stem+".mp4")
            save_or_check(short,movie_bytes,save)
            center = excerpt[45][1]-first
            anchors[target].update(preview=short.relative_to(OUT).as_posix(), preview_sha256=digest(movie_bytes),
                preview_start_number=start, preview_frames=len(excerpt), preview_anchor=center,
                preview_seek_ms=center+durations[center]/2, preview_proof=proof)
    return [anchors[n] for n in sorted(anchors)]

def page(anchors):
    body = (OUT/"index.html").read_text(encoding="utf8")
    records = {a["frame"]:{k:a[k] for k in ("seek_ms","preview","preview_seek_ms") if k in a}
               for a in anchors}
    helpers = """
const anchorMap=MAP_DATA;
function movieLink(parent,r,lead=false){
  const a=anchorMap[r.frame];
  const url=source(r.video)+"#t="+(a.seek_ms/1000).toFixed(6);
  if(a.preview){
    link(parent,"該当コマの前後3秒",a.preview+"#t="+(a.preview_seek_ms/1000).toFixed(6));
    link(parent,"原本（AVI）",url);
  } else {
    link(parent,lead?"親を見た映像":"映像の該当時刻",url);
  }
}
""".replace("MAP_DATA",pack(records).decode().replace("<","\\u003c"))
    replacements = [
        ("function draw(r){",helpers+"function draw(r){"),
        ('if(r.video)link(refs,"映像の該当時刻",source(r.video)+"#t="+(r.play_ms/1000).toFixed(6));',
         'if(r.video)movieLink(refs,r);'),
        ('link(lead,"親を見た画像",source(r.lead.path));',
         'link(lead,"親を見た画像",source(r.lead.path));make("span",{textContent:"　"},lead);movieLink(lead,r.lead,true);'),
        ("<footer>","<footer><p>「該当コマの前後3秒」は元のAVIから切り出し、音声なしで再圧縮した確認用の映像です。"
          "リンクは該当コマから再生します。正確な静止画は元画像で確認できます。</p>"),
        ('<a href="../../MATERIALS.md">','<a href="../../still_storage/search/inspect/index.html">収納写真24枚の比較</a>　'
          '<a href="../../MATERIALS.md">')]
    for key, revised in replacements:
        require(body.count(key)==1,"finder template changed")
        body = body.replace(key,revised)
    return body.encode("utf8")


def run(save):
    rows = catalog()
    groups, counts = collect(rows)
    records = []
    for path, frames in sorted(groups.items()):
        records.extend(clip(frames,path,counts,save))
    require(len(records)==109 and len(groups)==23 and sum(counts.values())==1338, "incomplete recordings")
    table = b"".join(pack(r)+b"\n" for r in records)
    markup = page(records)
    info = dict(catalog=sha(OUT/"catalog.json"), original=sha(OUT/"index.html"), av=av.__version__,
        inputs={p.relative_to(EXP).as_posix():sha(p) for p in (Path(__file__),Path(pv.__file__))},
        sources=len(groups), anchors=len(records), links=sum(counts.values()), direct=sum(r["direct"] for r in records),
        parent=sum(r["parent"] for r in records), early=sum(r["original_early"] for r in records),
        previews=sum("preview" in r for r in records), files={"anchors.jsonl":digest(table),"play.html":digest(markup)})
    save_or_check(HERE/"anchors.jsonl", table, save)
    save_or_check(OUT/"play.html", markup, save)
    save_or_check(HERE/"proof.json", pack(info)+b"\n", save)
    print({k:v for k,v in info.items() if type(v)==int}, digest(markup))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    run(cli.parse_args().save)
