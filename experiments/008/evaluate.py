import json,sys,collections,statistics
from pathlib import Path
H=Path(__file__).resolve().parent;B=H.parent/'003';sys.path.insert(0,str(B));from evaluate import score
ims=[json.loads(s) for s in (B/'images.jsonl').read_text(encoding='utf8').splitlines()];gts={r['id']:r for r in map(json.loads,(B/'annotations.jsonl').read_text(encoding='utf8').splitlines())};groups=[json.loads(s) for s in (H/'groups.jsonl').read_text(encoding='utf8').splitlines()];per=[]
for image in ims:
 ident=image['id'];gt=gts[ident];row={'id':ident,'group':gt['group'],'methods':{}}
 for source in ('oracle','dino'):
  for subset in (['2'] if source=='oracle' else ['2','3','4','all']):
   gg=[(j,g) for j,g in enumerate(groups) if g['image_id']==ident and g['source']==source and (subset=='all' or g['count']==int(subset))]
   for mode in ('full','crop'):
    nodes={};edges=[];status=collections.Counter();seconds=0;prepare=0
    for j,g in gg:
     for n in g['nodes']:nodes[n['id']]=n
     f=H/'runs'/f'{j:04d}-{mode}.json'
     if not f.exists():status['not_run']+=1;continue
     r=json.loads(f.read_text(encoding='utf8'));status[r['status']]+=1;seconds+=r.get('seconds',0);prepare+=r.get('prepare_seconds',0)
     if r['status']=='ok':edges.extend(r['edges'])
    graph={'nodes':list(nodes.values()),'edges':edges};both,hit,details=score(graph,gt);relaxed=hit
    if not hit and gt['predicate']=='on' and gt['object']['label'] in ('bicycle','horse'):
     alt={'nodes':graph['nodes'],'edges':[dict(e,predicate='on') if e['predicate']=='riding' else e for e in edges]};relaxed=score(alt,gt)[1]
    row['methods'][f'{source}-{subset}-{mode}']={'candidate_both':both,'hit':hit,'relaxed_hit':relaxed,'details':details,'groups':len(gg),'statuses':dict(status),'edges':len(edges),'request_seconds':seconds,'prepare_seconds':prepare}
 per.append(row)
summary={};paired={}
for name in per[0]['methods']:
 rr=[r['methods'][name] for r in per];statuses=collections.Counter()
 for x in rr:statuses.update(x['statuses'])
 summary[name]={'n':len(rr),'eligible_images':sum(x['groups']>0 for x in rr),'hit':sum(x['hit'] for x in rr),'relaxed_hit':sum(x['relaxed_hit'] for x in rr),'candidate_both':sum(x['candidate_both'] for x in rr),'statuses':dict(statuses),'request_count':sum(x['groups'] for x in rr),'median_image_request_seconds':statistics.median(x['request_seconds'] for x in rr),'total_request_seconds':sum(x['request_seconds'] for x in rr),'groups':{g:sum(r['methods'][name]['hit'] for r in per if r['group']==g) for g in ['holding','person_on','wearing','object_on']}}
for source,subsets in [('oracle',['2']),('dino',['2','3','4','all'])]:
 for sub in subsets:
  a=f'{source}-{sub}-crop';b=f'{source}-{sub}-full';c=collections.Counter((r['methods'][a]['hit'],r['methods'][b]['hit']) for r in per);paired[f'{source}-{sub}']={'both':c[True,True],'crop_only':c[True,False],'full_only':c[False,True],'neither':c[False,False]}
(H/'analysis.json').write_text(json.dumps({'summary':summary,'paired':paired,'per_image':per},indent=2),encoding='utf8');print(json.dumps({'summary':summary,'paired':paired},indent=2))
