import hashlib, json, itertools, os, platform, subprocess
from pathlib import Path
H=Path(__file__).resolve().parent; R=H.parents[1]; B=R/'experiments/003'
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8388608),b''):h.update(b)
 return h.hexdigest()
images=[json.loads(x) for x in (B/'images.jsonl').read_text(encoding='utf8').splitlines()]
q=json.loads((R/'experiments/001/results/qwen-4b/model.json').read_text());g=json.loads((R/'experiments/013/model.json').read_text());files=[]
for x in q['files']:files.append((R/'.local/weights/qwen-4b'/x['name'],x['sha256']))
files.extend([(Path(g['model']['location']),g['model']['sha256']),(R/'.local/weights/gemma4-e4b'/g['projector']['name'],g['projector']['sha256'])])
weights=[{'path':str(p),'expected':expected,'actual':sha(p) if p.is_file() else None} for p,expected in files]
rows=[]
for x in images:
 p=B/x['path']; d=R/'experiments/004/runs/direct1536'/ (x['id']+'-direct.json');v=json.loads(d.read_text(encoding='utf8')); nodes=v['graph']['nodes']; pairs=len(list(itertools.combinations(nodes,2)));rows.append({'id':x['id'],'image_sha256':sha(p),'expected_sha256':x['sha256'],'status':v['status'],'nodes':len(nodes),'pairs':pairs,'candidate_sha256':sha(d)})
runtime=R/'.local/runtime/b13056/llama-server.exe'
report={'state':'preflight_only_no_inference','images':len(rows),'candidate_pairs':sum(r['pairs'] for r in rows),'weights':weights,'runtime_sha256':sha(runtime),'python':platform.python_version(),'dataset':rows,'estimated_model_calls':{'direct_and_full_descriptions':len(rows)*4,'crop_description_and_choice':sum(r['pairs'] for r in rows)*4,'text_extraction_full':len(rows)*4,'text_extraction_crops':sum(r['pairs'] for r in rows)*4},'notes':'Full/crop description reused between extractors. Counts exclude retries; candidate and model outputs are not ground truth.'}
report['checks_ok']=len(rows)==40 and all(r['image_sha256']==r['expected_sha256'] and r['status']=='ok' for r in rows) and all(x['actual']==x['expected'] for x in weights)
(H/'preflight.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps({k:v for k,v in report.items() if k not in ('dataset','weights')},ensure_ascii=False,indent=2))
if not report['checks_ok']:raise SystemExit(1)
