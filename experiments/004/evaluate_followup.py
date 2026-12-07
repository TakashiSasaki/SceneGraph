import json,sys,collections,statistics
from pathlib import Path
p=Path(__file__).resolve().parent
sys.path.insert(0,str(p.parent/'003'))
from evaluate import score
images=[json.loads(s) for s in (p/'images.jsonl').read_text(encoding='utf8').splitlines()]
gt={r['id']:r for r in map(json.loads,(p/'annotations.jsonl').read_text(encoding='utf8').splitlines())}
rows=[]; summary={}
for image in images:
 i=image['id']; row={'id':i,'group':gt[i]['group'],'methods':{}}
 for m,mode in [('direct1536','direct'),('cascade6','cascade'),('cascade6_prompt','cascade')]:
  f=p/'runs'/m/(i+'-'+mode+'.json')
  if not f.exists():row['methods'][m]={'status':'not_run','hit':False};continue
  r=json.loads(f.read_text(encoding='utf8'));both,hit,detail=score(r.get('graph'),gt[i]);row['methods'][m]={'status':r['status'],'both':both,'hit':hit,**detail,'seconds':r.get('wall_seconds'),'edges':len(r['graph']['edges']) if r.get('graph') else None}
 rows.append(row)
for m in ['direct1536','cascade6','cascade6_prompt']:
 rr=[r['methods'][m] for r in rows];summary[m]={'n':len(rr),'hit':sum(r['hit'] for r in rr),'both':sum(r.get('both',False) for r in rr),'status':dict(collections.Counter(r['status'] for r in rr)),'reasons':dict(collections.Counter(r.get('reason','not_run') for r in rr if not r['hit'])),'empty_edges':sum(r.get('edges')==0 for r in rr),'median_seconds':statistics.median([r['seconds'] for r in rr if r.get('seconds') is not None]) if any(r.get('seconds') is not None for r in rr) else None,'groups':{g:sum(r['methods'][m]['hit'] for r in rows if r['group']==g) for g in ['holding','person_on','wearing','object_on']}}
(p/'analysis.json').write_text(json.dumps({'summary':summary,'rows':rows},indent=2),encoding='utf8');print(json.dumps(summary,indent=2))
