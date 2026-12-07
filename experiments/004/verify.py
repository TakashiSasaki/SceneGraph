import json,hashlib,collections
from pathlib import Path
p=Path('experiments/004'); imgs=[json.loads(s) for s in (p/'images.jsonl').read_text(encoding='utf8').splitlines()]; cnt=collections.Counter()
for x in imgs:
 i=x['id'];assert hashlib.sha256((p/x['path']).read_bytes()).hexdigest()==x['sha256'];d=json.loads((p/'runs/dino'/f'{i}.json').read_text())
 for variant,mode in [('direct1536','direct'),('cascade6','cascade'),('cascade6_prompt','cascade')]:
  q=p/'runs'/variant; result=json.loads((q/f'{i}-{mode}.json').read_text());request=json.loads((q/f'{i}-{mode}-request.json').read_text());response=json.loads((q/f'{i}-{mode}-response.txt').read_text());assert result['image_sha256']==request['image_sha256']==x['sha256'];assert request['cache_prompt'] is False
  if mode=='cascade':
   expected=[{'id':n['id'],'label':n['label'],'bbox':[max(0,min(1,v)) if -0.0001<=v<=1.0001 else v for v in n['bbox']]} for n in d['nodes'][:6]];assert request['given_nodes']==expected
  else:assert request['max_tokens']==1536 and request['given_nodes'] is None
  cnt[f'{variant}:{result["status"]}']+=1
  cnt['cached_tokens:'+str(response.get('usage',{}).get('prompt_tokens_details',{}).get('cached_tokens','missing'))]+=1
print(dict(cnt));(p/'verification.json').write_text(json.dumps(dict(cnt),indent=2),encoding='utf8')
