import argparse, base64, hashlib, json, socket, subprocess, time, traceback
from pathlib import Path
import requests
H=Path(__file__).resolve().parent; R=H.parents[1]; B=R/'experiments/003'; OUT=H/'runs/full_image_v2'
P=argparse.ArgumentParser();P.add_argument('--limit',type=int,default=0);P.add_argument('--smoke',action='store_true');A=P.parse_args()
if A.smoke: OUT=H/'runs/full_smoke_v3'
OUT.mkdir(parents=True,exist_ok=True)
exe=R/'.local/runtime/b13056/llama-server.exe'; pre=json.loads((H/'preflight.json').read_text(encoding='utf8'))
def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for chunk in iter(lambda:f.read(8388608),b''):h.update(chunk)
 return h.hexdigest()
assert pre['checks_ok'] and digest(exe)==pre['runtime_sha256']
for x in pre['weights']:assert digest(Path(x['path']))==x['expected']
for x in pre['dataset']:
 assert digest(B/'images'/f"{x['id']}.jpg")==x['expected_sha256']
 assert digest(R/'experiments/004/runs/direct1536'/f"{x['id']}-direct.json")==x['candidate_sha256']
models={'qwen':(R/'.local/weights/qwen-4b/Qwen3VL-4B-Instruct-Q4_K_M.gguf',R/'.local/weights/qwen-4b/mmproj-Qwen3VL-4B-Instruct-F16.gguf'),'gemma':(Path('C:/LocalLLM/models/gemma-4-E4B-it-Q4_K_M.gguf'),R/'.local/weights/gemma4-e4b/mmproj-F16.gguf')}
images=[json.loads(x) for x in (B/'images.jsonl').read_text(encoding='utf8').splitlines()]
if A.limit:images=images[:A.limit]
prompts={'direct':'Identify visible directed relationships between the supplied object candidates in the image. Candidate boxes are normalized xyxy in [0,1]. Use only IDs from the list. Return JSON {"edges":[{"subject_id":"...","predicate":"...","object_id":"..."}]}. Predicates: on, holding, wearing, riding. Return [] if none are visible. Avoid guessing. Candidates: ','description':'Describe visible objects and their relationships in this image in plain English. Include who does what to whom. If uncertain say so; do not invent details.'}
config={'prompts':prompts,'temperature':0,'seed':20261208,'max_tokens':4096,'context':8192,'cache_prompt':False,'runtime_sha256':digest(exe),'scope':'full image; common Qwen candidates for direct only; no GT','smoke':A.smoke,'limit':A.limit}
(OUT/'config.json').write_text(json.dumps(config,indent=2),encoding='utf8')
for name,(model,proj) in models.items():
 d=OUT/name;d.mkdir(exist_ok=True);sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1];sock.close()
 cmd=[str(exe),'-m',str(model),'--mmproj',str(proj),'-ngl','99','--reasoning','off','-c','8192','-np','1','--host','127.0.0.1','--port',str(port),'--no-webui']
 (d/'command.json').write_text(json.dumps(cmd,indent=2)); log=(d/'server.log').open('ab');proc=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));url=f'http://127.0.0.1:{port}';start=time.monotonic()
 try:
  while True:
   if proc.poll() is not None:raise RuntimeError('server exited')
   try:
    if requests.get(url+'/health',timeout=2).status_code==200:break
   except requests.RequestException:pass
   if time.monotonic()-start>180:raise TimeoutError('server startup')
   time.sleep(.5)
  (d/'props.json').write_text(json.dumps(requests.get(url+'/props',timeout=10).json(),indent=2),encoding='utf8')
  for rec in images:
   img=(B/rec['path']).read_bytes();nodes=json.loads((R/'experiments/004/runs/direct1536'/f"{rec['id']}-direct.json").read_text(encoding='utf8'))['graph']['nodes']
   for mode in ('direct','description'):
    path=d/f"{rec['id']}-{mode}.json"
    if path.exists():continue
    prompt=prompts[mode]+(json.dumps(nodes,separators=(',',':')) if mode=='direct' else '')
    req={'model':'local','messages':[{'role':'user','content':[{'type':'image_url','image_url':{'url':'data:image/jpeg;base64,'+base64.b64encode(img).decode()}},{'type':'text','text':prompt}]}],'temperature':0,'seed':20261208,'max_tokens':4096,'cache_prompt':False}
    if mode=='direct':
     edge={'type':'object','properties':{'subject_id':{'type':'string','enum':[n['id'] for n in nodes]},'predicate':{'type':'string','enum':['on','holding','wearing','riding']},'object_id':{'type':'string','enum':[n['id'] for n in nodes]}},'required':['subject_id','predicate','object_id'],'additionalProperties':False}
     schema={'type':'object','properties':{'edges':{'type':'array','items':edge,'maxItems':30}},'required':['edges'],'additionalProperties':False}
     req['response_format']={'type':'json_schema','json_schema':{'name':'edges','schema':schema}}
    record={'image_id':rec['id'],'image_sha256':rec['sha256'],'mode':mode,'prompt':prompt,'request_settings':{k:v for k,v in req.items() if k!='messages'},'status':'failed','timestamp_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())};t=time.monotonic()
    try:
     res=requests.post(url+'/v1/chat/completions',json=req,timeout=240);record['http_status']=res.status_code;record['response_text']=res.text;res.raise_for_status();v=res.json();record['finish_reason']=v['choices'][0]['finish_reason'];record['status']='ok' if record['finish_reason']=='stop' else 'incomplete'
     if mode=='direct' and record['status']=='ok':
      output=json.loads(v['choices'][0]['message']['content']);ids={n['id'] for n in nodes};assert set(output)=={'edges'} and all(set(e)=={'subject_id','predicate','object_id'} and e['subject_id'] in ids and e['object_id'] in ids and e['predicate'] in ('on','holding','wearing','riding') for e in output['edges'])
    except Exception:record['status']='failed';record['error']=traceback.format_exc()
    record['seconds']=time.monotonic()-t;tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8');tmp.replace(path);print(name,rec['id'],mode,record['status'],flush=True)
 finally:
  if proc.poll() is None:
   proc.terminate()
   try:proc.wait(timeout=15)
   except subprocess.TimeoutExpired:proc.kill();proc.wait()
  log.close()
