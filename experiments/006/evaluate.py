import json,sys,collections,statistics
from pathlib import Path
H=Path(__file__).resolve().parent;BASE=H.parent/'003';sys.path.insert(0,str(BASE));from evaluate import score
imgs=[json.loads(s) for s in (BASE/'images.jsonl').read_text(encoding='utf8').splitlines()]; gt={x['id']:x for x in map(json.loads,(BASE/'annotations.jsonl').read_text(encoding='utf8').splitlines())};modes=['oracle_numeric','oracle_overlay','dino_numeric','dino_overlay'];rows=[]
for image in imgs:
 i=image['id'];row={'id':i,'group':gt[i]['group'],'methods':{}}
 for mode in modes:
  path=H/'runs'/(i+'-'+mode+'.json')
  if not path.exists():row['methods'][mode]={'status':'not_run','both':False,'hit':False};continue
  r=json.loads(path.read_text(encoding='utf8'));both,hit,detail=score(r['graph'],gt[i]);row['methods'][mode]={'status':r['status'],'both':both,'hit':hit,**detail,'edges':len(r['graph']['edges']) if r['graph'] else None,'seconds':r.get('seconds')}
 rows.append(row)
summary={}
for mode in modes:
 rr=[r['methods'][mode] for r in rows];times=[r['seconds'] for r in rr if r.get('seconds') is not None];summary[mode]={'n':len(rr),'hits':sum(r['hit'] for r in rr),'both_nodes':sum(r['both'] for r in rr),'status':dict(collections.Counter(r['status'] for r in rr)),'failure_reasons':dict(collections.Counter(r.get('reason','not_run') for r in rr if not r['hit'])),'empty_edges':sum(r.get('edges')==0 for r in rr),'median_seconds':statistics.median(times) if times else None,'groups':{g:sum(r['methods'][mode]['hit'] for r in rows if r['group']==g) for g in ['holding','person_on','wearing','object_on']}}
paired={}
for a,b in [('dino_overlay','dino_numeric'),('oracle_overlay','oracle_numeric'),('oracle_numeric','dino_numeric'),('oracle_overlay','dino_overlay')]:
 c=collections.Counter((r['methods'][a]['hit'],r['methods'][b]['hit']) for r in rows);paired[a+'_vs_'+b]={'both':c[True,True],'first_only':c[True,False],'second_only':c[False,True],'neither':c[False,False]}
(H/'analysis.json').write_text(json.dumps({'summary':summary,'paired':paired,'per_image':rows},indent=2),encoding='utf8');print(json.dumps({'summary':summary,'paired':paired},indent=2))
