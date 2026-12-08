import json,hashlib,socket,subprocess,time,requests,traceback
from pathlib import Path
H=Path(__file__).resolve().parent;ROOT=H.parents[1];B=ROOT/'experiments/003';O=H/'runs-alt';O.mkdir(exist_ok=True);ng=[json.loads(s) for s in (ROOT/'experiments/009/negatives.jsonl').read_text().splitlines()];gt={x['id']:x for x in map(json.loads,(B/'annotations.jsonl').read_text(encoding='utf8').splitlines())};ims={x['id']:x for x in map(json.loads,(B/'images.jsonl').read_text(encoding='utf8').splitlines())};model=ROOT/'.local/weights/qwen-4b/Qwen3VL-4B-Instruct-Q4_K_M.gguf';proj=ROOT/'.local/weights/qwen-4b/mmproj-Qwen3VL-4B-Instruct-F16.gguf';exe=Path('C:/LocalLLM/bin/b12751-cuda12.4/llama-server.exe')
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for x in iter(lambda:f.read(8388608),b''):h.update(x)
 return h.hexdigest()
m=json.loads((ROOT/'experiments/001/results/qwen-4b/model.json').read_text());
for f in m['files']:assert sha(model.parent/f['name'])==f['sha256']
s=socket.socket();s.bind(('127.0.0.1',0));port=s.getsockname()[1];s.close();cmd=[str(exe),'-m',str(model),'--mmproj',str(proj),'-ngl','99','-c','4096','-np','1','--host','127.0.0.1','--port',str(port),'--no-webui'];(O/'config.json').write_text(json.dumps({'cmd':cmd,'runtime_sha256':sha(exe),'model_manifest':m},indent=2));log=(O/'server.log').open('wb');p=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));url=f'http://127.0.0.1:{port}'
try:
 deadline=time.monotonic()+180
 while time.monotonic()<deadline:
  if p.poll() is not None:raise RuntimeError('server exited')
  try:
   if requests.get(url+'/health',timeout=2).status_code==200:break
  except requests.RequestException:pass
  time.sleep(.5)
 else:raise TimeoutError('server')
 import base64
 n=0
 for item in ng:
  i=item['image_id'];g=gt[i];rec=ims[i];raw=(B/rec['path']).read_bytes();assert hashlib.sha256(raw).hexdigest()==rec['sha256']
  for swap in (0,1):
   sides=['subject','object'] if not swap else ['object','subject'];nodes=[{'id':'n'+str(k+1),'label':g[side]['label'],'bbox':g[side]['bbox']} for k,side in enumerate(sides)];byrole={side:nodes[k] for k,side in enumerate(sides)}
   for reverse in (0,1):
    a,b=(byrole['subject'],byrole['object']) if not reverse else (byrole['object'],byrole['subject']);pred=g['predicate'];definition={'wearing':'wearing means a person wears an object on their body','on':'on means the subject is physically on or supported by the object'}[pred]
    for style in ('neutral',):
     values=['yes','no','uncertain'] if style=='neutral' else ['forward','reverse','neither','uncertain'];schema={'type':'object','properties':{'answer':{'type':'string','enum':values}},'required':['answer'],'additionalProperties':False};question=('Looking at the image, is it true that the subject has this relation to the object? Answer yes, no, or uncertain.' if style=='neutral' else 'Which directed relation is visibly supported? Answer forward if subject has the stated relation to object, reverse if object has it to subject, neither if neither direction, or uncertain.');prompt=question+' '+definition+'. Subject: '+json.dumps(a,separators=(',',':'))+' Object: '+json.dumps(b,separators=(',',':'))+' Relation: '+pred+'. Bounding boxes are normalized xyxy.';req={'model':'local','messages':[{'role':'user','content':[{'type':'image_url','image_url':{'url':'data:image/jpeg;base64,'+base64.b64encode(raw).decode()}},{'type':'text','text':prompt}]}],'temperature':0,'seed':20261208,'max_tokens':32,'cache_prompt':False,'response_format':{'type':'json_schema','json_schema':{'name':'answer','schema':schema}}};prefix=O/f'{i}-{swap}-{reverse}-{style}';q={k:v for k,v in req.items() if k!='messages'};q.update({'image_sha256':rec['sha256'],'prompt':prompt,'subject':a,'object':b,'predicate':pred,'swap':swap,'reverse':reverse,'style':style});prefix.with_suffix('.request.json').write_text(json.dumps(q,indent=2),encoding='utf8');out={'id':i,'swap':swap,'reverse':reverse,'style':style,'status':'failed'};t=time.perf_counter()
     try:
      z=requests.post(url+'/v1/chat/completions',json=req,timeout=180);out['seconds']=time.perf_counter()-t;prefix.with_suffix('.response.txt').write_text(z.text,encoding='utf8');z.raise_for_status();data=z.json();choice=data['choices'][0];obj=json.loads(choice['message']['content']);assert choice['finish_reason']=='stop' and obj['answer'] in values;out.update({'status':'ok','answer':obj['answer'],'usage':data.get('usage')})
     except Exception:out['error']=traceback.format_exc()
     prefix.with_suffix('.json').write_text(json.dumps(out,indent=2),encoding='utf8');n+=1
     if n%20==0:print(n,'/160',flush=True)
finally:
 if p.poll() is None:
  p.terminate()
  try:p.wait(timeout=15)
  except subprocess.TimeoutExpired:p.kill();p.wait()
 log.close()
