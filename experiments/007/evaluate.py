import json,sys,collections,statistics
from pathlib import Path
H=Path(__file__).resolve().parent;B=H.parent/'003';sys.path.insert(0,str(B));from evaluate import score
imgs=[json.loads(x) for x in (B/'images.jsonl').read_text(encoding='utf8').splitlines()];gt={r['id']:r for r in map(json.loads,(B/'annotations.jsonl').read_text(encoding='utf8').splitlines())};rows=[]
for img in imgs:
 i=img['id'];row={'id':i,'group':gt[i]['group'],'methods':{}}
 for name,p in [('qwen4',H/'runs/qwen4'/(i+'-direct.json')),('qwen3vl4b',H.parent/'004/runs/direct1536'/(i+'-direct.json'))]:
  if not p.exists():row['methods'][name]={'status':'not_run','hit':False,'both':False};continue
  r=json.loads(p.read_text(encoding='utf8'));both,hit,detail=score(r.get('graph'),gt[i]) if r['status']=='ok' else (False,False,{'reason':r['status']});row['methods'][name]={'status':r['status'],'hit':hit,'both':both,**detail,'seconds':r.get('wall_seconds')}
 rows.append(row)
summary={}
for name in ['qwen4','qwen3vl4b']:
 rr=[r['methods'][name] for r in rows];times=[r['seconds'] for r in rr if r.get('seconds') is not None];summary[name]={'n':len(rr),'hit':sum(r['hit'] for r in rr),'both':sum(r['both'] for r in rr),'status':dict(collections.Counter(r['status'] for r in rr)),'reasons':dict(collections.Counter(r.get('reason','not_run') for r in rr if not r['hit'])),'median_seconds':statistics.median(times) if times else None,'groups':{g:sum(r['methods'][name]['hit'] for r in rows if r['group']==g) for g in ['holding','person_on','wearing','object_on']}}
c=collections.Counter((r['methods']['qwen4']['hit'],r['methods']['qwen3vl4b']['hit']) for r in rows);paired={'both':c[True,True],'qwen4_only':c[True,False],'qwen3vl4b_only':c[False,True],'neither':c[False,False]};(H/'analysis.json').write_text(json.dumps({'summary':summary,'paired':paired,'per_image':rows},indent=2),encoding='utf8');print(json.dumps({'summary':summary,'paired':paired},indent=2))
