import json,itertools
from pathlib import Path
H=Path('experiments/009');B=Path('experiments/003');imgs=[json.loads(x) for x in (B/'images.jsonl').read_text(encoding='utf8').splitlines()];gt={x['id']:x for x in map(json.loads,(B/'annotations.jsonl').read_text(encoding='utf8').splitlines())};groups=[];neg=[]
for r in imgs:
 i=r['id'];t=gt[i];nodes=[{'id':'n1','label':t['subject']['label'],'bbox':t['subject']['bbox']},{'id':'n2','label':t['object']['label'],'bbox':t['object']['bbox']}];groups.append({'image_id':i,'source':'oracle','nodes':nodes,'image_path':r['path'],'image_sha256':r['sha256']})
 if t['group'] in ('wearing','object_on'):
  neg.append({'image_id':i,'subject_id':'n2','object_id':'n1','predicate':t['predicate'],'label':'no','reviewer':'assistant visual review of 003 gt-review sheets','note':'Reverse of visibly directed wearing/on. Visual review is provisional and not independent human annotation.'})
 q=json.loads((Path('experiments/004/runs/direct1536')/(i+'-direct.json')).read_text());assert q['status']=='ok'
 for a,b in itertools.combinations(q['graph']['nodes'][:4],2):groups.append({'image_id':i,'source':'qwen','nodes':[a,b],'image_path':r['path'],'image_sha256':r['sha256']})
(H/'groups.jsonl').write_text(''.join(json.dumps(g)+'\n' for g in groups),encoding='utf8');(H/'negatives.jsonl').write_text(''.join(json.dumps(g)+'\n' for g in neg),encoding='utf8');print(len(groups),len(neg))
