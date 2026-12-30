"""Offline timing breakdown for completed task records. No model execution."""
from pathlib import Path
from collections import Counter,defaultdict
import csv,hashlib,json,statistics
HERE=Path(__file__).resolve().parent
R=HERE.parents[2]/'experiments/016/runs'
def jl(f):
    with f.open(encoding="utf-8") as inp:
        for line in inp:
            if line.strip():yield json.loads(line)
def save(f,arr):
    with (HERE/f).open('w',encoding='utf-8-sig',newline='') as out:
        w=csv.DictWriter(out,fieldnames=list(arr[0]),delimiter='\t',lineterminator='\n')
        w.writeheader()
        w.writerows(arr)
def tail_period(s):
    # Exact periodic suffix. At least four full periods and at least 512 Unicode characters.
    for p in range(1,min(256,len(s)//4)+1):
        n=max(512,4*p)
        if len(s)>=n and s[-n+p:]==s[-n:-p]:
            return p
    return 0
obs=[]
gpu=[]
for run in ('tum-k2-v1','tum-staged-Q-v2','tum-staged-G-v2'):
    direct=run=='tum-k2-v1'
    d=R/run
    files={r['attempt_id']:r for r in jl(d/'artifacts.jsonl') if r['kind']=='raw'}
    by_gpu=defaultdict(list)
    for r in jl(d/'gpu.jsonl'):
        if r.get('values'):
            by_gpu[r['stage']].append(list(map(int,r['values'].split(','))))
    for stage,arr in by_gpu.items():
        gpu.append(dict(run=run,stage=stage,samples=len(arr),peak_MiB=max(a[0] for a in arr),
                        median_MiB=statistics.median(a[0] for a in arr),mean_GPU_pct=round(statistics.mean(a[1] for a in arr),3)))
    for a in jl(d/'attempts.jsonl'):
        if a['event']!='end':continue
        t=a['task_id'].split('/')
        if t[0] not in ['R1-Q','R1-G','zones','objects','r1-global','r1-local']:continue
        if t[0].startswith('r1-') and t[1] not in ('relationships','review'):continue
        model=t[0][-1] if direct else run.split('-')[2]
        info=files[a['attempt_id']]
        path=d/info['path']
        assert path==d/a['log_ref']/'response.bin'
        raw=path.read_bytes()
        assert hashlib.sha256(raw).hexdigest()==info['sha256']
        data=json.loads(raw)
        conf=json.loads((path.parent/'input.json').read_bytes())['settings']
        tt=data['timings']
        choice=data['choices'][0]
        tok=tt['predicted_n']
        assert tok==data['usage']['completion_tokens']
        assert conf['max_tokens']==4096
        assert (choice['finish_reason']=='length')==(a['outcome']=='truncated')==(tok==4096)
        gen=tt['predicted_ms']/1000
        pre=tt['prompt_ms']/1000
        repeat=tail_period(choice['message']['content']) if tok==4096 else None
        obs.append(dict(run=run,mode='single' if direct else 'staged',model=model,frame=t[-1],
                        step=t[0] if len(t)==2 or t[0] in ('objects','zones') else t[0]+'/'+t[1],outcome=a['outcome'],
                        seconds=round(a['duration_s'],6),prompt_s=round(pre,6),generation_s=round(gen,6),
                        other_s=round(a['duration_s']-pre-gen,6),prompt_tokens=tt['prompt_n'],tokens=tok,
                        finish=choice['finish_reason'],repeat_period_at_limit=repeat,
                        task=a['task_id'],attempt=a['attempt_id'],path=info['path'],sha256=info['sha256']))
def totals(obs):
    n=len(obs)
    cost=sum(r['seconds'] for r in obs)
    ts=[r['seconds'] for r in obs]
    tok=sum(r['tokens'] for r in obs)
    gen=sum(r['generation_s'] for r in obs)
    pre=sum(r['prompt_s'] for r in obs)
    cap=[r for r in obs if r['finish']=='length']
    rep=[r for r in cap if r['repeat_period_at_limit']]
    return dict(calls=n,ok=sum(r['outcome']=='ok' for r in obs),invalid=sum(r['outcome']=='invalid' for r in obs),
                at_limit=len(cap),repeat_at_limit=len(rep),total_s=round(cost,3),mean_s=round(cost/n,3),
                median_s=round(statistics.median(ts),3),tokens=tok,mean_tokens=round(tok/n,1),
                prompt_s=round(pre,3),gen_s=round(gen,3),other_s=round(cost-gen-pre,3),
                tokens_per_s=round(tok/gen,2),gen_pct=round(100*gen/cost,2),
                limit_seconds=round(sum(r['seconds'] for r in cap),3),
                limit_cost_pct=round(sum(r['seconds'] for r in cap)/cost*100,2),
                repeated_case_s=round(sum(r['seconds'] for r in rep),3))
summary=[]
per=[]
for mode in ('single','staged'):
    for m in 'QG':
        items=[r for r in obs if r['mode']==mode and r['model']==m]
        assert len({r['frame'] for r in items})==(1185 if mode=='single' else 6)
        for status in ['all','ok','invalid','truncated']:
            pick=items if status=='all' else [r for r in items if r['outcome']==status]
            if pick:summary.append(dict(mode=mode,model=m,status=status,**totals(pick)))
        if mode=='staged':
            for frame in sorted({r['frame'] for r in items}):
                clip=[r for r in items if r['frame']==frame]
                steps=Counter(r['step'].split('/')[0] for r in clip)
                per.append(dict(model=m,frame=frame,zones=steps['zones'],objects=steps['objects'],
                                full=steps['r1-global'],local=steps['r1-local'],**totals(clip)))
save('timings.tsv',summary)
save('staged-frames.tsv',per)
save('calls.tsv',obs)
save('gpu.tsv',gpu)
print(len(obs),'response hashes verified')
print(max(per,key=lambda r:r['total_s']))
