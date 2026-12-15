"""Perception Test, frozen 30-frame grid plus last frame. Pure CPU, no inference or writes."""
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
from pathlib import Path
import csv
import gzip
import io
import json
import math

from scipy.optimize import linear_sum_assignment


MEDIA = Path(__file__).resolve().parents[1]/"perception_media"
LABELS = ("book","bag","box","bottle","pen")
RELATIONS = (("book","bag"),("book","box"),("bottle","box"),("pen","box"),("bag","bag"))
ACTIONS = {46:("put","Putting something into something"),
           53:("take","Taking something out of something"),
           38:("pretend","Pretending to put something into something")}
CONDITIONS = ("grouped-30","grouped-20","single-30","single-20")


def require(ok,message):
    if not ok:
        raise ValueError(message)


def grid(n):
    require(type(n) is int and n>0,"invalid frame count")
    return sorted(set(range(0,n,30))|{n-1})


def validate_lengths(clips,times,declared):
    exceptions = {}
    for clip,ref in clips.items():
        public = ref["metadata"]["num_frames"]
        n = len(times[clip])
        if n==public:
            continue
        pairs = [(f,us) for o in ref["object_tracking"]
                 for f,us in zip(o["frame_ids"],o["timestamps"],strict=True)]
        require(all(f in times[clip] for f,_ in pairs),"annotation outside decoded range "+clip)
        # The MP4 sample count is provided by the separate media audit.
        exceptions[clip] = dict(public=public,decoded=n,mp4_samples=n,
                                last_track_frame=max(f for f,_ in pairs),
                                max_track_error_us=max(abs(times[clip][f]-us) for f,us in pairs))
    require(exceptions==declared,"unregistered video length difference")


def official_timeline(refs):
    """Validate the public cohort and actual PTS without using annotated positions for sampling."""
    selection = json.loads((MEDIA/"sampling.json").read_bytes())
    clips = {r["video"]:r for r in refs}
    require(len(refs)==len(clips)==25 and {k:v["family"] for k,v in clips.items()}==selection["selected"],
            "different video cohort")
    raw = "".join(json.dumps(clips[k],ensure_ascii=False,separators=(",",":"),sort_keys=True)+"\n"
                  for k in sorted(clips)).encode()
    require(sha256(raw).hexdigest()==selection["reference"],"different public annotation snapshot")
    stats = json.loads((MEDIA/"reproduction.json").read_bytes())
    videos = json.loads((MEDIA/"fetch_receipt.json").read_bytes())["videos"]
    sources = {r["id"]:r["sha256"] for r in videos}
    require(len(videos)==len(sources) and set(sources)==set(stats["clips"])==set(clips),"source list")
    raw_inputs = (MEDIA/"inputs.jsonl").read_bytes()
    require(sha256(raw_inputs).hexdigest()==stats["inputs"],"changed sample manifest")
    manifest = list(map(json.loads,raw_inputs.splitlines()))
    sampled = {}
    for r in manifest:
        key = r["clip"],r["frame"]
        require(key not in sampled and type(r["detection"]) is bool,"duplicate or invalid input")
        sampled[key] = r
    times = {}
    for clip,rec in sorted(stats["clips"].items()):
        blob = (MEDIA/".local"/"pts"/(clip+".jsonl")).read_bytes()
        require(sha256(blob).hexdigest()==rec["timeline"] and sources[clip]==rec["source"],"timeline hash")
        rows = list(map(json.loads,blob.splitlines()))
        n = rec["frames"]
        require(len(rows)==n,"incomplete decoded timeline "+clip)
        keep = set(grid(n))
        times[clip] = {}
        for f,row in enumerate(rows):
            pts = row["pts"]*Fraction(row["time_base"])
            if f==0:
                first = pts
            time = round(1_000_000*(pts-first))
            require(row["frame"]==f and time==row["t_us"] and (not f or time>times[clip][f-1]),"PTS mismatch")
            times[clip][f] = time
            if "id" in row or f in keep:
                require(sampled.pop((clip,f),None)==dict(row,clip=clip,detection=f in keep)
                        and row.get("id")==f"{clip}_{f:06d}","sample mismatch")
        require(len(keep)==rec["detection"] and times[clip][n-1]==rec["last_us"],"last frame mismatch")
    require(not sampled and stats["detection"]==sum(len(grid(len(v))) for v in times.values()),"extra samples")
    validate_lengths(clips,times,json.loads((MEDIA/"frame_exceptions.json").read_bytes()))
    return times


