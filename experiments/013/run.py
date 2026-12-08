import base64,hashlib,json,os,socket,subprocess,sys,threading,time,traceback
from pathlib import Path
import requests
H=Path(__file__).resolve().parent;ROOT=H.parents[1];B=ROOT/'experiments/003';smoke='--smoke' in sys.argv;OUT=H/('runs/smoke' if smoke else 'runs/gemma');OUT.mkdir(parents=True,exist_ok=True);cfg=json.loads((B/'config.json').read_text());classes=cfg['classes'];manifest=json.loads((H/'model.json').read_text());model=Path(manifest['model']['location']);proj=ROOT/'.local/weights/gemma4-e4b/mmproj-F16.gguf';exe=ROOT/'.local/runtime/b13056/llama-server.exe'
def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for x in iter(lambda:f.read(8*1024*1024),b''):h.update(x)
 return h.hexdigest()
assert digest(model)==manifest['model']['sha256'] and digest(proj)==manifest['projector']['sha256'];obj={'type':'object','properties':{'label':{'type':'string','enum':classes},'box_2d':{'type':'array','items':{'type':'integer'},'minItems':4,'maxItems':4}},'required':['label','box_2d'],'additionalProperties':False};schema={'type':'object','properties':{'objects':{'type':'array','items':obj,'maxItems':12}},'required':['objects'],'additionalProperties':False};prompt=('Detect visible objects in this image. Only use these labels: '+', '.join(classes)+'. Return at most 12 distinct visible objects. For each provide its label and box_2d as integers [ymin,xmin,ymax,xmax] normalized to 0-1000 relative to the original image. Return an empty array if uncertain.');records=[{'id':'smoke-prior-image','path':str(ROOT/'experiments/001/images/openimages/71c3ba0d76771bd1.jpg'),'absolute':True}] if smoke else [json.loads(s) for s in (B/'images.jsonl').read_text(encoding='utf8').splitlines()];sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1];sock.close();cmd=[str(exe),'-m',str(model),'--mmproj',str(proj),'-ngl','99','--reasoning','off','-c','4096','-np','1','--host','127.0.0.1','--port',str(port),'--no-webui','-lv','4'];(OUT/'config.json').write_text(json.dumps({'cmd':cmd,'model':manifest,'exe_sha256':digest(exe),'schema':schema,'prompt':prompt,'seed':20261208,'temp':0,'max_tokens':1536,'cache_prompt':False,'ground_truth_used':False},indent=2),encoding='utf8');log=(OUT/'server.log').open('wb');proc=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));stop=threading.Event();samples=[];t0=time.monotonic()
def mon():
 while not stop.is_set():
  try:
   r=subprocess.run(['nvidia-smi','--query-gpu=memory.used,utilization.gpu','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=4,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));samples.append({'monotonic':time.monotonic(),'gpu':r.stdout.strip()})
  except Exception as e:samples.append({'error':str(e)})
  stop.wait(1)
th=threading.Thread(target=mon,daemon=True);th.start()
try:
 url=f'http://127.0.0.1:{port}'
 while time.monotonic()-t0<240:
  if proc.poll() is not None:raise RuntimeError('server exited')
  try:
   if requests.get(url+'/health',timeout=2).status_code==200:break
  except requests.RequestException:pass
  time.sleep(.5)
 else:raise TimeoutError('server startup')
 (OUT/'startup.json').write_text(json.dumps({'seconds':time.monotonic()-t0,'props':requests.get(url+'/props').json()},indent=2),encoding='utf8')
 for j,rec in enumerate(records):
  path=Path(rec['path']) if rec.get('absolute') else B/rec['path'];raw=path.read_bytes();image_sha=hashlib.sha256(raw).hexdigest();assert rec.get('sha256',image_sha)==image_sha
  req={'model':'local','messages':[{'role':'user','content':[{'type':'image_url','image_url':{'url':'data:image/jpeg;base64,'+base64.b64encode(raw).decode()}},{'type':'text','text':prompt}]}],'temperature':0,'seed':20261208,'max_tokens':1536,'cache_prompt':False,'response_format':{'type':'json_schema','json_schema':{'name':'objects','schema':schema}}};q={k:v for k,v in req.items() if k!='messages'};q.update({'prompt':prompt,'image_sha256':image_sha});prefix=OUT/rec['id'];prefix.with_suffix('.request.json').write_text(json.dumps(q,indent=2),encoding='utf8');out={'id':rec['id'],'image_sha256':image_sha,'status':'failed','nodes':[]};t=time.perf_counter()
  try:
   z=requests.post(url+'/v1/chat/completions',json=req,timeout=180);out['seconds']=time.perf_counter()-t;prefix.with_suffix('.response.txt').write_text(z.text,encoding='utf8');z.raise_for_status();v=z.json();choice=v['choices'][0];obj=json.loads(choice['message']['content']);assert choice['finish_reason']=='stop';nodes=[]
   for k,n in enumerate(obj['objects']):
    assert n['label'] in classes and len(n['box_2d'])==4;yy,xx,y2,x2=n['box_2d'];assert all(isinstance(a,int) and not isinstance(a,bool) and 0<=a<=1000 for a in (yy,xx,y2,x2)) and yy<y2 and xx<x2;nodes.append({'id':f'n{k+1}','label':n['label'],'bbox':[xx/1000,yy/1000,x2/1000,y2/1000]})
   assert len(nodes)<=12;out.update({'status':'ok','nodes':nodes,'usage':v.get('usage'),'finish_reason':choice['finish_reason'],'timings':v.get('timings')})
  except Exception:out['error']=traceback.format_exc()
  prefix.with_suffix('.json').write_text(json.dumps(out,indent=2),encoding='utf8');print(j+1,rec['id'],out['status'],len(out['nodes']),flush=True)
finally:
 stop.set();th.join(timeout=5);(OUT/'gpu-samples.json').write_text(json.dumps(samples,indent=2),encoding='utf8')
 if proc.poll() is None:
  proc.terminate()
  try:proc.wait(timeout=15)
  except subprocess.TimeoutExpired:proc.kill();proc.wait()
 log.close()
