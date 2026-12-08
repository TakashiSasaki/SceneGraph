import base64,hashlib,json,socket,subprocess,threading,time,traceback
from pathlib import Path
import requests
H=Path(__file__).resolve().parent;ROOT=H.parents[1];BASE=ROOT/'experiments/003';OUT=H/'runs-oracle-random';OUT.mkdir(exist_ok=True);cfg=json.loads((BASE/'config.json').read_text());groups=[json.loads(s) for s in (H/'groups-oracle-random.jsonl').read_text(encoding='utf8').splitlines()];model=ROOT/'.local/weights/qwen-4b/Qwen3VL-4B-Instruct-Q4_K_M.gguf';proj=ROOT/'.local/weights/qwen-4b/mmproj-Qwen3VL-4B-Instruct-F16.gguf';exe=Path('C:/LocalLLM/bin/b12751-cuda12.4/llama-server.exe');manifest=json.loads((ROOT/'experiments/001/results/qwen-4b/model.json').read_text())
def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for x in iter(lambda:f.read(8*1024*1024),b''):h.update(x)
 return h.hexdigest()
for f in manifest['files']:assert digest(model.parent/f['name'])==f['sha256']
ids=['n'+str(i) for i in range(1,13)];predicates=cfg['predicates'];edge={'type':'object','properties':{'subject_id':{'type':'string','enum':ids},'predicate':{'type':'string','enum':predicates},'object_id':{'type':'string','enum':ids}},'required':['subject_id','predicate','object_id'],'additionalProperties':False};schema={'type':'object','properties':{'edges':{'type':'array','items':edge,'maxItems':12}},'required':['edges'],'additionalProperties':False}
prompt=('Identify visible relationships among the listed objects in the image. Each object is identified by its ID, class label and normalized xyxy bounding box. Only use the listed IDs; never connect an ID to itself. Return all visible relations, checking both directions. Use these exact labels: holding = a person physically holding an object with their hand; wearing = a person wearing an object on their body; riding = a person riding a bicycle or animal; on = the subject is physically on or supported by the object. Return only relations supported by the image; if no relation is visible return an empty list. Multiple labels can apply only when visibly supported. Objects: ')
sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1];sock.close();cmd=[str(exe),'-m',str(model),'--mmproj',str(proj),'-ngl','99','-c','4096','-np','1','--host','127.0.0.1','--port',str(port),'--no-webui'];(OUT/'config.json').write_text(json.dumps({'cmd':cmd,'runtime_sha256':digest(exe),'model_manifest':manifest,'schema':schema,'prompt':prompt,'max_tokens':384,'temperature':0,'seed':20261208,'cache_prompt':False,'input_scope':'oracle gets selected endpoint GT nodes; dino gets detector nodes only; predicate/GT group never supplied'},indent=2),encoding='utf8');log=(OUT/'server.log').open('wb');proc=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));t0=time.monotonic();stop=threading.Event();samples=[]
def monitor():
 while not stop.is_set():
  try:
   r=subprocess.run(['nvidia-smi','--query-gpu=memory.used,utilization.gpu','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=4,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));samples.append({'monotonic':time.monotonic(),'gpu':r.stdout.strip()})
  except Exception as e:samples.append({'monotonic':time.monotonic(),'error':str(e)})
  stop.wait(2)
thread=threading.Thread(target=monitor,daemon=True);thread.start()
try:
 url=f'http://127.0.0.1:{port}'
 while True:
  if proc.poll() is not None:raise RuntimeError('server exited')
  try:
   if requests.get(url+'/health',timeout=2).status_code==200:break
  except requests.RequestException:pass
  if time.monotonic()-t0>180:raise TimeoutError('startup')
  time.sleep(.5)
 (OUT/'startup.json').write_text(json.dumps({'seconds':time.monotonic()-t0,'props':requests.get(url+'/props').json()},indent=2),encoding='utf8');completed=0
 for index,g in enumerate(groups):
  if g['source']!='oracle':continue
  path=BASE/g['image_path'];raw=path.read_bytes();imgsha=hashlib.sha256(raw).hexdigest();assert imgsha==g['image_sha256'];nodes=g['nodes'];clean=[{'id':n['id'],'label':n['label'],'bbox':[round(v,5) for v in n['bbox']]} for n in nodes]
  tasks=[('list',None,None)]+[(pred,direction,None) for pred in predicates for direction in (0,1)]
  for task,direction,_ in tasks:
   if task=='list':
    instruction=prompt+json.dumps(clean,separators=(',',':'));out_schema=schema;limit=384;tag='list'
   else:
    a,b=(clean[0],clean[1]) if direction==0 else (clean[1],clean[0]);tag=task+str(direction);instruction=('Given this image, determine whether the stated relation is visibly supported. Answer yes, no, or uncertain. Only answer yes when visibly supported. Bounding boxes are normalized xyxy. Subject: '+json.dumps(a,separators=(',',':'))+' Object: '+json.dumps(b,separators=(',',':'))+' Relation: '+task+'. Definitions: holding = a person physically holding an object with their hand; wearing = a person wearing an object on their body; riding = a person riding a bicycle or animal; on = the subject is physically on or supported by the object.');out_schema={'type':'object','properties':{'answer':{'type':'string','enum':['yes','no','uncertain']}},'required':['answer'],'additionalProperties':False};limit=32
   req={'model':'local','messages':[{'role':'user','content':[{'type':'image_url','image_url':{'url':'data:image/jpeg;base64,'+base64.b64encode(raw).decode()}},{'type':'text','text':instruction}]}],'temperature':0,'seed':20261208,'max_tokens':limit,'cache_prompt':False,'response_format':{'type':'json_schema','json_schema':{'name':'relation','schema':out_schema}}};prefix=OUT/f'{index:04d}-{tag}';saved={k:v for k,v in req.items() if k!='messages'};saved.update({'group_index':index,'image_sha256':imgsha,'prompt':instruction,'given_nodes':clean});prefix.with_suffix('.request.json').write_text(json.dumps(saved,indent=2),encoding='utf8');result={'group_index':index,'task':task,'direction':direction,'status':'failed'};t=time.perf_counter()
   try:
    response=requests.post(url+'/v1/chat/completions',json=req,timeout=180);result['seconds']=time.perf_counter()-t;prefix.with_suffix('.response.txt').write_text(response.text,encoding='utf8');response.raise_for_status();payload=response.json();choice=payload['choices'][0];obj=json.loads(choice['message']['content']);assert choice.get('finish_reason')=='stop'
    if task=='list':
     edges=obj['edges'];node_ids={n['id'] for n in nodes};assert len(edges)<=12 and all(e['subject_id'] in node_ids and e['object_id'] in node_ids and e['subject_id']!=e['object_id'] and e['predicate'] in predicates for e in edges);result['edges']=edges
    else:assert obj['answer'] in ('yes','no','uncertain');result['answer']=obj['answer']
    result.update({'status':'ok','usage':payload.get('usage'),'timings':payload.get('timings')})
   except Exception:result['error']=traceback.format_exc()
   prefix.with_suffix('.json').write_text(json.dumps(result,indent=2),encoding='utf8');completed+=1
   if completed%25==0:print(completed,'/',len(groups)*9,'group',index,flush=True)

finally:
 stop.set();thread.join(timeout=6);(OUT/'gpu-samples.json').write_text(json.dumps(samples,indent=2),encoding='utf8')
 if proc.poll() is None:
  proc.terminate()
  try:proc.wait(timeout=15)
  except subprocess.TimeoutExpired:proc.kill();proc.wait()
 log.close()