def check_box(b):
    require(len(b)==4 and all(type(x) in (int,float) and math.isfinite(x) for x in b)
            and 0<=b[0]<b[2]<=1 and 0<=b[1]<b[3]<=1,"invalid normalized xyxy")


def verify_prediction(row):
    status,nodes,edges = row["status"],row["nodes"],row["edges"]
    require(isinstance(status,str) and status not in ("","pending","planned","running"),"unfinished prediction")
    require(isinstance(nodes,list) and isinstance(edges,list) and
            (status=="ok" or not nodes and not edges),"failure leaked candidates")
    ids = set()
    for node in nodes:
        ident = node["id"]
        require(isinstance(ident,str) and ident and ident not in ids and node["label"],"node ID or label")
        check_box(node["bbox"])
        ids.add(ident)
    parents = set()
    for e in edges:
        x,y = e["subject_id"],e["object_id"]
        require(x in ids and y in ids and x!=y and x not in parents and e["predicate"]=="inside"
                and e.get("basis","geometry_only")=="geometry_only","invalid geometry edge")
        parents.add(x)


def index(pred,refs,times):
    clips = {r["video"]:r for r in refs}
    require(len(clips)==len(refs)>0 and clips.keys()==times.keys(),"clip mismatch")
    expected = set()
    for clip,r in clips.items():
        meta = r["metadata"]
        n = len(times[clip])
        require(meta["video_id"]==clip and not meta["is_cup_game"] and meta["split"]=="train"
                and times[clip].keys()==set(range(n)),"metadata or timeline")
        expected.update((c,clip,f) for c in CONDITIONS for f in grid(n))
    lookup = {}
    for r in pred:
        v,f = r["clip"],r["frame"]
        key = r["condition"],v,f
        require(type(f) is int and key in expected and key not in lookup,"foreign or duplicate condition/frame")
        require(r["id"]==f"{v}_{f:06d}" and type(r["t_us"]) is int and r["t_us"]==times[v][f],
                "frame identity or PTS mismatch")
        verify_prediction(r)
        lookup[key] = r
    require(lookup.keys()==expected,"missing condition/frame")
    return lookup,clips


def references(ref):
    objects = ref["object_tracking"]
    labels = {o["id"]:o["label"] for o in objects}
    n = ref["metadata"]["num_frames"]
    require(len(labels)==len(objects),"duplicate track")
    annotations = defaultdict(dict)
    tracks = {}
    for o in objects:
        label,k = o["label"],o["id"]
        if label not in LABELS:
            continue
        frames = o["frame_ids"]
        require(frames and frames==sorted(set(frames)) and all(type(f) is int and 0<=f<n for f in frames),
                "unsorted, duplicate or invalid annotation frame")
        for f,b,us in zip(frames,o["bounding_boxes"],o["timestamps"],strict=True):
            check_box(b)
            annotations[f][k] = dict(track=k,label=label,bbox=b,annotation_us=us)
        tracks[k] = (label,frames)
    events = {}
    for a in ref["action_localisation"]:
        code,parents = a["label_id"],a["parent_objects"]
        if code not in ACTIONS or len(parents)!=2:
            continue
        verb,title = ACTIONS[code]
        require(a["label"]==title,"different action semantics")
        # The public schema permits -1 (unannotated). Require two identifiable participants.
        names = tuple(labels.get(k) for k in parents)
        if names in RELATIONS:
            left,right = parents
        elif names[::-1] in RELATIONS:
            left,right = parents[::-1]
        else:
            continue
        start,end = a["frame_ids"]
        k = a["id"]
        require(k not in events and left!=right and 0<=start<=end<n,"invalid action record")
        events[k] = dict(action=k,verb=verb,pair=labels[left]+"-"+labels[right],
                         start=start,end=end,left=left,right=right,
                         swapped=left!=parents[0],same_class=labels[left]==labels[right])
    return annotations,tracks,events


def iou(a,b):
    def area(x):
        return (x[2]-x[0])*(x[3]-x[1])
    shared = max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    return shared/(area(a)+area(b)-shared)


