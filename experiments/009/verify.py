import json,hashlib,collections
from pathlib import Path
H=Path(__file__).resolve().parent;B=H.parent/'003';cfg=json.loads((B/'config.json').read_text());old=[json.loads(s) for s in (H/'groups.jsonl').read_text().splitlines()];new=[json.loads(s) for s in (H/'groups-oracle-random.jsonl').read_text().splitlines()];counts=collections.Counter()
for folder,gs,scope in [('runs',old,'all'),('runs-oracle-random',new,'oracle')]:
 for j,g in enumerate(gs):
  if scope=='oracle' and g['source']!='oracle':continue
  assert hashlib.sha256((B/g['image_path']).read_bytes()).hexdigest()==g['image_sha256']
  if g['source']=='qwen':
   previous=json.loads((H.parent/'004/runs/direct1536'/(g['image_id']+'-direct.json')).read_text());assert all(n in previous['graph']['nodes'][:4] for n in g['nodes'])
  nodes=[{'id':n['id'],'label':n['label'],'bbox':[round(v,5) for v in n['bbox']]} for n in g['nodes']]
  for tag in ['list']+[p+str(d) for p in cfg['predicates'] for d in (0,1)]:
   p=H/folder/f'{j:04d}-{tag}';q=json.loads(p.with_suffix('.request.json').read_text());r=json.loads(p.with_suffix('.json').read_text());v=json.loads(p.with_suffix('.response.txt').read_text());assert q['image_sha256']==g['image_sha256'] and q['given_nodes']==nodes and q['cache_prompt'] is False and r['group_index']==j;counts[folder+':'+r['status']]+=1;counts['cached:'+str(v.get('usage',{}).get('prompt_tokens_details',{}).get('cached_tokens','missing'))]+=1
(H/'verification.json').write_text(json.dumps(dict(counts),indent=2),encoding='utf8');print(dict(counts))
