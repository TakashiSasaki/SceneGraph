import json,hashlib,collections,itertools,math
from pathlib import Path
H=Path(__file__).resolve().parent;B=H.parent/'003';groups=[json.loads(s) for s in (H/'groups.jsonl').read_text(encoding='utf8').splitlines()];selections={r['id']:r for r in map(json.loads,(H/'selection.jsonl').read_text(encoding='utf8').splitlines())};manifest={r['id']:r for r in map(json.loads,(B/'images.jsonl').read_text(encoding='utf8').splitlines())};gts={r['id']:r for r in map(json.loads,(B/'annotations.jsonl').read_text(encoding='utf8').splitlines())};config=json.loads((H/'runs/config.json').read_text());counts=collections.Counter()
for j,g in enumerate(groups):
 i=g['image_id'];w,h=g['original_size'];x0,y0,x1,y1=g['crop_pixel_xyxy'];assert 0<=x0<x1<=w and 0<=y0<y1<=h
 for n,cn in zip(g['nodes'],g['crop_nodes']):
  assert n['id']==cn['id'] and n['label']==cn['label'];b=n['bbox'];expected=[(b[0]*w-x0)/(x1-x0),(b[1]*h-y0)/(y1-y0),(b[2]*w-x0)/(x1-x0),(b[3]*h-y0)/(y1-y0)];assert all(abs(a-b)<1e-10 for a,b in zip(expected,cn['bbox']));assert all(-1e-9<=x<=1+1e-9 for x in cn['bbox'])
 assert 2<=g['count']==len(g['nodes'])<=4;assert hashlib.sha256((B/g['image_path']).read_bytes()).hexdigest()==g['image_sha256']==manifest[i]['sha256'];assert hashlib.sha256((H/g['crop_path']).read_bytes()).hexdigest()==g['crop_sha256']
 if g['source']=='dino':
  allowed={x['id']:x for x in selections[i]['accepted']};assert all(n==allowed[n['id']] for n in g['nodes'])
 else:assert sorted((n['label'],n['bbox']) for n in g['nodes'])==sorted((gts[i][s]['label'],gts[i][s]['bbox']) for s in ('subject','object'))
 for mode in ('full','crop'):
  p=H/'runs'/f'{j:04d}-{mode}';q=json.loads(p.with_suffix('.request.json').read_text());r=json.loads(p.with_suffix('.json').read_text());resp=json.loads(p.with_suffix('.response.txt').read_text());nodes=g['nodes'] if mode=='full' else g['crop_nodes'];expected=[{'id':n['id'],'label':n['label'],'bbox':[round(v,5) for v in n['bbox']]} for n in nodes];assert q['given_nodes']==expected and q['prompt']==config['prompt']+json.dumps(expected,separators=(',',':'));assert q['image_sha256']==(g['image_sha256'] if mode=='full' else g['crop_sha256']);assert q['cache_prompt'] is False;counts[f"{g['source']}-{g['count']}-{mode}-{r['status']}"]+=1;counts['cached:'+str(resp.get('usage',{}).get('prompt_tokens_details',{}).get('cached_tokens','missing'))]+=1
(H/'verification.json').write_text(json.dumps(dict(counts),indent=2),encoding='utf8');print(json.dumps(dict(counts),indent=2))
