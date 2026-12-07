import base64, hashlib, json, socket, subprocess, time, traceback
from pathlib import Path
import requests
from PIL import Image,ImageDraw,ImageFont
H=Path(__file__).resolve().parent;ROOT=H.parents[1];BASE=ROOT/'experiments/003';OUT=H/'runs';OUT.mkdir(exist_ok=True);OVER=H/'overlay';OVER.mkdir(exist_ok=True)
imgs=[json.loads(x) for x in (BASE/'images.jsonl').read_text(encoding='utf8').splitlines()];gts={x['id']:x for x in map(json.loads,(BASE/'annotations.jsonl').read_text(encoding='utf8').splitlines())};cfg=json.loads((BASE/'config.json').read_text());predicates=cfg['predicates'];model=ROOT/'.local/weights/qwen-4b/Qwen3VL-4B-Instruct-Q4_K_M.gguf';proj=ROOT/'.local/weights/qwen-4b/mmproj-Qwen3VL-4B-Instruct-F16.gguf';exe=Path('C:/LocalLLM/bin/b12751-cuda12.4/llama-server.exe')
def sha(b):return hashlib.sha256(b).hexdigest()
manifest=json.loads((ROOT/'experiments/001/results/qwen-4b/model.json').read_text())
for f in manifest['files']:assert sha((model.parent/f['name']).read_bytes())==f['sha256']
ids=['n'+str(i) for i in range(1,13)];edge={'type':'object','properties':{'subject_id':{'type':'string','enum':ids},'predicate':{'type':'string','enum':predicates},'object_id':{'type':'string','enum':ids}},'required':['subject_id','predicate','object_id'],'additionalProperties':False};schema={'type':'object','properties':{'edges':{'type':'array','items':edge,'maxItems':12}},'required':['edges'],'additionalProperties':False}
common='Given the image and the nodes below, return only visible relations between existing node IDs. Do not invent nodes. Use only these relation labels: '+', '.join(predicates)+'. Use at most 12 relations; return an empty array when uncertain. '
sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1];sock.close();cmd=[str(exe),'-m',str(model),'--mmproj',str(proj),'-ngl','99','-c','4096','-np','1','--host','127.0.0.1','--port',str(port),'--no-webui'];(OUT/'config.json').write_text(json.dumps({'cmd':cmd,'exe_sha256':sha(exe.read_bytes()),'model_manifest':manifest,'schema':schema,'prompt_common':common,'seed':20261208,'temperature':0,'max_tokens':768,'cache_prompt':False},indent=2),encoding='utf8');log=(OUT/'server.log').open('wb');proc=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));start=time.monotonic()
try:
 url=f'http://127.0.0.1:{port}'
 while True:
  if proc.poll() is not None:raise RuntimeError('server exited')
  try:
   if requests.get(url+'/health',timeout=2).status_code==200:break
  except requests.RequestException:pass
  if time.monotonic()-start>180:raise TimeoutError('startup')
  time.sleep(.5)
 (OUT/'startup.json').write_text(json.dumps({'seconds':time.monotonic()-start,'props':requests.get(url+'/props').json()},indent=2),encoding='utf8')
 for k,rec in enumerate(imgs):
  ident=rec['id'];raw=(BASE/rec['path']).read_bytes();assert sha(raw)==rec['sha256'];gt=gts[ident];det=json.loads((BASE/'runs/dino'/(ident+'.json')).read_text(encoding='utf8'));assert det['status']=='ok'
  nodes=[{'id':n['id'],'label':n['label'],'bbox':[max(0.,min(1.,v)) if -0.0001<=v<=1.0001 else v for v in n['bbox']]} for n in det['nodes'][:2]]
  sides=['subject','object'];sides.sort(key=lambda side:sha((ident+'|'+side).encode()));oracle=[{'id':'n'+str(i+1),'label':gt[side]['label'],'bbox':gt[side]['bbox']} for i,side in enumerate(sides)]
  def render(given,name):
   src=Image.open(BASE/rec['path']).convert('RGB');width=512;height=max(1,round(src.height*width/src.width));src=src.resize((width,height),Image.Resampling.LANCZOS);header=42;canvas=Image.new('RGB',(width*2,height+header),'white');font=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',26);d=ImageDraw.Draw(canvas)
   for j,n in enumerate(given):
    panel=src.copy();paint=ImageDraw.Draw(panel);b=n['bbox'];xy=[round(b[0]*width),round(b[1]*height),round(b[2]*width),round(b[3]*height)];paint.rectangle(xy,outline='red',width=3);canvas.paste(panel,(j*width,header));d.text((j*width+8,5),n['id'],font=font,fill='black')
   path=OVER/(ident+'-'+name+'.jpg');canvas.save(path,quality=95,subsampling=0);return path.read_bytes()
  for mode,given in [('oracle_numeric',oracle),('oracle_overlay',oracle),('dino_numeric',nodes),('dino_overlay',nodes)]:
   assert len(given)==2
   pic=render(given,mode) if mode.endswith('_overlay') else raw
   if mode.endswith('_overlay'):prompt=common+'This image has two panels of the same scene. Each panel has one red box, and its node ID is written above that panel. Nodes (ID and label): '+json.dumps([{'id':n['id'],'label':n['label']} for n in given],separators=(',',':'))
   else:prompt=common+'Bounding boxes are normalized xyxy from 0 to 1. Nodes: '+json.dumps(given,separators=(',',':'))
   req={'model':'local','messages':[{'role':'user','content':[{'type':'image_url','image_url':{'url':'data:image/jpeg;base64,'+base64.b64encode(pic).decode()}},{'type':'text','text':prompt}]}],'temperature':0,'seed':20261208,'max_tokens':768,'cache_prompt':False,'response_format':{'type':'json_schema','json_schema':{'name':'scene_graph','schema':schema}}};prefix=OUT/(ident+'-'+mode);saved={k:v for k,v in req.items() if k!='messages'};saved.update({'prompt':prompt,'image_sha256':sha(pic),'source_image_sha256':sha(raw),'given_nodes':given});prefix.with_suffix('.request.json').write_text(json.dumps(saved,indent=2),encoding='utf8');result={'id':ident,'mode':mode,'status':'failed','graph':None};t=time.perf_counter()
   try:
    response=requests.post(url+'/v1/chat/completions',json=req,timeout=180);result['seconds']=time.perf_counter()-t;prefix.with_suffix('.response.txt').write_text(response.text,encoding='utf8');response.raise_for_status();payload=response.json();choice=payload['choices'][0];obj=json.loads(choice['message']['content']);edges=obj['edges'];node_ids={n['id'] for n in given};assert len(edges)<=12 and all(e['subject_id'] in node_ids and e['object_id'] in node_ids and e['predicate'] in predicates for e in edges);result.update({'status':'ok' if choice.get('finish_reason')=='stop' else 'truncated','finish_reason':choice.get('finish_reason'),'usage':payload.get('usage'),'graph':{'nodes':given,'edges':edges}})
   except Exception:result['error']=traceback.format_exc()
   prefix.with_suffix('.json').write_text(json.dumps(result,indent=2),encoding='utf8');print(k+1,ident,mode,result['status'],flush=True)
finally:
 if proc.poll() is None:
  proc.terminate()
  try:proc.wait(timeout=15)
  except subprocess.TimeoutExpired:proc.kill();proc.wait()
 log.close()
