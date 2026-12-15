"""Exact-class one-to-one assignment on public individual boxes. No inference or file I/O.

Every scope includes its denominator. 'ok' includes an empty result, 'nonempty' requires
at least one retained target-class prediction. Complete means every annotated individual
matched on a positive image, irrespective of extra boxes. Unknown labels are not negatives.
Ground-truth indices are one-based within each image in the supplied annotation order.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal
import csv
import gzip
import io
import json
import math

from scipy.optimize import linear_sum_assignment

LABELS = ("box","bottle","book","shelf","bookcase","drawer","table","chair","desk","suitcase")
MAIN = ("article-original-12","bare-clip1px-24")
THRESHOLDS = (.30,.50,.70)
SCOPES = ("all","ok","nonempty")
FACTORS = {"area":("lt1pct","1to5pct","ge5pct"),"occlusion":("clear","occluded"),
           "multiplicity":("single","multiple")}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def coords(box):
    values=box["bbox"]
    require(len(values)==4 and all(type(x) in (float,int) and math.isfinite(x) for x in values),
            "invalid bbox values")
    # Decimal coordinates keep e.g. (0.3-0.2)*0.1 on the 1% boundary.
    left,top,right,bottom=map(lambda x: Decimal(str(x)),values)
    require(0<=left<right<=1 and 0<=top<bottom<=1,"invalid normalized bbox")
    return left,top,right,bottom


def area(b):
    return (b[2]-b[0])*(b[3]-b[1])


def factors(box,count):
    size=area(coords(box))
    bucket="lt1pct" if size<Decimal(".01") else "1to5pct" if size<Decimal(".05") else "ge5pct"
    return dict(area=bucket,occlusion="occluded" if box["occluded"] else "clear",
                multiplicity="single" if count==1 else "multiple")


def overlap(a,b):
    width=max(0,min(a[2],b[2])-max(a[0],b[0]))
    height=max(0,min(a[3],b[3])-max(a[1],b[1]))
    shared=width*height
    return float(shared/(area(a)+area(b)-shared))


def assign(matrix,threshold):
    """Return {row: column} maximizing cardinality first and sum IoU second.

    A valid edge is worth (1 + smaller dimension) + IoU. One extra match always
    outweighs every possible IoU improvement. Zero edges can fill unused slots.
    """
    if not matrix or not matrix[0]:
        return {}
    reward=1+min(len(matrix),len(matrix[0]))
    values=[[reward+x if x>=threshold else 0. for x in row] for row in matrix]
    ii,jj=linear_sum_assignment(values,maximize=True)
    return {int(i):int(j) for i,j in zip(ii,jj,strict=True) if matrix[i][j]>=threshold}


def grouped(items):
    result=defaultdict(list)
    for i,item in enumerate(items):
        result[item["label"]].append(i)
    return result


def matches(boxes,nodes):
    """Align once per image, class and threshold, then slice by ground-truth attributes."""
    targets=grouped(boxes)
    pred=grouped(nodes)
    gt=[coords(x) for x in boxes]
    px=[coords(x) for x in nodes]
    links={t:{} for t in THRESHOLDS}
    best={}
    for label,indices in targets.items():
        candidates=sorted(pred[label],key=lambda i:str(nodes[i]["id"]))
        matrix=[[overlap(gt[i],px[j]) for j in candidates] for i in indices]
        for i,row in zip(indices,matrix,strict=True):
            best[i]=max(row,default=0.)
        for t in THRESHOLDS:
            for i,j in assign(matrix,t).items():
                links[t][indices[i]]=(candidates[j],matrix[i][j])
    return links,best


def check(pred,gold):
    require(pred and pred.keys()==gold.keys(),"different or empty image cohorts")
    arms=tuple(next(iter(pred.values())))
    require(arms,"no conditions")
    for ident,ref in gold.items():
        require(ref["id"]==ident and set(pred[ident])==set(arms),"missing condition or mismatched ID")
        present={x["label"] for x in ref["boxes"]}
        absent=set(ref["absent"])
        known=set(ref.get("present",present))
        unknown=set(ref.get("unknown",()))
        require((known|present|absent|unknown)<=set(LABELS) and len(absent)==len(ref["absent"]),
                "invalid reference labels "+ident)
        require(not ((present|known)&absent),"contradictory explicit absence "+ident)
        require(present<=known and not ((known|absent)&unknown),"inconsistent label partition "+ident)
        for box in ref["boxes"]:
            coords(box)
            require(type(box["occluded"]) is bool,"occlusion not boolean")
        for method,row in pred[ident].items():
            nodes=row["nodes"]
            require(isinstance(row["status"],str) and row["status"] not in ("","planned","running","pending"),
                    "missing terminal status "+ident+"/"+method)
            require(row["status"]=="ok" or not nodes,"failed output includes predictions")
            ids=[n["id"] for n in nodes]
            require(len(ids)==len(set(ids)) and all(isinstance(i,str) and i for i in ids),"duplicate prediction ID")
            for node in nodes:
                require(node["label"] in LABELS,"outside target vocabulary")
                coords(node)
    return sorted(arms)


@dataclass
class Result:
    ident: str
    status: str
    targets: dict
    nodes: dict
    matched: set
    absent: set

    @property
    def ok(self):
        return self.status=="ok"

    @property
    def nonempty(self):
        return bool(self.nodes)

    @property
    def complete(self):
        return bool(self.targets) and len(self.matched)==sum(map(len,self.targets.values()))

    @property
    def emitted(self):
        return self.absent & self.nodes.keys()

    @property
    def absent_boxes(self):
        return sum(len(self.nodes[k]) for k in self.emitted)

    def subset(self,label):
        if label is None:
            return self
        ids=self.targets.get(label,())
        return Result(self.ident,self.status,{label:ids} if ids else {},
                      {label:self.nodes[label]} if label in self.nodes else {},
                      self.matched.intersection(ids),self.absent.intersection({label}))


def counts(rows):
    # Do not interpret predictions outside individually labelled classes as false positives.
    positive=sum(bool(r.targets) for r in rows)
    matched=sum(len(r.matched) for r in rows)
    boxes=sum(sum(map(len,r.targets.values())) for r in rows)
    return dict(images=len(rows),ok=sum(r.ok for r in rows),failed=sum(not r.ok for r in rows),
                nonempty=sum(r.nonempty for r in rows),empty_ok=sum(r.ok and not r.nonempty for r in rows),
                predictions=sum(sum(map(len,r.nodes.values())) for r in rows),positive_images=positive,
                any_match=sum(bool(r.matched) for r in rows),complete=sum(r.complete for r in rows),
                boxes=boxes,matched=matched,missed=boxes-matched,absent_pairs=sum(len(r.absent) for r in rows),
                absent_emitted=sum(len(r.emitted) for r in rows),absent_boxes=sum(r.absent_boxes for r in rows),
                absent_images=sum(bool(r.emitted) for r in rows))


def slices(rows,attributes,key):
    for scope in SCOPES:
        subset=[r for r in rows if scope=="all" or getattr(r,scope)]
        head=dict(**key,scope=scope)
        yield "summary",dict(**head,**counts(subset))
        for name in LABELS:
            yield "classes",dict(**head,label=name,**counts([r.subset(name) for r in subset]))
        size=Counter()
        hits=Counter()
        images=defaultdict(set)
        for r in subset:
            for i,features in enumerate(attributes[r.ident]):
                for feature in features.items():
                    size[feature]+=1
                    images[feature].add(r.ident)
                    hits[feature]+=i in r.matched
        for axis,labels in FACTORS.items():
            for category in labels:
                f=axis,category
                yield "strata",dict(**head,factor=axis,level=category,images=len(images[f]),boxes=size[f],
                                    matched=hits[f],missed=size[f]-hits[f])


def comparisons(arms):
    a,b=MAIN
    planned=[("main",a,b)]
    for rule in ("original","clip1px"):
        for cap in ((12,24) if rule=="original" else (12,24,"all")):
            planned.append(("article",f"article-{rule}-{cap}",f"bare-{rule}-{cap}"))
        for name in ("article","bare"):
            planned.append(("cap",f"{name}-{rule}-12",f"{name}-{rule}-24"))
    for name in ("article","bare"):
        planned.append(("cap",f"{name}-clip1px-24",f"{name}-clip1px-all"))
        for cap in (12,24):
            planned.append(("boundary",f"{name}-original-{cap}",f"{name}-clip1px-{cap}"))
    for model in ("Q","G"):
        for detector in MAIN:
            merged=model+"+"+detector
            planned.append(("add_dino",model,merged))
            planned.append(("add_vlm",detector,merged))
        planned.append(("merged_main",model+"+"+a,model+"+"+b))
    return [(axis,x,y) for axis,x,y in planned if x in arms and y in arms]


def paired(left,right):
    require(left.ident==right.ident and left.targets==right.targets and left.absent==right.absent,"different references")
    lost=left.matched-right.matched
    gained=right.matched-left.matched
    n1,n2=len(left.matched),len(right.matched)
    return dict(id=left.ident,base_status=left.status,test_status=right.status,
                both_ok=int(left.ok and right.ok),both_nonempty=int(left.nonempty and right.nonempty),
                boxes=sum(map(len,left.targets.values())),positive=int(bool(left.targets)),base_matched=n1,
                test_matched=n2,kept=len(left.matched & right.matched),gain=len(gained),loss=len(lost),
                delta=n2-n1,more=int(n2>n1),less=int(n2<n1),
                base_complete=int(left.complete),test_complete=int(right.complete),
                complete_gain=int(not left.complete and right.complete),
                complete_loss=int(left.complete and not right.complete),
                absent_pairs=len(left.absent),base_emitted=len(left.emitted),test_emitted=len(right.emitted),
                new_absent=len(right.emitted-left.emitted),cleared_absent=len(left.emitted-right.emitted),
                base_absent_boxes=left.absent_boxes,test_absent_boxes=right.absent_boxes,
                gain_indices=join(i+1 for i in sorted(gained)),loss_indices=join(i+1 for i in sorted(lost)),
                added_labels=join(sorted(right.emitted-left.emitted)),removed_labels=join(sorted(left.emitted-right.emitted)))


def pair_rows(results,arms,t):
    for axis,x,y in comparisons(arms):
        head=dict(comparison=axis,base=x,test=y,iou=f"{t:.2f}")
        values=[paired(a,b) for a,b in zip(results[x,t],results[y,t],strict=True)]
        for v in values:
            yield "paired_images",dict(**head,**v)
        for scope in ("all","both_ok","both_nonempty"):
            cohort=[r for r in values if scope=="all" or r[scope]]
            sums={k:sum(r[k] for r in cohort) for k,v in values[0].items() if type(v) is int}
            require(sums["test_matched"]-sums["base_matched"]==sums["gain"]-sums["loss"]==sums["delta"]
                    and sums["test_emitted"]-sums["base_emitted"]==sums["new_absent"]-sums["cleared_absent"],
                    "inconsistent paired change")
            yield "pairs",dict(**head,scope=scope,images=len(cohort),**sums)


def join(items):
    return "|".join(str(v) for v in items) or "-"


def rectangle(box):
    return json.dumps(box["bbox"],separators=(",",":"),allow_nan=False)


def evidence(store,head,ref,status,nodes,links,best,attrs,threshold):
    ident=ref["id"]
    boxes=ref["boxes"]
    r=Result(ident,status,dict(grouped(boxes)),dict(grouped(nodes)),set(links),set(ref["absent"]))
    require(len(set(k for k,_ in links.values()))==len(links),"prediction used twice")
    summary=counts([r])
    store["images"].append(dict(**head,id=ident,status=status,**summary,
                                matches=join(i+1 for i in sorted(links)),absent_labels=join(sorted(r.emitted))))
    for i,b in enumerate(boxes):
        j,sim=links.get(i,(None,None))
        node=nodes[j] if j is not None else None
        store["matches"].append(dict(**head,id=ident,gt=i+1,status=status,label=b["label"],gold=rectangle(b),
            **attrs[i],matched=int(node is not None),node=node["id"] if node else "-",
            prediction=rectangle(node) if node else "-",assigned_iou=sim if node else "-",
            best_iou=best[i],unmatched_despite_overlap=int(node is None and best[i]>=threshold)))
    for label in sorted(r.absent):
        candidates=[nodes[i] for i in r.nodes.get(label,())]
        store["absent"].append(dict(**head,id=ident,label=label,status=status,emitted=int(bool(candidates)),
            boxes=len(candidates),nodes=join(n["id"] for n in candidates),
            coordinates=join(rectangle(n) for n in candidates)))
    return r


def encode(rows,fields=None):
    out=io.StringIO()
    writer=csv.DictWriter(out,fieldnames=list(rows[0]) if rows else fields,delimiter="\t",lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode("utf-8")


def compressed(data):
    out=io.BytesIO()
    with gzip.GzipFile(fileobj=out,mode="wb",filename="",mtime=0,compresslevel=6) as file:
        file.write(data)
    return out.getvalue()


def tables(pred,gold):
    """Return deterministic UTF-8 tables, compressed for the two instance-level traces."""
    arms=check(pred,gold)
    store=defaultdict(list)
    results=defaultdict(list)
    attrs={}
    for ident in sorted(gold):
        boxes=gold[ident]["boxes"]
        frequencies=Counter(b["label"] for b in boxes)
        attrs[ident]=[factors(b,frequencies[b["label"]]) for b in boxes]
        for method in arms:
            row=pred[ident][method]
            links,best=matches(boxes,row["nodes"])
            for t in THRESHOLDS:
                head=dict(condition=method,iou=f"{t:.2f}")
                item=evidence(store,head,gold[ident],row["status"],row["nodes"],links[t],best,attrs[ident],t)
                results[method,t].append(item)
    for t in THRESHOLDS:
        for method in arms:
            head=dict(condition=method,iou=f"{t:.2f}")
            for name,row in slices(results[method,t],attrs,head):
                store[name].append(row)
        for name,row in pair_rows(results,arms,t):
            store[name].append(row)
    # Keep a parseable evidence file even when there is no explicit absence or no box annotation.
    absent_header="condition iou id label status emitted boxes nodes coordinates".split()
    match_header=("condition iou id gt status label gold area occlusion multiplicity matched node prediction "
                  "assigned_iou best_iou unmatched_despite_overlap").split()
    outputs={name+".tsv":encode(store[name]) for name in ("summary","classes","strata","images")}
    outputs["absent.tsv"]=encode(store["absent"],absent_header)
    outputs["matches.tsv.gz"]=compressed(encode(store["matches"],match_header))
    if store["pairs"]:
        outputs["pairs.tsv"]=encode(store["pairs"])
        outputs["paired_images.tsv.gz"]=compressed(encode(store["paired_images"]))
    return outputs
