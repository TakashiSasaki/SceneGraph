import json,collections,statistics,sys
from pathlib import Path
H=Path(__file__).resolve().parent;B=H.parent/'003';sys.path.insert(0,str(B));from evaluate import score
G=[json.loads(s) for s in (H/'groups-oracle-random.jsonl').read_text(encoding='utf8').splitlines()];T={r['id']:r for r in map(json.loads,(B/'annotations.jsonl').read_text(encoding='utf8').splitlines())};N=[json.loads(s) for s in (H/'negatives.jsonl').read_text(encoding='utf8').splitlines()];modes=['list','atomic'];rs={};stats=collections.Counter();times=collections.defaultdict(float)
for j,g in enumerate(G):
 for method in modes:
  edges=[];tasks=['list'] if method=='list' else [p+str(d) for p in ('on','holding','wearing','riding') for d in (0,1)]
  for tag in tasks:
   f=H/('runs-oracle-random' if g['source']=='oracle' else 'runs')/f'{j:04d}-{tag}.json'
   if not f.exists():stats[method+':not_run']+=1;continue
   r=json.loads(f.read_text());stats[method+':'+r['status']]+=1;times[(g['image_id'],g['source'],method)]+=r.get('seconds',0)
   if r['status']!='ok':continue
   if method=='list':edges+=r['edges']
   elif r['answer']=='yes':
    n=g['nodes'];a,b=(n[0],n[1]) if r['direction']==0 else (n[1],n[0]);edges.append({'subject_id':a['id'],'predicate':r['task'],'object_id':b['id']})
  rs[j,method]=edges
rows=[]
for i in T:
 row={'id':i,'methods':{}}
 for source in ['oracle','qwen']:
  js=[j for j,g in enumerate(G) if g['image_id']==i and g['source']==source];nodes={n['id']:n for j in js for n in G[j]['nodes']}
  for method in modes:
   edges=[e for j in js for e in rs[j,method]];both,hit,detail=score({'nodes':list(nodes.values()),'edges':edges},T[i]);alt=[dict(e,predicate='on') if e['predicate']=='riding' and T[i]['predicate']=='on' and T[i]['object']['label'] in ('bicycle','horse') else e for e in edges];relaxed=score({'nodes':list(nodes.values()),'edges':alt},T[i])[1];row['methods'][source+'-'+method]={'hit':hit,'candidate_both':both,'relaxed_hit':relaxed,'seconds':times[i,source,method],'reason':detail['reason']}
 rows.append(row)
summary={}
for method in rows[0]['methods']:
 vals=[x['methods'][method] for x in rows];summary[method]={'n':len(vals),'hit':sum(x['hit'] for x in vals),'candidate_both':sum(x['candidate_both'] for x in vals),'relaxed_hit':sum(x['relaxed_hit'] for x in vals),'median_seconds_per_image':statistics.median(x['seconds'] for x in vals)}
neg=[]
for n in N:
 j=next(j for j,g in enumerate(G) if g['source']=='oracle' and g['image_id']==n['image_id']);target=T[n['image_id']];ns=G[j]['nodes'];sub=next(x['id'] for x in ns if x['bbox']==target['subject']['bbox'] and x['label']==target['subject']['label']);obj=next(x['id'] for x in ns if x['bbox']==target['object']['bbox'] and x['label']==target['object']['label']);result={'image_id':n['image_id'],'predicate':n['predicate']}
 for method in modes:result[method]=any(e['subject_id']==obj and e['object_id']==sub and e['predicate']==n['predicate'] for e in rs[j,method])
 tag=n['predicate']+('0' if ns[0]['id']==obj else '1');path=H/'runs-oracle-random'/f'{j:04d}-{tag}.json';z=json.loads(path.read_text()) if path.exists() else {};result['answer']=z.get('answer',z.get('status','not_run'));neg.append(result)
paired={}
for source in ['oracle','qwen']:
 c=collections.Counter((x['methods'][source+'-atomic']['hit'],x['methods'][source+'-list']['hit']) for x in rows);paired[source]={'both':c[True,True],'atomic_only':c[True,False],'list_only':c[False,True],'neither':c[False,False]}
out={'summary':summary,'statuses':dict(stats),'paired':paired,'negative_reviewed':{'n':len(neg),'atomic_yes':sum(x['atomic'] for x in neg),'list_emitted':sum(x['list'] for x in neg),'answers':dict(collections.Counter(x['answer'] for x in neg)),'rows':neg},'per_image':rows};(H/'analysis.json').write_text(json.dumps(out,indent=2),encoding='utf8');print(json.dumps({k:v for k,v in out.items() if k!='per_image'},indent=2))
