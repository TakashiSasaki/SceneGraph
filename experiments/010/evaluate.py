import json,collections,hashlib
from pathlib import Path
H=Path(__file__).resolve().parent;B=H.parent/'003';neg=[json.loads(s) for s in (H.parent/'009/negatives.jsonl').read_text().splitlines()];result=[];counts=collections.defaultdict(collections.Counter);paired=collections.Counter()
for x in neg:
 i=x['image_id']
 for swap in (0,1):
  for reverse in (0,1):
   for style,folder in [('neutral','runs'),('contrast','runs'),('alt','runs-alt')]:
    file_style='neutral' if style=='alt' else style;p=H/folder/f'{i}-{swap}-{reverse}-{file_style}';r=json.loads(p.with_suffix('.json').read_text());q=json.loads(p.with_suffix('.request.json').read_text());v=json.loads(p.with_suffix('.response.txt').read_text());assert hashlib.sha256((B/'images'/(i+'.jpg')).read_bytes()).hexdigest()==q['image_sha256'] and q['cache_prompt'] is False;answer=r.get('answer','failed');counts[(style,str(reverse),str(swap))][answer]+=1;counts[('cache',)][str(v.get('usage',{}).get('prompt_tokens_details',{}).get('cached_tokens','missing'))]+=1;result.append({'id':i,'predicate':x['predicate'],'swap':swap,'reverse':reverse,'style':style,'answer':answer,'seconds':r.get('seconds')})
for style in ('neutral','alt','contrast'):
 for rev in (0,1):
  for x in neg:
   rr=[r['answer'] for r in result if r['id']==x['image_id'] and r['style']==style and r['reverse']==rev];paired[(style,str(rev),'same' if rr[0]==rr[1] else 'changed')]+=1
summary={'counts':{'/'.join(k):dict(v) for k,v in counts.items()},'id_pair_agreement':{'/'.join(k):v for k,v in paired.items()},'per_request':result};(H/'analysis.json').write_text(json.dumps(summary,indent=2),encoding='utf8');print(json.dumps({k:v for k,v in summary.items() if k!='per_request'},indent=2))
