"""Exploratory prompt mitigation, not a matched benchmark."""
import hashlib,json,subprocess,sys,time
from pathlib import Path
root=Path(__file__).resolve().parents[2];neutral='--neutral-example' in sys.argv;out=root/('experiments/002/qwen-neutral-prompt-probe' if neutral else 'experiments/002/qwen-prompt-probe');out.mkdir(parents=True,exist_ok=True)
image=root/'experiments/001/images/openimages/e990dc4d8efe963c.jpg';exe=Path('C:/LocalLLM/bin/b12751-cuda12.4/llama-cli.exe')
prompt=('Return ONLY a JSON object, without Markdown. Use exactly this structure: '
        '{"nodes":[{"id":"n1","label":"person","bbox_xyxy_0_to_1000":[0,0,100,100]}],'
        '"edges":[{"subject_id":"n1","predicate":"near","object_id":"n2"}]}. '
        'Describe only visible objects. Use at most 4 nodes and 3 edges. '
        'Use coordinates 0 to 1000. Every edge must refer to existing node IDs. '
        'The JSON above is a format example, not a description of the image.')
if neutral:
    prompt=('Return ONLY a JSON object, without Markdown. Use exactly this structure: '
            '{"nodes":[{"id":"n1","label":"<object_1>","bbox_xyxy_0_to_1000":[0,0,100,100]},'
            '{"id":"n2","label":"<object_2>","bbox_xyxy_0_to_1000":[100,100,200,200]}],'
            '"edges":[{"subject_id":"n1","predicate":"<relation>","object_id":"n2"}]}. '
            'Describe only visible objects. Use at most 4 nodes and 3 edges. '
            'Use coordinates 0 to 1000. Every edge must refer to existing node IDs. '
            'The JSON above is a format example, not a description of the image.')
rows=[]
for size in ('2b','4b'):
    model=root/f'.local/weights/qwen-{size}/Qwen3VL-{size.upper()}-Instruct-Q4_K_M.gguf';proj=root/f'.local/weights/qwen-{size}/mmproj-Qwen3VL-{size.upper()}-Instruct-F16.gguf'
    args=[str(exe),'-m',str(model),'--mmproj',str(proj),'--image',str(image),'-ngl','99','-c','4096','-n','768','--temp','0','--seed','20261208','--single-turn','--log-verbose','-p',prompt]
    t=time.perf_counter();res=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=300)
    (out/f'{size}-stdout.log').write_bytes(res.stdout);(out/f'{size}-stderr.log').write_bytes(res.stderr)
    rows.append({'model':size,'command':args,'image_sha256':hashlib.sha256(image.read_bytes()).hexdigest(),'exit_code':res.returncode,'wall_seconds':time.perf_counter()-t,'note':'simultaneously changes prompt structure and output size limit; exploratory'})
(out/'runs.json').write_text(json.dumps(rows,indent=2,ensure_ascii=False),encoding='utf-8')