def align(gt,nodes):
    """Maximize the count of allowed edges, then total IoU. No action-dependent rematching."""
    matches,best = {},{k:0. for k in gt}
    pred = defaultdict(list)
    for node in nodes:
        pred[node["label"]].append(node)
    for label in LABELS:
        targets = sorted(k for k,ann in gt.items() if ann["label"]==label)
        candidates = sorted(pred[label],key=lambda n:n["id"])
        if not targets or not candidates:
            continue
        matrix = [[iou(gt[k]["bbox"],n["bbox"]) for n in candidates] for k in targets]
        bonus = 1+min(len(targets),len(candidates))
        weights = [[bonus+x if x>=.5 else 0. for x in row] for row in matrix]
        ii,jj = linear_sum_assignment(weights,maximize=True)
        for k,row in zip(targets,matrix,strict=True):
            best[k] = max(row)
        for i,j in zip(ii,jj,strict=True):
            if weights[i][j]:
                matches[targets[i]] = candidates[j]["id"],matrix[i][j]
    require(len({node for node,_ in matches.values()})==len(matches),"duplicate assignment")
    return matches,best


def rect(box):
    return json.dumps(box,separators=(",",":"),allow_nan=False)


def evaluate_clip(store,lookup,condition,ref,times):
    v = ref["video"]
    annotations,tracks,events = references(ref)
    head = dict(condition=condition,clip=v,family=ref["family"])
    sample = grid(len(times))
    frames,hits,inside = {},defaultdict(set),{}
    cases = {}
    for f in sample:
        row = lookup[condition,v,f]
        gt = annotations.get(f,{})
        match,best = align(gt,row["nodes"])
        nodes = {n["id"]:n for n in row["nodes"]}
        labels = Counter(n["label"] for n in row["nodes"])
        edges = {(e["subject_id"],e["object_id"]) for e in row["edges"]}
        frames[f],inside[f] = row,edges
        counts = {"pred_"+name:labels[name] for name in LABELS}
        store["frames"].append(dict(**head,frame=f,id=row["id"],t_us=times[f],status=row["status"],
             nodes=len(nodes),target_nodes=sum(counts.values()),inside=len(edges),**counts,
             boxes=len(gt),matched=len(match),last_frame=f==len(times)-1))
        for k in gt:
            node,similarity = match.get(k,(None,None))
            if node is not None:
                hits[k].add(f)
            cases[k,f] = dict(node=node,assigned_iou=similarity,best_iou=best[k],
                               prediction=rect(nodes[node]["bbox"]) if node else None,
                               competed=node is None and best[k]>=.5)
    for k,(label,all_frames) in sorted(tracks.items()):
        selected = [f for f in all_frames if f in frames]
        last = all_frames[-1]
        final = selected[-1] if selected else None
        for f in all_frames:
            ann = annotations[f][k]
            outcome = cases.get((k,f),dict(node=None,assigned_iou=None,best_iou=None,prediction=None,competed=None))
            store["boxes"].append(dict(**head,track=k,label=label,frame=f,t_us=times[f],
                annotation_us=ann["annotation_us"],bbox=rect(ann["bbox"]),sampled=f in frames,
                status=frames[f]["status"] if f in frames else "not_sampled",official_last=f==last,
                sampled_last=f==final,matched=f in hits[k] if f in frames else None,**outcome))
        store["tracks"].append(dict(**head,track=k,label=label,annotations=len(all_frames),
             boxes=len(selected),ok_boxes=sum(frames[f]["status"]=="ok" for f in selected),matched=len(hits[k]),
             any_hit=bool(hits[k]),first_hit=min(hits[k],default=None),last_hit=max(hits[k],default=None),
             sampled_last=final,sampled_last_us=times.get(final),
             sampled_last_hit=final in hits[k] if selected else None,
             sampled_last_ok=frames[final]["status"]=="ok" if selected else None,
             official_last=last,official_last_us=times[last],official_last_sampled=last in frames,
             official_last_hit=last in hits[k] if last in frames else None,
             official_last_ok=frames[last]["status"]=="ok" if last in frames else None))
    for action in sorted(events):
        event = events[action]
        x,y = event["left"],event["right"]
        counts = Counter()
        for f in sample:
            if not event["start"]<=f<=event["end"]:
                continue
            first,second = (cases.get((k,f)) for k in (x,y))
            a,b = ((val or {}).get("node") for val in (first,second))
            joint = first is not None and second is not None
            both = a is not None and b is not None
            forward,reverse = (a,b) in inside[f],(b,a) in inside[f]
            flags = dict(sampled=True,joint=joint,joint_ok=joint and frames[f]["status"]=="ok",
                         both=both,forward=forward,reverse=reverse,either=forward or reverse)
            counts.update(flags)
            store["event_frames"].append(dict(**head,**event,frame=f,t_us=times[f],status=frames[f]["status"],
                left_annotated=first is not None,right_annotated=second is not None,left_node=a,right_node=b,**flags))
        totals = {name+"_frames":counts[name] for name in EVENT_FIELDS}
        store["events"].append(dict(**head,**event,start_us=times.get(event["start"]),end_us=times.get(event["end"]),
             **totals,**{name:bool(counts[name]) for name in EVENT_FIELDS}))


