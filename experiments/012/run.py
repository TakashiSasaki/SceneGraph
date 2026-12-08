import base64,hashlib,json,socket,subprocess,threading,time,traceback
from pathlib import Path
import requests
H=Path(__file__).resolve().parent;ROOT=H.parents[1];OUT=H/'runs';OUT.mkdir(exist_ok=True);groups=[json.loads(s) for s in (H/'groups.jsonl').read_text(encoding='utf8').splitlines()];model=ROOT/'.local/weights/qwen-4b/Qwen3VL-4B-Instruct-Q4_K_M.gguf';proj=ROOT/'.local/weights/qwen-4b/mmproj-Qwen3VL-4B-Instruct-F16.gguf';exe=Path('C:/LocalLLM/bin/b12751-cuda12.4/llama-server.exe');manifest=json.loads((ROOT/'experiments/001/results/qwen-4b/model.json').read_text())
def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for x in iter(lambda:f.read(8388608),b''):h.update(x)
 return h.hexdigest()
for f in manifest['files']:assert digest(model.parent/f['name'])==f['sha256']
prompt='Focus on the relevant objects in this image. What are those objects, and what visible relationships exist among them? Describe their roles in plain English. If the objects or their relationship are ambiguous, say so. Do not invent details.'
s=socket.socket();s.bind(('127.0.0.1',0));port=s.getsockname()[1];s.close();cmd=[str(exe),'-m',str(model),'--mmproj',str(proj),'-ngl','99','-c','4096','-np','1','--host','127.0.0.1','--port',str(port),'--no-webui'];(OUT/'config.json').write_text(json.dumps({'cmd':cmd,'runtime_sha256':digest(exe),'model_manifest':manifest,'prompt_template':prompt,'max_tokens':512,'temperature':0,'seed':20261208,'cache_prompt':False,'response_format':'unconstrained plain text','only_per_image_text_variable':'none; fixed prompt for all images'},indent=2),encoding='utf8');log=(OUT/'server.log').open('wb');proc=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));start=time.monotonic();stop=threading.Event();samples=[]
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
  if time.monotonic()-start>180:raise TimeoutError('startup')
  time.sleep(.5)
 (OUT/'startup.json').write_text(json.dumps({'seconds':time.monotonic()-start,'props':requests.get(url+'/props').json()},indent=2),encoding='utf8')
 for j,g in enumerate(groups):
  raw=(H.parent/'011'/g['crop_path']).read_bytes();assert hashlib.sha256(raw).hexdigest()==g['crop_sha256'];text=prompt.format(count=g['count']);req={'model':'local','messages':[{'role':'user','content':[{'type':'image_url','image_url':{'url':'data:image/jpeg;base64,'+base64.b64encode(raw).decode()}},{'type':'text','text':text}]}],'temperature':0,'seed':20261208,'max_tokens':512,'cache_prompt':False};prefix=OUT/f'{j:04d}';q={k:v for k,v in req.items() if k!='messages'};q.update({'prompt':text,'image_sha256':g['crop_sha256'],'group_index':j});prefix.with_suffix('.request.json').write_text(json.dumps(q,indent=2),encoding='utf8');result={'group_index':j,'status':'failed'};t=time.perf_counter()
  try:
   response=requests.post(url+'/v1/chat/completions',json=req,timeout=180);result['seconds']=time.perf_counter()-t;prefix.with_suffix('.response.txt').write_text(response.text,encoding='utf8');response.raise_for_status();data=response.json();ch=data['choices'][0];result.update({'status':'ok' if ch.get('finish_reason')=='stop' else 'truncated','finish_reason':ch.get('finish_reason'),'content':ch['message']['content'],'usage':data.get('usage'),'timings':data.get('timings')})
  except Exception:result['error']=traceback.format_exc()
  prefix.with_suffix('.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
  if (j+1)%10==0 or result['status']!='ok':print(j+1,'/',len(groups),g['source'],g['count'],result['status'],flush=True)
finally:
 stop.set();thread.join(timeout=6);(OUT/'gpu-samples.json').write_text(json.dumps(samples,indent=2),encoding='utf8')
 if proc.poll() is None:
  proc.terminate()
  try:proc.wait(timeout=15)
  except subprocess.TimeoutExpired:proc.kill();proc.wait()
 log.close()
