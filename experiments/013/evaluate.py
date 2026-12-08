import json,sys,collections,statistics
from pathlib import Path
H=Path(__file__).resolve().parent;B=H.parent/'003';sys.path.insert(0,str(B));from evaluate import norm,iou,aliases
images=[json.loads(s) for s in (B/'images.jsonl').read_text(encoding='utf8').splitlines()];gt={r['id']:r for r in map(json.loads,(B/'annotations.jsonl').read_text(encoding='utf8').splitlines())};rows=[]
for rec in images:
 i=rec['id'];target=gt[i];row={'id':i,'group':target['group'],'targets':[target['subject']['label'],target['object']['label']],'methods':{}}
 for name,p in [('gemma',H/'runs/gemma'/(i+'.json')),('qwen',H.parent/'004/runs/direct1536'/(i+'-direct.json')),('dino',B/'runs/dino'/(i+'.json'))]:
  if not p.exists():row['methods'][name]={'status':'not_run','matched':0,'both':False,'sides':[False,False]};continue
  r=json.loads(p.read_text(encoding='utf8'));nodes=(r.get('graph') or {}).get('nodes',[]) if name=='qwen' else r.get('nodes',[]);nodes=nodes if r['status']=='ok' else [];sides=[];best=[]
  for side in ('subject','object'):
   matches=[(n['id'],iou(n['bbox'],target[side]['bbox'])) for n in nodes if norm(n['label'],aliases)==target[side]['label']];best.append(max([v for _,v in matches],default=0));sides.append([key for key,val in matches if val>=.5])
  both=any(a!=b for a in sides[0] for b in sides[1]);matched=2 if both else int(bool(sides[0] or sides[1]));seconds=r.get('seconds') if name=='gemma' else r.get('wall_seconds') if name=='qwen' else r.get('elapsed_seconds');row['methods'][name]={'status':r['status'],'matched':matched,'both':both,'sides':[bool(x) for x in sides],'best_iou':best,'matches':sides,'nodes':len(nodes),'seconds':seconds}
 rows.append(row)
summary={}
for name in ('gemma','qwen','dino'):
 rr=[x['methods'][name] for x in rows];byclass=collections.defaultdict(lambda:{'total':0,'matched':0})
 for row in rows:
  for label,hit in zip(row['targets'],row['methods'][name]['sides']):byclass[label]['total']+=1;byclass[label]['matched']+=hit
 summary[name]={'images':40,'target_instances':80,'matched':sum(x['matched'] for x in rr),'both_images':sum(x['both'] for x in rr),'statuses':dict(collections.Counter(x['status'] for x in rr)),'median_seconds':statistics.median(x['seconds'] for x in rr if x.get('seconds') is not None),'by_class':dict(byclass)}
paired={}
for other in ('qwen','dino'):
 c=collections.Counter((x['methods']['gemma']['both'],x['methods'][other]['both']) for x in rows);paired[other]={'both':c[True,True],'gemma_only':c[True,False],'other_only':c[False,True],'neither':c[False,False]}
(H/'analysis.json').write_text(json.dumps({'summary':summary,'paired':paired,'per_image':rows},indent=2),encoding='utf8');print(json.dumps({'summary':summary,'paired':paired},indent=2))