EVENT_FIELDS = ("sampled","joint","joint_ok","both","forward","reverse","either")


def event_totals(group):
    sums = {name+"_events":sum(r[name] for r in group) for name in EVENT_FIELDS}
    sums.update({name+"_frames":sum(r[name+"_frames"] for r in group) for name in EVENT_FIELDS})
    require(sums["both_events"]<=sums["joint_ok_events"]<=sums["joint_events"]<=sums["sampled_events"]
            <=len(group) and sums["either_frames"]==sums["forward_frames"]+sums["reverse_frames"]
            <=sums["both_frames"],"inconsistent episode counts")
    return dict(events=len(group),**sums)


def totals(frames,tracks,events):
    return dict(clips=len({r["clip"] for r in frames}),frames=len(frames),
        ok=sum(r["status"]=="ok" for r in frames),failed=sum(r["status"]!="ok" for r in frames),
        empty_ok=sum(r["status"]=="ok" and not r["nodes"] for r in frames),
        nodes=sum(r["nodes"] for r in frames),target_nodes=sum(r["target_nodes"] for r in frames),
        inside_all=sum(r["inside"] for r in frames),**track_totals(tracks),**event_totals(events))


def track_totals(tracks):
    return dict(annotations=sum(r["annotations"] for r in tracks),boxes=sum(r["boxes"] for r in tracks),
        ok_boxes=sum(r["ok_boxes"] for r in tracks),matched=sum(r["matched"] for r in tracks),
        tracks=len(tracks),sampled_tracks=sum(r["boxes"]>0 for r in tracks),
        track_any=sum(r["any_hit"] for r in tracks),
        sampled_last_hit=sum(bool(r["sampled_last_hit"]) for r in tracks),
        official_last_sampled=sum(r["official_last_sampled"] for r in tracks),
        official_last_hit=sum(bool(r["official_last_hit"]) for r in tracks))


def summaries(store,clips):
    for c in CONDITIONS:
        head = dict(condition=c)
        frames,tracks,events = ([r for r in store[name] if r["condition"]==c]
                               for name in ("frames","tracks","events"))
        total = totals(frames,tracks,events)
        require(all(sum(r[k] for r in frames)==total[k] for k in ("boxes","matched")),"different box totals")
        store["summary"].append(dict(**head,**total))
        for label in LABELS:
            selected = [r for r in tracks if r["label"]==label]
            store["classes"].append(dict(**head,label=label,proposed=sum(r["pred_"+label] for r in frames),
                                         **track_totals(selected)))
        for v in sorted(clips):
            parts = [[r for r in group if r["clip"]==v] for group in (frames,tracks,events)]
            store["clips"].append(dict(**head,clip=v,family=clips[v]["family"],
                public_frames=clips[v]["metadata"]["num_frames"],decoded_frames=parts[0][-1]["frame"]+1,
                **totals(*parts)))
        groups = defaultdict(list)
        for row in events:
            for verb in ("all",row["verb"]):
                for pair in ("all",row["pair"]):
                    groups[verb,pair].append(row)
        for (verb,pair),group in sorted(groups.items()):
            store["event_summary"].append(dict(**head,verb=verb,pair=pair,
                clips=len({r["clip"] for r in group}),**event_totals(group)))


