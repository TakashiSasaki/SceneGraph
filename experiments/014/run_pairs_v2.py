import argparse,base64,hashlib,json,socket,subprocess,time,traceback
from pathlib import Path
import requests
H=Path(__file__).resolve().parent;R=H.parents[1];pre=json.loads((H/'preflight.json').read_text(encoding='utf8'));pairs=[json.loads(s) for s in (H/'pairs.jsonl').read_text(encoding='utf8').splitlines()]
p=argparse.ArgumentParser();p.add_argument('--smoke',action='store_true');a=p.parse_args();OUT=H/('runs/pairs_smoke_v2' if a.smoke else 'runs/pairs_v2');OUT.mkdir(parents=True,exist_ok=True)
exe=R/'.local/runtime/b13056/llama-server.exe'; models={'qwen':(R/'.local/weights/qwen-4b/Qwen3VL-4B-Instruct-Q4_K_M.gguf',R/'.local/weights/qwen-4b/mmproj-Qwen3VL-4B-Instruct-F16.gguf'),'gemma':(Path('C:/LocalLLM/models/gemma-4-E4B-it-Q4_K_M.gguf'),R/'.local/weights/gemma4-e4b/mmproj-F16.gguf')}
def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(8388608),b''):h.update(b)
 return h.hexdigest()
assert sha(exe)==pre['runtime_sha256']
for f in pre['weights']:assert sha(Path(f['path']))==f['expected']
for pair in pairs:assert sha(H/pair['crop_path'])==pair['crop_sha256']
if a.smoke:pairs=pairs[:1]
desc='Describe the visible objects and their relationships in this image in plain English. Explain who does what to whom. If uncertain, say so; do not invent details.'
choice='Consider only the two supplied object candidates. Their boxes are normalized xyxy relative to this crop. Report all visible directed relations between them, considering both directions. Predicates are on, holding, wearing, riding. If none are supported, return an empty edges array. Do not guess. Candidates: '
extract='Extract directed relations supported explicitly by the description, mapped to the supplied candidate IDs. Predicates are on, holding, wearing, riding. Never infer facts absent from the description. If object identity is ambiguous or no relation is supported, return an empty edges array. Candidates: '
full_extract='Extract directed relations supported explicitly by the description, mapped to the supplied image candidate IDs. Predicates are on, holding, wearing, riding. Never infer facts absent from the description. If object identity is ambiguous or no relation is supported, return an empty edges array. Candidates: '
config={'description':desc,'choice':choice,'extract':extract,'full_extract':full_extract,'temperature':0,'seed':20261208,'max_tokens':4096,'context':8192,'cache_prompt':False,'smoke':a.smoke,'source':'pairs.jsonl, 004 predictions, full_image raw responses'};(OUT/'config.json').write_text(json.dumps(config,indent=2),encoding='utf8')
def schema(nodes):
 ids=[n['id'] for n in nodes];e={'type':'object','properties':{'subject_id':{'type':'string','enum':ids},'predicate':{'type':'string','enum':['on','holding','wearing','riding']},'object_id':{'type':'string','enum':ids}},'required':['subject_id','predicate','object_id'],'additionalProperties':False};return {'type':'object','properties':{'edges':{'type':'array','items':e,'maxItems':30}},'required':['edges'],'additionalProperties':False}
def launch(name):
 model,proj=models[name];s=socket.socket();s.bind(('127.0.0.1',0));port=s.getsockname()[1];s.close();url=f'http://127.0.0.1:{port}';cmd=[str(exe),'-m',str(model),'--mmproj',str(proj),'-ngl','99','--reasoning','off','-c','8192','-np','1','--host','127.0.0.1','--port',str(port),'--no-webui'];folder=OUT/'servers';folder.mkdir(exist_ok=True);log=(folder/f'{name}.log').open('ab');proc=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));start=time.monotonic()
 while True:
  if proc.poll() is not None:raise RuntimeError('server exited')
  try:
   if requests.get(url+'/health',timeout=2).status_code==200:break
  except requests.RequestException:pass
  if time.monotonic()-start>180:proc.terminate();log.close();raise TimeoutError('server start')
  time.sleep(.5)
 (folder/f'{name}.json').write_text(json.dumps({'cmd':cmd,'props':requests.get(url+'/props',timeout=10).json()},indent=2),encoding='utf8');return proc,log,url
