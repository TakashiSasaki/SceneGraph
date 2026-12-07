"""Qwen direct and DINO-conditioned graph generation, one local server at a time.

Only images.jsonl and DINO predictions are read; annotations.jsonl is never opened.
Use --smoke for an unrelated synthetic fixture before the preregistered dataset.
"""
import base64,hashlib,json,os,socket,subprocess,sys,threading,time,traceback
from pathlib import Path
import requests,ctypes
class MEMSTAT(ctypes.Structure):
    _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong),('total',ctypes.c_ulonglong),('avail',ctypes.c_ulonglong),('page_total',ctypes.c_ulonglong),('page_avail',ctypes.c_ulonglong),('virt_total',ctypes.c_ulonglong),('virt_avail',ctypes.c_ulonglong),('extended',ctypes.c_ulonglong)]
def available_ram():
    x=MEMSTAT();x.length=ctypes.sizeof(x);ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(x));return x.avail

HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];smoke='--smoke' in sys.argv
OUT=HERE/('runs/smoke-verbose' if smoke else 'runs/qwen4');OUT.mkdir(parents=True,exist_ok=True)
BASE=ROOT/'experiments/003';cfg=json.loads((BASE/'config.json').read_text());conf=cfg['qwen'];conf['max_tokens']=1536;conf['timeout_seconds']=900;classes=cfg['classes'];predicates=cfg['predicates']
exe=ROOT/'.local/runtime/b13056/llama-server.exe';model=ROOT/'.local/weights/qwen4-q2/Qwen4-35B-A3B-Q2_K.gguf';proj=ROOT/'.local/weights/qwen4-q2/mmproj-Qwen4-35B-A3B-Q8_0.gguf'
manifest=json.loads((HERE/'model.json').read_text())
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for x in iter(lambda:f.read(8*1024*1024),b''):h.update(x)
    return h.hexdigest()
for f in manifest['files']:
    path=model.parent/f['name'];assert digest(path)==f['sha256'],path
ids=[f'n{i}' for i in range(1,conf['max_nodes']+1)]
edge={'type':'object','properties':{'subject_id':{'type':'string','enum':ids},'predicate':{'type':'string','enum':predicates},'object_id':{'type':'string','enum':ids}},'required':['subject_id','predicate','object_id'],'additionalProperties':False}
node={'type':'object','properties':{'id':{'type':'string','enum':ids},'label':{'type':'string','enum':classes},'bbox':{'type':'array','items':{'type':'integer'},'minItems':4,'maxItems':4}},'required':['id','label','bbox'],'additionalProperties':False}
def schema(mode):
    props={'edges':{'type':'array','items':edge,'maxItems':conf['max_edges']}}
    if mode=='direct':props={'nodes':{'type':'array','items':node,'maxItems':conf['max_nodes']},**props}
    return {'type':'object','properties':props,'required':list(props),'additionalProperties':False}
direct_prompt=('Construct a scene graph from this image. Only include objects visibly present. '
    'Use only these object labels: '+', '.join(classes)+'. Use only these relation labels: '+', '.join(predicates)+'. '
    'Give each distinct object an ID n1 to n12, and a bbox as integer [xmin,ymin,xmax,ymax] from 0 to 1000 in original image coordinates. '
    'Use at most 12 objects and 12 relations. Each relation must connect existing IDs. '
    'Do not invent unseen relations. Return empty arrays when uncertain.')
base_prompt=('Given the image and the detected nodes below, return only visible relations between existing node IDs. '
    'The nodes are unverified detector proposals and may be wrong. Do not invent nodes. '
    'Use only these relation labels: '+', '.join(predicates)+'. Use at most 12 relations; return an empty array when uncertain. '
    'Bounding boxes are normalized xyxy from 0 to 1. Detected nodes: ')
if smoke:
    img=ROOT/'experiments/001/images/openimages/71c3ba0d76771bd1.jpg';records=[{'id':'smoke-prior-image','path':str(img),'sha256':digest(img),'absolute':True}]
