"""Cross-cohort and different-video duplicate checks. Emit IDs, never labels."""
from collections import Counter
from importlib.util import module_from_spec,spec_from_file_location
import io
import numpy as np
from PIL import Image

from decode import EXP,HERE,OLD,digest,require

RECIPE = EXP/"objects_replica/media/duplicates/audit.py"
PIN = "856c12c6cc9f2d785a9c2a4d58a3d0c19840c50a538aac887270ce960f94619d"
require(digest(RECIPE.read_bytes().replace(b"\r\n",b"\n"))==PIN,"image audit code changed")
spec = spec_from_file_location("photo_duplicates",RECIPE)
method = module_from_spec(spec)
spec.loader.exec_module(method)
require((method.SIZE,method.RATIO,method.DISTANCE,method.DHASH_DISTANCE,method.MAE)==(32,.05,10,12,.05),
        "unexpected photo rule")
LIMIT = (32*32*3*255)//20


def describe(img):
    rgb = img.convert("RGB")
    mono = rgb.convert("L")
    thumb = np.asarray(rgb.resize((32,32),Image.Resampling.LANCZOS),dtype=np.int16)
    # By triangle inequality the sum of blockwise RGB deltas is a lower bound on unpooled L1.
    pooled = thumb.reshape(4,8,4,8,3).sum(axis=(1,3),dtype=np.int32).reshape(-1)
    return dict(thumb=thumb,pooled=pooled,ph=method.phash(mono),dh=method.dhash(mono),
                jpg_rgb=digest(rgb.tobytes()),w=rgb.width,h=rgb.height)


def features(folder,rows):
    result = []
    for r in rows:
        path = folder/r["path"]
        require(r["id"]==f'{r["clip"]}_{r["frame"]:06d}' and
                path.resolve()==folder/".local/frames"/(r["id"]+".jpg"),"invalid image path")
        data = path.read_bytes()
        require(digest(data)==r["sha256"],"JPEG drift "+r["id"])
        with Image.open(io.BytesIO(data)) as im:
            require(im.format=="JPEG" and im.size==(r["width"],r["height"]),"wrong frame shape")
            image = describe(im)
        result.append(dict(id=r["id"],clip=r["clip"],raw_rgb=r["rgb_sha256"],jpeg=r["sha256"],**image))
    return result


def arrays(data):
    signed = ("w","h","clip","raw_rgb","jpeg","jpg_rgb","pooled","thumb")
    result = {k:np.array([x[k] for x in data]) for k in signed}
    return dict(**result,**{k:np.array([x[k] for x in data],dtype=np.uint64) for k in ("ph","dh")})


def match(bank,q):
    same_size = (bank["w"]==q["w"]) & (bank["h"]==q["h"])
    denom = q["w"]*bank["h"]
    ratio = 20*np.abs(bank["w"]*q["h"]-denom)<=denom
    hashes = (np.bitwise_count(bank["ph"]^np.uint64(q["ph"]))<=10) & (
              np.bitwise_count(bank["dh"]^np.uint64(q["dh"]))<=12)
    possible = np.abs(bank["pooled"]-q["pooled"]).sum(axis=1)<=LIMIT
    near = ratio & hashes
    ix = np.flatnonzero(ratio & possible & ~hashes)
    if ix.size:
        delta = np.abs(bank["thumb"][ix]-q["thumb"]).sum(axis=(1,2,3))
        near[ix] |= delta<=LIMIT
    return dict(jpeg=bank["jpeg"]==q["jpeg"],raw_rgb=(bank["raw_rgb"]==q["raw_rgb"]) & same_size,
                jpeg_rgb=(bank["jpg_rgb"]==q["jpg_rgb"]) & same_size,near=near)


def scope(x,y,prior,current,first,second,within=False):
    # With within=True use only different clip pairs and only once per pair.
    counts = Counter(video_pairs=0,mp4=0,video_stream=0,image_pairs=0,jpeg=0,raw_rgb=0,jpeg_rgb=0,near=0)
    hits = set()
    for i,a in enumerate(x):
        for b in (y[i+1:] if within else y):
            counts["video_pairs"] += 1
            same = a["sha256"]==b["sha256"]
            stream = first[a["id"]]==second[b["id"]]
            counts["mp4"] += int(same)
            counts["video_stream"] += int(stream)
            if same or stream:
                hits.add((a["id"],b["id"]))
    bank = arrays(prior)
    positions = np.arange(len(prior))
    for i,q in enumerate(current):
        eligible = (bank["clip"]!=q["clip"]) & (positions<i if within else True)
        counts["image_pairs"] += int(eligible.sum())
        accepted = np.zeros(len(prior),dtype=bool)
        for k,mask in match(bank,q).items():
            counts[k] += int((mask & eligible).sum())
            accepted |= mask
        for j in np.flatnonzero(eligible & accepted):
            hits.add((prior[j]["clip"],q["clip"]))
            counts["candidate_frames"] += 1
    counts.setdefault("candidate_frames",0)
    counts["candidate_clips"] = len(hits)
    return dict(counts),hits


def compare(train,prior,train_payload,videos,items,streams):
    previous = features(OLD,prior)
    current = features(HERE,items)
    cross,between = scope(train,videos,previous,current,train_payload,streams)
    within,other = scope(videos,videos,current,current,streams,streams,True)
    require(cross["image_pairs"]==len(prior)*len(items) and
            cross["video_pairs"]==len(train)*len(videos),"cross pairing drift")
    count = Counter(s["clip"] for s in items)
    require(2*within["image_pairs"]==len(items)**2-sum(k*k for k in count.values()),
            "incorrect within pair count")
    seen,repeats = {},[]
    for s in items:
        k = s["width"],s["height"],s["rgb_sha256"]
        if k in seen:
            repeats.append([s["id"],seen[k]])
        seen[k] = s["id"]
    return (dict(prior_clips=len(train),valid_clips=len(videos),prior_frames=len(prior),valid_frames=len(items),
                 cross=cross,within_valid_different_clips=within,candidate_ids=sorted(between|other),
                 video_payload=dict(train=train_payload,valid=streams),sample_policy="every 15 plus last",
                 rule=dict(reference=PIN,phash_max=10,dhash_max=12,mae_max=.05,aspect_max=.05,
                           thumbnail=32,formula="aspect AND ((pHash AND dHash) OR RGB MAE)"),
                 numpy=np.__version__),repeats)