def finish(proc,log):
 if proc.poll() is None:
  proc.terminate()
  try:proc.wait(timeout=15)
  except subprocess.TimeoutExpired:proc.kill();proc.wait()
 log.close()
def call(url,path,prompt,image=None,nodes=None,meta=None):
 if path.exists():return
 path.parent.mkdir(parents=True,exist_ok=True);content=[]
 if image is not None:content.append({'type':'image_url','image_url':{'url':'data:image/jpeg;base64,'+base64.b64encode(image).decode()}})
 content.append({'type':'text','text':prompt});req={'model':'local','messages':[{'role':'user','content':content}],'temperature':0,'seed':20261208,'max_tokens':4096,'cache_prompt':False}
 if nodes is not None:req['response_format']={'type':'json_schema','json_schema':{'name':'edges','schema':schema(nodes)}}
 out={'status':'failed','prompt':prompt,'request_settings':{k:v for k,v in req.items() if k!='messages'},'metadata':meta,'utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())};t=time.monotonic()
 try:
  res=requests.post(url+'/v1/chat/completions',json=req,timeout=240);out['http_status']=res.status_code;out['response_text']=res.text;res.raise_for_status();v=res.json();ch=v['choices'][0];out['finish_reason']=ch['finish_reason'];out['status']='ok' if ch['finish_reason']=='stop' else 'incomplete'
  if nodes is not None and out['status']=='ok':
   obj=json.loads(ch['message']['content']);ids={n['id'] for n in nodes};assert set(obj)=={'edges'} and all(set(e)=={'subject_id','object_id','predicate'} and e['subject_id'] in ids and e['object_id'] in ids and e['predicate'] in ('on','holding','wearing','riding') for e in obj['edges'])
 except Exception:out['status']='failed';out['error']=traceback.format_exc()
 out['seconds']=time.monotonic()-t;tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf8');tmp.replace(path);print(path.relative_to(OUT),out['status'],flush=True)
def answer(path):
 if not path.exists():return None
 v=json.loads(path.read_text(encoding='utf8'))
 if v['status']!='ok':return None
 return json.loads(v['response_text'])['choices'][0]['message']['content']
for model in models:
 proc,log,url=launch(model)
 try:
  for pair in pairs:
   raw=(H/pair['crop_path']).read_bytes();nodes=pair['crop_nodes'];key=pair['key'];meta={'pair':key,'crop_sha256':pair['crop_sha256']}
   call(url,OUT/'describe'/model/f'{key}.json',desc,raw,meta=meta)
   call(url,OUT/'choice'/model/f'{key}.json',choice+json.dumps(nodes,separators=(',',':')),raw,nodes,meta)
 finally:finish(proc,log)
for model in models:
 proc,log,url=launch(model)
 try:
  for source in models:
   for pair in pairs:
    key=pair['key'];sourcepath=OUT/'describe'/source/f'{key}.json';text=answer(sourcepath)
    if text is None:continue
    nodes=pair['crop_nodes'];call(url,OUT/'extract_pair'/f'{source}_to_{model}'/f'{key}.json',extract+json.dumps(nodes,separators=(',',':'))+'\nDescription: '+text,nodes=nodes,meta={'source':str(sourcepath.relative_to(H)),'source_sha256':sha(sourcepath)})
   ids=[r['id'] for r in pre['dataset']];ids=ids[:1] if a.smoke else ids
   for i in ids:
    sourcepath=H/'runs/full_image_v2'/source/f'{i}-description.json';text=answer(sourcepath)
    if text is None:continue
    nodes=json.loads((R/'experiments/004/runs/direct1536'/f'{i}-direct.json').read_text(encoding='utf8'))['graph']['nodes'];call(url,OUT/'extract_full'/f'{source}_to_{model}'/f'{i}.json',full_extract+json.dumps(nodes,separators=(',',':'))+'\nDescription: '+text,nodes=nodes,meta={'source':str(sourcepath.relative_to(H)),'source_sha256':sha(sourcepath)})
 finally:finish(proc,log)
if a.smoke:
 files=list(OUT.glob('describe/*/*.json'))+list(OUT.glob('choice/*/*.json'))+list(OUT.glob('extract_pair/*/*.json'));assert len(files)==8 and all(json.loads(x.read_text(encoding='utf8'))['status']=='ok' for x in files),'smoke failed'
