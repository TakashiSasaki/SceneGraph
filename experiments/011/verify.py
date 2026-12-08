import json,hashlib,collections,itertools
from pathlib import Path
H=Path(__file__).resolve().parent;B=H.parent/'003';groups=[json.loads(s) for s in (H/'groups.jsonl').read_text(encoding='utf8').splitlines()];images={r['id']:r for r in map(json.loads,(B/'images.jsonl').read_text(encoding='utf8').splitlines())};gt={r['id']:r for r in map(json.loads,(B/'annotations.jsonl').read_text(encoding='utf8').splitlines())};cfg=json.loads((H/'runs/config.json').read_text(encoding='utf8'));c=collections.Counter()
for j,g in enumerate(groups):
 assert hashlib.sha256((H/g['crop_path']).read_bytes()).hexdigest()==g['crop_sha256'];rec=images[g['id']];assert hashlib.sha256((B/rec['path']).read_bytes()).hexdigest()==g['source_sha256']==rec['sha256'];assert len(g['nodes'])==g['count']
 if g['source']=='oracle':
  t=gt[g['id']];assert sorted((n['label'],n['bbox']) for n in g['nodes'])==sorted((t[x]['label'],t[x]['bbox']) for x in ('subject','object'))
 else:
  orig=json.loads((H.parent/'004/runs/direct1536'/(g['id']+'-direct.json')).read_text(encoding='utf8'));assert all(n in orig['graph']['nodes'][:4] for n in g['nodes'])
 p=H/'runs'/f'{j:04d}';q=json.loads(p.with_suffix('.request.json').read_text(encoding='utf8'));r=json.loads(p.with_suffix('.json').read_text(encoding='utf8'));v=json.loads(p.with_suffix('.response.txt').read_text(encoding='utf8'));assert q['prompt']==cfg['prompt_template'].format(count=g['count']) and q['image_sha256']==g['crop_sha256'] and q['cache_prompt'] is False and 'response_format' not in q and q['group_index']==j;c[g['source']+':'+r['status']]+=1;c['cached:'+str(v.get('usage',{}).get('prompt_tokens_details',{}).get('cached_tokens','missing'))]+=1
(H/'verification.json').write_text(json.dumps(dict(c),indent=2),encoding='utf8');print(json.dumps(dict(c),indent=2))