else:records=[json.loads(x) for x in (BASE/'images.jsonl').read_text(encoding='utf-8').splitlines()]
sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1];sock.close()
cmd=[str(exe),'-m',str(model),'--mmproj',str(proj),'-lv','4','-ngl','4','--cpu-moe','--reasoning','off','-c',str(conf['context']),'-np','1','--host','127.0.0.1','--port',str(port),'--no-webui']
(OUT/'configuration.json').write_text(json.dumps({'server_command':cmd,'runtime_sha256':digest(exe),'model_manifest':manifest,'schema_direct':schema('direct'),'schema_cascade':schema('cascade'),'direct_prompt':direct_prompt,'cascade_prompt_prefix':base_prompt,'ground_truth_used':False,'cache_prompt':False,'temperature':0,'seed':conf['seed'],'max_tokens':conf['max_tokens'],'note':'smoke input is a manually specified fixture' if smoke else 'detector predictions only'},ensure_ascii=False,indent=2),encoding='utf-8')
log=(OUT/'server.log').open('wb');creation=getattr(subprocess,'CREATE_NO_WINDOW',0);start=time.perf_counter();process=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,creationflags=creation);stop=threading.Event();samples=[]
def sample_gpu():
    while not stop.is_set():
        try:
            x=subprocess.run(['nvidia-smi','--query-gpu=memory.used,utilization.gpu','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=4,creationflags=creation)
            samples.append({'monotonic':time.monotonic(),'gpu_csv':x.stdout.strip(),'available_ram_bytes':available_ram()})
        except Exception as e:samples.append({'monotonic':time.monotonic(),'error':str(e)})
        stop.wait(1)
sampler=threading.Thread(target=sample_gpu,daemon=True);sampler.start()
try:
    url=f'http://127.0.0.1:{port}';deadline=time.monotonic()+600
    while time.monotonic()<deadline:
        if process.poll() is not None:raise RuntimeError(f'server exited: {process.returncode}')
        try:
            if requests.get(url+'/health',timeout=2).status_code==200:break
        except requests.RequestException:pass
        time.sleep(.5)
    else:raise TimeoutError('server did not become ready')
    startup=time.perf_counter()-start
    try:props=requests.get(url+'/props',timeout=10).json()
    except Exception as e:props={'error':str(e)}
    (OUT/'server-props.json').write_text(json.dumps(props,ensure_ascii=False,indent=2),encoding='utf-8')
    summary=[]
    for rec in records:
        path=Path(rec['path']) if rec.get('absolute') else BASE/rec['path'];raw=path.read_bytes();assert hashlib.sha256(raw).hexdigest()==rec['sha256']
        if smoke:det={'status':'ok','nodes':[{'id':'n1','label':'person','bbox':[.29,.01,.77,.99],'score':.7},{'id':'n2','label':'dog','bbox':[.41,.07,.97,.99],'score':.7}]}
        else:det=json.loads((BASE/'runs/dino'/(rec['id']+'.json')).read_text(encoding='utf-8'))
        for mode in ('direct',):
            result={'id':rec['id'],'mode':mode,'image_sha256':rec['sha256'],'status':'failed','graph':None}
            if mode=='cascade' and det['status']!='ok':result['status']='upstream_failed'
            else:
                provided=[];coordinate_adjustments=[]
                for n in det['nodes'][:12]:
                    original=n['bbox'];adjusted=[max(0.,min(1.,v)) if -0.0001<=v<=1.0001 else v for v in original]
                    if adjusted!=original:coordinate_adjustments.append({'id':n['id'],'original':original,'adjusted':adjusted,'rule':'clip only within 1e-4 of image boundary'})
                    provided.append({'id':n['id'],'label':n['label'],'bbox':adjusted})
                prompt=direct_prompt if mode=='direct' else base_prompt+json.dumps(provided,separators=(',',':'))
                request={'model':'local','messages':[{'role':'user','content':[{'type':'image_url','image_url':{'url':'data:image/jpeg;base64,'+base64.b64encode(raw).decode('ascii')}},{'type':'text','text':prompt}]}], 'temperature':0,'seed':conf['seed'],'max_tokens':conf['max_tokens'],'cache_prompt':False,'chat_template_kwargs':{'reasoning_effort':'off'},'response_format':{'type':'json_schema','json_schema':{'name':'scene_graph','schema':schema(mode)}}}
                saved={k:v for k,v in request.items() if k!='messages'};saved['prompt']=prompt;saved['image_sha256']=rec['sha256'];saved['given_nodes']=provided if mode=='cascade' else None;saved['coordinate_adjustments']=coordinate_adjustments if mode=='cascade' else []
                (OUT/(rec['id']+'-'+mode+'-request.json')).write_text(json.dumps(saved,ensure_ascii=False,indent=2),encoding='utf-8')
                t=time.perf_counter();begin=time.monotonic()
                try:
                    response=requests.post(url+'/v1/chat/completions',json=request,timeout=conf['timeout_seconds']);result['wall_seconds']=time.perf_counter()-t;result['begin_monotonic']=begin;result['end_monotonic']=time.monotonic();result['http_status']=response.status_code
                    (OUT/(rec['id']+'-'+mode+'-response.txt')).write_text(response.text,encoding='utf-8');response.raise_for_status();payload=response.json();choice=payload['choices'][0];content=choice['message']['content'];obj=json.loads(content)
                    nodes=obj['nodes'] if mode=='direct' else provided;edges=obj['edges'];assert isinstance(nodes,list) and isinstance(edges,list) and len(nodes)<=conf['max_nodes'] and len(edges)<=conf['max_edges']
                    converted=[]
                    for n in nodes:
                        assert n['id'] in ids and n['label'] in classes and len(n['bbox'])==4
                        box=[v/1000 for v in n['bbox']] if mode=='direct' else n['bbox']
                        assert all(isinstance(v,(int,float)) and not isinstance(v,bool) and 0<=v<=1 for v in box) and box[0]<box[2] and box[1]<box[3]
                        converted.append({'id':n['id'],'label':n['label'],'bbox':box})
                    node_ids=[n['id'] for n in converted];assert len(node_ids)==len(set(node_ids))
                    for edge_value in edges:assert edge_value['subject_id'] in node_ids and edge_value['object_id'] in node_ids and edge_value['predicate'] in predicates
                    result.update({'status':'ok' if choice.get('finish_reason')=='stop' else 'truncated','finish_reason':choice.get('finish_reason'),'usage':payload.get('usage'),'timings':payload.get('timings'),'graph':{'nodes':converted,'edges':edges}})
                except Exception:result['status']='invalid_or_error';result['error']=traceback.format_exc()
            (OUT/(rec['id']+'-'+mode+'.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');summary.append({'id':rec['id'],'mode':mode,'status':result['status']});(OUT/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8');print(len(summary),rec['id'],mode,result['status'],flush=True)
    (OUT/'startup.json').write_text(json.dumps({'server_ready_seconds':startup,'port':port,'server_pid':process.pid},indent=2))
finally:
    stop.set();sampler.join(timeout=5);(OUT/'gpu-samples.json').write_text(json.dumps(samples,indent=2),encoding='utf-8')
    if process.poll() is None:
        process.terminate()
        try:process.wait(timeout=15)
        except subprocess.TimeoutExpired:process.kill();process.wait(timeout=10)
    log.close()
