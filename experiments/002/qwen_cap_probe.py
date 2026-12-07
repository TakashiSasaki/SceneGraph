"""Controlled output-cap investigation; one fixed previously failed image."""
import datetime,hashlib,json,subprocess,sys,time
from pathlib import Path

root=Path(__file__).resolve().parents[2];separate='--separate' in sys.argv;out=root/('experiments/002/qwen-cap-probe-separated' if separate else 'experiments/002/qwen-cap-probe');out.mkdir(parents=True,exist_ok=True)
image=root/'experiments/001/images/openimages/e990dc4d8efe963c.jpg'
prompt=json.loads((root/'experiments/001/results/qwen-4b-openimages-v1/config.json').read_text(encoding='utf-8'))['prompt']
exe=Path('C:/LocalLLM/bin/b12751-cuda12.4/llama-cli.exe')
manifest=json.loads((root/'experiments/001/core_real_manifest.json').read_text(encoding='utf-8'))
expected=next(x['sha256'] for x in manifest['records'] if x['id']=='e990dc4d8efe963c')
assert hashlib.sha256(image.read_bytes()).hexdigest()==expected
results=[]
for size in ('2b','4b'):
    model=root/f'.local/weights/qwen-{size}/Qwen3VL-{size.upper()}-Instruct-Q4_K_M.gguf'
    projector=root/f'.local/weights/qwen-{size}/mmproj-Qwen3VL-{size.upper()}-Instruct-F16.gguf'
    for cap in (768,2048):
        args=[str(exe),'-m',str(model),'--mmproj',str(projector),'--image',str(image),'-ngl','99','-c','4096','-n',str(cap),'--temp','0','--seed','20261208','--single-turn','--log-verbose','-p',prompt]
        path=out/f'{size}-{cap}.log';start=datetime.datetime.now(datetime.timezone.utc).isoformat();t=time.perf_counter()
        try:
            done=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE if separate else subprocess.STDOUT,timeout=300);raw=done.stdout;exit_code=done.returncode;status='done' if exit_code==0 else 'failed'
            if separate:(out/f'{size}-{cap}-stderr.log').write_bytes(done.stderr)
        except subprocess.TimeoutExpired as ex:raw=ex.stdout or b'';status='timeout';exit_code=None
        path.write_bytes(raw)
        results.append({'model':size,'max_tokens':cap,'image_id':'e990dc4d8efe963c','image_sha256':expected,'start_utc':start,'wall_seconds':time.perf_counter()-t,'status':status,'exit_code':exit_code,'command':args,'log':path.name})
        (out/'runs.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
