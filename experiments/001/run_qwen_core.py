"""Run fixed image-only SGG requests on Open Images using the local llama CLI."""
import datetime,hashlib,json,subprocess,time,sys
from pathlib import Path

size=sys.argv[1]; assert size in ('2b','4b')
subset=sys.argv[2] if len(sys.argv)>2 else 'openimages'
assert subset in ('openimages','additional','meals','synthetic2d')
root=Path(__file__).resolve().parent
out=root/'results'/('qwen-'+size+'-'+subset+'-v1');out.mkdir(parents=True,exist_ok=True)
exe=Path('C:/LocalLLM/bin/b12751-cuda12.4/llama-cli.exe')
weights=Path('.local/weights')/('qwen-'+size)
model=weights/f'Qwen3VL-{size.upper()}-Instruct-Q4_K_M.gguf'
proj=weights/f'mmproj-Qwen3VL-{size.upper()}-Instruct-F16.gguf'
prompt=('Describe only visually observable objects and relationships. Return JSON with nodes '
        '(id, label, bbox_xyxy_0_to_1000) and edges (subject_id, predicate, object_id). '
        'Use image coordinates with origin at top left. Do not infer hidden objects.')
cfg={'prompt':prompt,'context':4096,'max_tokens':768,'temperature':0,'gpu_layers':99,'batch_size':1,'model_manifest':f'results/qwen-{size}/model.json','ground_truth_input':False,'executable':str(exe),'note':'fresh process per image; wall time includes load and shutdown; no warmup'}
(out/'config.json').write_text(json.dumps(cfg,indent=2),encoding='utf-8')
manifest=json.loads((root/'core_real_manifest.json').read_text(encoding='utf-8'))
if subset=='openimages':
    records=[x for x in manifest['records'] if x['dataset']=='openimages-v6-validation']
elif subset=='additional':
    records=[{'id':'coco_'+x['id'],'path':x['path'],'sha256':x['sha256'],'local_path':True} for x in manifest['records'] if x['dataset']=='coco2017' and x['id'] not in ('237517','297084')]
    records.extend({'id':'extra_'+str(x['id']),'path':x['path'],'sha256':x['sha256']} for x in json.loads((root/'extra_real_manifest.json').read_text(encoding='utf-8'))['records'])
    records.extend({'id':'3d_'+x['id'],'path':'images/synthetic3d/'+x['image'],'sha256':x['sha256']} for x in json.loads((root/'images/synthetic3d/manifest.json').read_text(encoding='utf-8')))
elif subset=='meals':
    records=[{'id':'coco_'+x['id'],'path':x['path'],'sha256':x['sha256'],'local_path':True} for x in manifest['records'] if x['dataset']=='coco2017' and x['id'] in ('237517','297084')]
else:
    records=[{'id':x['id'],'path':x['path'],'sha256':x['sha256']} for x in json.loads((root/'images/synthetic/manifest.json').read_text(encoding='utf-8'))]
rows=[]
for rec in records:
    image=Path(rec['path']) if rec.get('local_path') else root/rec['path'];assert hashlib.sha256(image.read_bytes()).hexdigest()==rec['sha256']
    args=[str(exe),'-m',str(model),'--mmproj',str(proj),'--image',str(image),'-ngl','99','-c','4096','-n','768','--temp','0','--single-turn','-p',prompt]
    start=datetime.datetime.now(datetime.timezone.utc).isoformat();t=time.perf_counter()
    try:
        run=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=300)
        text=run.stdout.decode('utf-8',errors='replace');status='completed' if run.returncode==0 else 'failed';code=run.returncode
    except subprocess.TimeoutExpired as e:
        text=(e.stdout or b'').decode('utf-8',errors='replace');status='timeout';code=None
    log=out/(rec['id']+'.log');log.write_text(text,encoding='utf-8')
    rows.append({'image_id':rec['id'],'image_sha256':rec['sha256'],'started_utc':start,'wall_seconds':time.perf_counter()-t,'status':status,'exit_code':code,'log':log.name})
    (out/'runs.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in rows),encoding='utf-8')
