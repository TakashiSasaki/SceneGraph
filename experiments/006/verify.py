import json,hashlib,collections
from pathlib import Path
H=Path(__file__).resolve().parent;B=H.parent/'003';imgs=[json.loads(x) for x in (B/'images.jsonl').read_text(encoding='utf8').splitlines()];gt={x['id']:x for x in map(json.loads,(B/'annotations.jsonl').read_text(encoding='utf8').splitlines())};c=collections.Counter()
for x in imgs:
 i=x['id'];raw=(B/x['path']).read_bytes();assert hashlib.sha256(raw).hexdigest()==x['sha256'];d=json.loads((B/'runs/dino'/(i+'.json')).read_text());expected=[{'id':n['id'],'label':n['label'],'bbox':[max(0.,min(1.,v)) if -0.0001<=v<=1.0001 else v for v in n['bbox']]} for n in d['nodes'][:2]]
 for mode in ('oracle_numeric','oracle_overlay','dino_numeric','dino_overlay'):
  prefix=H/'runs'/(i+'-'+mode);r=json.loads(prefix.with_suffix('.json').read_text());q=json.loads(prefix.with_suffix('.request.json').read_text());response=json.loads(prefix.with_suffix('.response.txt').read_text());assert q['source_image_sha256']==x['sha256'] and q['cache_prompt'] is False
  if mode.startswith('oracle_'):assert sorted((n['label'],n['bbox']) for n in q['given_nodes'])==sorted((gt[i][s]['label'],gt[i][s]['bbox']) for s in ('subject','object'))
  else:assert q['given_nodes']==expected
  if mode.endswith('_overlay'):
   assert hashlib.sha256((H/'overlay'/(i+'-'+mode+'.jpg')).read_bytes()).hexdigest()==q['image_sha256'];assert '"bbox"' not in q['prompt']
  else:assert q['image_sha256']==x['sha256']
  c[mode+':'+r['status']]+=1;c['cached:'+str(response.get('usage',{}).get('prompt_tokens_details',{}).get('cached_tokens','missing'))]+=1
(H/'verification.json').write_text(json.dumps(dict(c),indent=2),encoding='utf8');print(dict(c))
