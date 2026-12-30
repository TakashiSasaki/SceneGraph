"""SceneGraph experiment cost sensitivity. Windows, Python 3.12.
Read-only with respect to experiment data. This does NOT run any experiment.
Run from repository root using the existing perception evaluation environment.
"""
import csv, hashlib, json, os, statistics, struct, sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
R=ROOT/"experiments/016"
CACHE=R/"runs"
os.chdir(ROOT)
sys.path.insert(0,str(R/"local_compare"))
# Use original pure functions for merging boxes and forming non-overlapping batches.
from run import groups, base

def table(f):
    with open(f,encoding="utf-8-sig",newline="") as inp:
        return list(csv.DictReader(inp,delimiter="\t"))
def jd(f):return json.loads(Path(f).read_bytes())
def digest(f):return hashlib.sha256(Path(f).read_bytes()).hexdigest()
def jl(f):
    with open(f,encoding='utf8') as fp:
        for line in fp:
            if line.strip():yield json.loads(line)
def write_table(f,rows):
    with (HERE/f).open("w",encoding="utf-8-sig",newline="") as stream:
        w=csv.DictWriter(stream,fieldnames=list(rows[0]),delimiter="\t",lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

jobs=table("catalog/queue.tsv")
assert [int(r["number"]) for r in jobs]==list(range(1,1855))
assert [int(r["number"]) for r in jobs if r["state"]=="完了記録あり"]==list(range(1,473))
old=table("catalog/queue-attempts.tsv")
elapsed=(datetime.fromisoformat(old[-1]['end_utc'])-datetime.fromisoformat(old[0]['start_utc'])).total_seconds()
active=sum(float(r["elapsed_s"]) for r in old)
uptime=active/elapsed
prev={int(r['number']):float(r['elapsed_s']) for r in jobs[:472]}
prev[472]=sum(float(r["elapsed_s"]) for r in old if r["number"]=="472" and r["match"]=="exact")
rank=R.parent/"017/records/sg017-rank-20261230-a2"
assert jd(rank/'terminal.json')['sha256']==digest(rank/'result.json')
k2=jd(rank/'result.json')['outputs']
phase={p['number']:p['seconds'] for p in k2['phases']}
assert list(phase)==[473,474,475,476]
for p in k2["phases"]:
    assert p["exit"]==0 and jobs[p["number"]-1]["command"]==p["command"]
for fn,h in {(j['script'],j['script_sha256']) for j in jobs[472:]}:
    assert digest(fn)==h,fn
parts={(r['dataset'],r['clip_id'],r['part'],r['model']):int(r['frames']) for r in table(R/'frame_stage/plan/runs.tsv')}
dino={(r['dataset'],r['clip'],r['part']):int(r['frames']) for r in table(R/'frame_dino/plan/runs.tsv')}
mix={(r['dataset'],r['clip'],r['part'],r['model']):int(r['images']) for r in table(R/'frame_mix/plan/blocks.tsv')}
assert parts==mix and len(parts)==112 and sum(parts.values())==37924
assert all(dino[k[:-1]]==n for k,n in parts.items())
clips={ds:sorted({k[1] for k in parts if k[0]==ds}) for ds in ["tum","ego"]}
box="ego_7115c084e3af"
datasets={"tum":1185,"ego":915}
for ds,n in datasets.items():
    for m in "QG":
        config=jd(CACHE/f"{ds}-k2-r5-{m}-v2"/"manifest.json")["config"]
        assert config["modes"]==["r5-global","r5-local"] and config["steps"]==["propose","D","verify"]
        assert not config["tiles"] and config["batch"]==12 and config["max_depth"]==2 and config["box"]==.2
        assert sum(v for (d,c,p,mod),v in parts.items() if (d,p,mod)==(ds,"k2",m))==n
def n_part(ds,clip,part):return parts[ds,clip,part,'Q']
def ends(d):
    for a in jl(d/'attempts.jsonl'):
        if a["event"]=="end":
            assert a["duration_s"] is not None
            yield a['task_id'].split('/'),a['duration_s']

# Calibration: separate the two staged pipelines. Both need one zones pass
# when run separately. Do not charge OCR or reading to either.
stage={}
probe=[]
for ds in ["tum","ego"]:
    for m in "QG":
        cur=(CACHE/f"tum-staged-{m}-v2" if ds=="tum" else
             R/f"frame_stage/runs/fs-v1-ego-{box}-k2-{m}")
        config=jd(cur/"manifest.json")["config"]
        assert not config['tiles'] and config['batch']==12 and config['max_depth']==2 and config['box']==.2
        for t,s in ends(cur):
            clip=t[-1].rsplit("_",1)[0]
            tally=stage.setdefault((ds,clip,m),Counter())
            key=t[0]
            if key in ("objects","zones") or key in ["r1-global","r1-local"]:
                tally["r1"]+=s
            if key in ("names","zones"):tally["propose"]+=s
            if key=="dino":tally["D"]+=s
            if key in ("r5-global","r5-local"):tally["verify"]+=s
            if key=="objects":tally["objects"]+=s
            if key in ("objects","zones","names","dino") or (len(t)>2 and t[1] in ("relationships","review")):
                tally[key+"-calls"]+=1
        completed=Counter(t[-1] for t,s in ends(cur) if t[0]=="zones")
        assert len(completed)==(6 if ds=="tum" else 1)
        for (d,c,mod),v in stage.items():
            if d==ds and mod==m:
                probe.append(dict(dataset=d,clip=c,model=m,source=cur.name,
                                  r1_s=round(v['r1'],4),r1_object_s=round(v['objects'],4),
                                  r1_object_calls=v['objects-calls'],
                                  r5_s=round(v['propose']+v['D']+v['verify'],4) if ds=='tum' else "",
                                  r5_dino_calls=v["dino-calls"] if ds=='tum' else ""))
assert len(stage)==14
write_table("per-frame.tsv",probe)
T=clips["tum"]
order=sorted(T,key=lambda c:sum(stage["tum",c,m]["r1"] for m in "QG"))
r5order=sorted(T,key=lambda c:sum(stage["tum",c,m][w] for m in "QG" for w in ("propose","D","verify")))
def meanrate(seq,m,k):
    return statistics.mean([stage["tum",c,m][k] for c in seq])
def weighted(m,k,part=None):
    v=[(stage["tum",c,m][k],n) for (d,c,p,mod),n in parts.items()
       if d=="tum" and (part is None or part==p) and mod==m]
    return sum(t*n for t,n in v)/sum(n for t,n in v)
def rate(ds,clip,m,k,case):
    # Each alternative changes the mixture of observed scenes, not the time of an individual call.
    if case=="short":
        if ds=="ego" and k=="r1":return stage["ego",box,m][k]
        return meanrate((order if k=="r1" else r5order)[:-1],m,k)
    if case=="base":
        if ds=="ego" and k=="r1":return stage["ego",box,m][k]
        return meanrate(T,m,k)
    if case=="clip":
        if k=="r1":return stage["tum",clip,m][k] if ds=="tum" else stage["ego",box,m][k]
        return weighted(m,k,"k2") if ds=="tum" else meanrate(T,m,k)
    if case=="busy":
        if k=="r1":return stage["tum",clip,m][k] if ds=="tum" else meanrate(T,m,k)
        return weighted(m,k,"k2")
    raise ValueError(case)

# Direct runs, observed duration per planned frame including upstream failures.
def direct(name):
    folder=CACHE/name
    ids={r["id"]:r["clip_id"] for r in jd(folder/"manifest.json")["config"]["sources"]}
    data=defaultdict(Counter)
    count=Counter(ids.values())
    for t,s in ends(folder):
        if t[0].startswith(("R0-","R1-","R3-","R4-","R6-")):
            data[ids[t[-1]]][t[0]]+=s
    return {k:{b:c[b]/count[k] for b in c} for k,c in data.items()}
tbase=direct("tum-k2-v1")
ebase=direct("ego-pilot-v1")
bbase=direct("box-k2-v1")[box]
tpilot=direct("tum-pilot-v1")
# Check how well one image per recording predicts known direct (not staged) execution.
backtest=[]
for key in ['R1-G','R1-Q','R4-G','R4-Q','all']:
    def value(v):
        return sum(v.values()) if key=='all' else v.get(key,0.)
    def by_clip(v):
        return sum(n_part("tum",c,"k2")*value(v[c]) for c in T)/datasets["tum"]
    a=statistics.mean(value(tpilot[c]) for c in T)
    b=by_clip(tpilot)
    real=by_clip(tbase)
    backtest.append(dict(task=key,mean6_s=round(a,3),by_clip6_s=round(b,3),observed1185_s=round(real,3),
                         mean_error_pct=round((a/real-1)*100,2),by_clip_error_pct=round((b/real-1)*100,2)))
write_table("backtest.tsv",backtest)
def emean(key):return statistics.mean(v.get(key,0.) for v in ebase.values())
def direct_cost(ds,c,tag):
    return tbase[c].get(tag,0.) if ds=="tum" else bbase.get(tag,0.) if c==box else emean(tag)
def pool_rates(name):
    folder=CACHE/name
    sources={s["id"]:s for s in jd(folder/"manifest.json")["config"]["sources"]}
    pool=defaultdict(dict)
    for r in jl(folder/"predictions.jsonl"):
        if r["condition"] in ("R1-Q","R1-G","R2-D"):pool[r["id"]][r["condition"]]=r
    by=defaultdict(Counter)
    dims={}
    for ident,src in sources.items():
        c=src["clip_id"]
        if c not in dims:
            with open(src["path"],"rb") as f:
                data=f.read(24)
                assert data[:4]==b"\x89PNG"
                dims[c]=struct.unpack(">II",data[16:24])
        tab=by[c]
        tab['n']+=1
        for tag in ["R3-Q","R3-G","R4-Q","R4-G"]:
            refs=base.upstream(tag)
            if any(k not in pool[ident] or pool[ident][k]["outcome"]!="ok" for k in refs):continue
            nodes,_=base.merge([(k,pool[ident][k]["nodes"]) for k in refs])
            tab[tag]+=len(list(groups(nodes,4,dims[c])))
    return by
pg={n:pool_rates(n) for n in ('tum-k2-v1','ego-k2-v1','box-k2-v1','ego-pilot-v1','tum-pilot-v1')}
def groups_per_image(ds,c,tag):
    if ds=="tum":v=pg["tum-k2-v1"][c]
    elif tag.startswith('R3'):v=pg["ego-k2-v1"][c]
    elif c==box:v=pg["box-k2-v1"][box]
    else:
        v=sum(pg["ego-pilot-v1"].values(),Counter())
    return v[tag]/v['n']
# Actual total costs include extra local/full calls for any split.
lgroup=Counter()
for t,s in ends(CACHE/'tum-local-v1'):
    if t[0].endswith(("-global-group","-local")):lgroup[t[0][:4]]+=s
for t in lgroup:
    lgroup[t]/=sum(v[t] for v in pg["tum-pilot-v1"].values())
assert len(lgroup)==4
def local_s(ds,c,tag):
    return groups_per_image(ds,c,tag)*lgroup[tag]

startup={m:statistics.median(float(r['ready_s']) for r in table("catalog/servers.tsv")
         if r["family"]==m and r["device"]=="GPU" and r["ready_s"]!="-") for m in "QG"}
startup['D']=9.
cpu_start=(prev[185]+prev[187])/2
cpu_per=phase[474]/1185  # proxy per read/validation, not a benchmark of each script
def section(tag):
    return {"stage":"段階認識 R1","r5":"名称列挙とDINO R5","one":"単発認識 R1","mixed":"DINO併用 R4",
        "local":"全景と局所比較","direct":"EgoVizと箱の追加","det":"DINO単独","cpu":"採点・検索・検証"}[tag]
def cost(row,case):
    i=int(row['number'])
    fn=row["script"].split('016/')[-1]
    w=row["command"].split()
    def gpu(tag,n,s,m,src):
        return tag,n,1.03*s+sum(startup[x] for x in m),src
    def cpu(n,s=None,why="partial verify startup + TUM 474 per-frame proxy"):
        return "cpu",n,float(s if s is not None else cpu_start+n*cpu_per),why
    if i in (477,482):
        n=915 if i==477 else 510
        per=statistics.mean(sum(v.values()) for v in ebase.values()) if i==477 else sum(bbase.values())
        return gpu("direct",n,n*per,"QGQG","ego-pilot-v1" if i==477 else "box-k2-v1")
    if i in (478,479,480,481,615,616,620,621):
        n=1185 if i in (615,616) else 915
        source={478:473,479:474,480:475,481:476,615:475,616:476,620:475,621:476}[i]
        return cpu(n,n*phase[source]/1185,f"Kaggle CPU job {source} per frame")
    if i in (483,484,1102):return cpu(0,cpu_start,"script startup proxy")
    if fn=="frame_dino/run_dino.py":
        act,ds,c,part=w[1:]
        n=dino[ds,c,part]
        if act=="verify":return cpu(n)
        return ("det",n,n*prev[452 if ds=="tum" else 453]/datasets[ds],"K2 wall clock per frame, five queries")
    if fn in ("frame_stage/run_stage.py","frame_mix/run_mix.py","frame_one/run_one.py"):
        act,ds,c,part,m=w[1:]
        n=parts[ds,c,part,m]
        if act=="verify":return cpu(n)
        if fn.startswith("frame_stage"):
            n-=int(c==box and part=="k2") # one finished probe for each model
            return gpu("stage",n,n*rate(ds,c,m,"r1",case),m,"paired R1 global + local, includes review")
        if fn.startswith("frame_one"):
            return gpu("one",n,n*direct_cost(ds,c,"R1-"+m),m,"single R1 wall time from task logs")
        per=direct_cost(ds,c,"R4-"+m)+local_s(ds,c,"R4-"+m)
        return gpu("mixed",n,n*per,m,"global R4 + grouped R4 from estimated candidate pools")
    if fn=="frame_mix/lookup.py":
        ds,c=w[1:3]
        return cpu(sum(n_part(ds,c,p) for p in ["equal","rest","shuffle","k2"]))
    if fn=="frame_one/assess.py":
        ds,c,part=w[1:4]
        terms=dict(base=["k2"],shuffle=["k2","shuffle"],equal=["k2","equal"],all=["k2","shuffle","rest","equal"])
        return cpu(sum(n_part(ds,c,p) for p in terms[part]))
    if fn=="local_compare/run.py":
        ds=w[2].split('-')[0]; n=60 if ds=="box" else datasets[ds]
        if w[1]!="execute":return cpu(n,prev[22 if w[1]=="prepare" else 24]*n/6,"jobs 22 and 24 per input")
        if ds=="box":
            sec=n*sum(local_s("ego",box,"R4-"+m) for m in "QG")
        else:
            sec=sum(n_part(ds,c,"k2")*sum(local_s(ds,c,f+"-"+m) for f in ("R3","R4") for m in "QG") for c in clips[ds])
        return gpu("local",n,sec,"QG","R3 and R4 grouped calls, box only R4")
    if fn in ("stage_lookup/lookup.py","stage_lookup/frame_cases.py"):
        ds=w[1].split('-')[0];m=w[1].split('-')[-2];n=datasets[ds]
        job=(439 if m=="Q" else 441)+(0 if "--save" in w else 1)
        return cpu(n,prev[job]*n/6,"staged lookup jobs 439-442 per frame, conservative")
    if fn=="r5_storage/check.py":return cpu(datasets[w[1].split('-')[0]])
    if fn in ("stage_v2.py","r5_storage/run.py"):
        ds=w[2].split('-')[0];m=w[2].split('-')[-2];n=datasets[ds]
        return gpu("r5",n,n*rate(ds,None,m,w[1],case),m if w[1]!="D" else "D","TUM R5 stage, no OCR or R1")
    raise ValueError(row)

cases=("short","base","clip","busy")
rows=[]
for job in jobs[476:]:
    per={k:cost(job,k) for k in cases}
    tag,n,s,model=per["base"]
    assert s>0 and n>=0
    rows.append(dict(number=int(job["number"]),category=section(tag),kind=tag,resource="CPU" if tag=="cpu" else "GPU",
                frames=n,**{case+"_h":round(per[case][2]/3600,7) for case in cases},basis=model,command=job["command"]))
assert len(rows)==1378 and len({r["number"] for r in rows})==1378
def fold(k):return [r for r in rows if r["kind"]==k]
for k,expected in {"stage":37922,"one":32704,"mixed":33724,"det":16352,"direct":1425,"r5":12600}.items():
    assert sum(r['frames'] for r in fold(k))==expected,(k,sum(r["frames"] for r in fold(k)))
write_table("engineering-hours.tsv",rows)
category={}
for k in ["stage","r5","one","mixed","local","direct","det","cpu"]:
    items=fold(k)
    category[k]=dict(name=section(k),jobs=len(items),**{case:sum(r[case+"_h"] for r in items) for case in cases})
print("uptime",uptime,active/3600,elapsed/3600)
for k,v in category.items():print(k,v["jobs"],*(round(v[c],2) for c in cases))
print('rate seconds',[(m,round(meanrate(T,m,'r1'),1),round(stage["ego",box,m]["r1"],1)) for m in "QG"])
print('base Gemma R1 h',sum(r["base_h"] for r in fold("stage") if r["command"].endswith(" G")))
print('largest',[(r['number'],round(r['base_h'],2)) for r in sorted(rows,key=lambda r:-r['base_h'])[:5]])
print('long',sum(r['base_h']>12 for r in rows),'stage over12h',sum(r['base_h']>12 for r in fold('stage')))
cpu=category["cpu"]["base"]
def days(gpu,pc=24,h=0,speed=1):
    return cpu/(pc*uptime)+gpu/(pc*uptime+h*speed/7)
res=[]
for case in cases:
    hours=sum(v[case] for v in category.values())
    gpu=hours-cpu
    print(case,'hours',round(hours,1),'days',*(round(days(gpu,24,h,s),1) for h,s in [(0,0),(24,.7),(24,1),(24,1.3),(30,1)]))
    for pc in (24,16,12):
        for h,speed in [(0,0),(10,1),(12,1),(24,.7),(24,1),(24,1.3),(30,1)]:
            res.append(dict(case=case,pc_daily_hours=pc,pc_efficiency=round(uptime,6),effective_L4_hours_week=h,
                            pc_equivalent_per_L4_hour=speed,wall_days=round(days(gpu,pc,h,speed),1)))
write_table("scenarios.tsv",res)
capacity=[]
for case in cases:
    scores=[r[case+"_h"] for r in fold('stage')]
    gpu=sum(v[case] for v in category.values())-cpu
    on_l4=gpu*(24/7)/(24*uptime+24/7)
    for cap in [6,8,10,12]:
        fits=[x for x in scores if x<=cap]
        capacity.append(dict(case=case,session_h=cap,whole_jobs=len(fits),whole_hours=round(sum(fits),2),
                  offload_needed_pc_h=round(on_l4,2),no_split_best_days=round((gpu+cpu-min(on_l4,sum(fits)))/(24*uptime),2),
                  over_cap_stage=len(scores)-len(fits),over_cap_all=sum(r[case+"_h"]>cap for r in rows)))
write_table("sharding.tsv",capacity)
summary=dict(baseline="89ca9dfaa62dc8f3375539816b03364e0fa189ae",jobs=len(rows),uptime=uptime,
             measured_hours=active/3600,calendar_hours=elapsed/3600,category=category,
             cpu_check_seconds=cpu_per,startup=startup,local_s_per_pair=lgroup,
             pc472h=prev[472]/3600,pc472attempts=sum(sum(v.values())*n_part('tum',c,'k2') for c,v in tbase.items())/3600,
             pilot_R1_seconds={m:meanrate(T,m,'r1') for m in "QG"},
             pilot_R5_seconds={m:sum(meanrate(T,m,k) for k in ['D','propose','verify']) for m in "QG"},
             expensive_stage_seconds={m:sum(r["base_h"]*3600 for r in fold("stage") if r["command"].endswith(" "+m)) for m in "QG"})
(HERE/'calibration.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding='utf8')