def opportunities(store):
    """For each evaluation unit hold the actual comparable frame(s), never substitute a nearby time."""
    units = defaultdict(lambda:defaultdict(dict))
    for row in store["boxes"]:
        if not row["sampled"]:
            continue
        v,k,f,name,c = (row[key] for key in ("clip","track","frame","label","condition"))
        facts = [("box",v,k,f,name),("track_any",v,k,None,name)]
        if row["sampled_last"]:
            facts.append(("sampled_last",v,k,f,name))
        if row["official_last"]:
            facts.append(("official_last",v,k,f,name))
        for unit in facts:
            units[unit][c][f] = row["status"]=="ok",row["matched"]
    metrics = ("both","forward","reverse","either")
    for row in store["events"]:
        for metric in metrics:
            key = ("event_"+metric,row["clip"],row["action"],None,row["verb"])
            units[key][row["condition"]] = {}
    for row in store["event_frames"]:
        if not row["joint"]:
            continue
        for metric in metrics:
            v,k,f,verb,c = (row[key] for key in ("clip","action","frame","verb","condition"))
            for unit in (("event_"+metric,v,k,None,verb),("event_frame_"+metric,v,k,f,verb)):
                units[unit][c][f] = row["joint_ok"],row[metric]
    return units


def comparisons(store):
    units = opportunities(store)
    for left,right in combinations(CONDITIONS,2):
        head = dict(base=left,test=right)
        counts = defaultdict(Counter)
        for (metric,v,k,f,detail),arms in sorted(units.items()):
            a,b = arms[left],arms[right]
            require(a.keys()==b.keys(),"unpaired annotation opportunities")
            common = [i for i in a if a[i][0] and b[i][0]]
            for scope,frames in (("all",a.keys()),("both_ok",common)):
                if scope=="both_ok" and not common:
                    continue
                x,y = any(a[i][1] for i in frames),any(b[i][1] for i in frames)
                result = ("kept" if x else "neither") if x==y else ("gain" if y else "loss")
                for level in ("all",detail):
                    counts[metric,level,scope][result] += 1
                if x!=y:
                    store["changes"].append(dict(**head,metric=metric,scope=scope,level=detail,
                        clip=v,track_or_action=k,frame=f,change=result))
        for metric,level in sorted({(m,g) for m,g,_ in counts}):
            for scope in ("all","both_ok"):
                row = counts[metric,level,scope]
                store["pairs"].append(dict(**head,metric=metric,level=level,scope=scope,n=sum(row.values()),
                    base_hit=row["kept"]+row["loss"],test_hit=row["kept"]+row["gain"],kept=row["kept"],
                    gain=row["gain"],loss=row["loss"],neither=row["neither"],delta=row["gain"]-row["loss"]))


def encode(rows,header=None,compress=False):
    buf = io.StringIO()
    writer = csv.DictWriter(buf,fieldnames=list(rows[0]) if rows else header,delimiter="\t",lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({k:"-" if v is None else int(v) if type(v) is bool else v for k,v in row.items()})
    data = buf.getvalue().encode("utf-8")
    if not compress:
        return data
    out = io.BytesIO()
    with gzip.GzipFile(fileobj=out,mode="wb",filename="",mtime=0,compresslevel=6) as f:
        f.write(data)
    return out.getvalue()


def evaluate(pred,refs,times):
    """Run a supplied timeline. Test fixtures may use a tiny explicit frame clock."""
    lookup,clips = index(pred,refs,times)
    store = defaultdict(list)
    for v,ref in sorted(clips.items()):
        for condition in CONDITIONS:
            evaluate_clip(store,lookup,condition,ref,times[v])
    summaries(store,clips)
    comparisons(store)
    return store


def tables(pred,refs):
    """Score the complete public development sample. Verify PTS before emitting any result."""
    data = evaluate(pred,refs,official_timeline(refs))
    plain = ("summary","classes","clips","tracks","events","event_summary","pairs")
    files = {key+".tsv":encode(data[key]) for key in plain}
    for key in ("frames","boxes","event_frames","changes"):
        header = "base test metric scope level clip track_or_action frame change".split() if key=="changes" else None
        files[key+".tsv.gz"] = encode(data[key],header,compress=True)
    return files
