import json,hashlib,collections
from pathlib import Path
H=Path(__file__).resolve().parent;B=H.parent/'003';imgs=[json.loads(s) for s in (B/'images.jsonl').read_text(encoding='utf8').splitlines()];cfg=json.loads((H/'runs/gemma/config.json').read_text(encoding='utf8'));counts=collections.Counter()
for x in imgs:
 i=x['id'];raw=(B/x['path']).read_bytes();assert hashlib.sha256(raw).hexdigest()==x['sha256'];p=H/'runs/gemma'/i;q=json.loads(p.with_suffix('.request.json').read_text(encoding='utf8'));r=json.loads(p.with_suffix('.json').read_text(encoding='utf8'));v=json.loads(p.with_suffix('.response.txt').read_text(encoding='utf8'));assert q['image_sha256']==r['image_sha256']==x['sha256'] and q['prompt']==cfg['prompt'] and q['cache_prompt'] is False
 if r['status']=='ok':
  nodes=json.loads(v['choices'][0]['message']['content'])['objects'];assert len(nodes)==len(r['nodes'])
  for a,b in zip(nodes,r['nodes']):
   yy,xx,y2,x2=a['box_2d'];assert a['label']==b['label'] and b['bbox']==[xx/1000,yy/1000,x2/1000,y2/1000]
 counts[r['status']]+=1;counts['cached:'+str(v.get('usage',{}).get('prompt_tokens_details',{}).get('cached_tokens','missing'))]+=1
(H/'verification.json').write_text(json.dumps(dict(counts),indent=2));print(dict(counts))
