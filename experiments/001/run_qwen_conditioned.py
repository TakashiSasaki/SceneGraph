"""Known-object relation diagnostic: GT boxes/labels given, relation withheld."""
import hashlib,json,subprocess,sys,time
from pathlib import Path
from PIL import Image,ImageDraw
size=sys.argv[1];assert size in ('2b','4b')
root=Path(__file__).resolve().parent;out=root/'results'/f'qwen-{size}-conditioned-v1';out.mkdir(parents=True,exist_ok=True)
exe=Path('C:/LocalLLM/bin/b12751-cuda12.4/llama-cli.exe');weights=Path('.local/weights')/('qwen-'+size)
model=weights/f'Qwen3VL-{size.upper()}-Instruct-Q4_K_M.gguf';proj=weights/f'mmproj-Qwen3VL-{size.upper()}-Instruct-F16.gguf'
names={'/m/03bt1vf':'woman','/m/03k3r':'horse','/m/04bcr3':'table','/m/04dr76w':'bottle','/m/0bt9lr':'dog'}
manifest=json.loads((root/'core_real_manifest.json').read_text(encoding='utf-8'));records=[x for x in manifest['records'] if x['dataset']=='openimages-v6-validation']
rows=[]
for rec in records:
    source=root/rec['path'];assert hashlib.sha256(source.read_bytes()).hexdigest()==rec['sha256']
    image=Image.open(source).convert('RGB');draw=ImageDraw.Draw(image);rel=rec['relations'][0];nodes=[]
    for n in (1,2):
        bbox=[float(rel[f'XMin{n}']),float(rel[f'YMin{n}']),float(rel[f'XMax{n}']),float(rel[f'YMax{n}'])]
        nodes.append({'id':f'n{n}','label':names[rel[f'LabelName{n}']],'bbox_xyxy_normalized':bbox})
        pix=[bbox[0]*image.width,bbox[1]*image.height,bbox[2]*image.width,bbox[3]*image.height]
        draw.rectangle(pix,outline='red' if n==1 else 'blue',width=3);draw.text((pix[0],pix[1]),f'n{n}',fill='red' if n==1 else 'blue')
    path=out/(rec['id']+'-input.png');image.save(path)
    prompt=('The image marks two known objects. Given these nodes: '+json.dumps(nodes,ensure_ascii=False)+
            '. Return JSON with an edges array; each edge has subject_id, predicate, object_id. Describe only relations visible in this image. Do not infer hidden objects.')
    input_record={'image_id':rec['id'],'source_sha256':rec['sha256'],'marked_image_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'nodes':nodes,'prompt':prompt,'ground_truth_relation_supplied':False,'box_source':'Open Images relationship annotation'}
    (out/(rec['id']+'-input.json')).write_text(json.dumps(input_record,indent=2),encoding='utf-8')
    args=[str(exe),'-m',str(model),'--mmproj',str(proj),'--image',str(path),'-ngl','99','-c','4096','-n','512','--temp','0','--single-turn','-p',prompt]
    t=time.perf_counter()
    try:
        result=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=300);raw=result.stdout;status='complete' if result.returncode==0 else 'failed';code=result.returncode
    except subprocess.TimeoutExpired as e:raw=e.stdout or b'';status='timeout';code=None
    log=out/(rec['id']+'.log');log.write_text(raw.decode('utf-8',errors='replace'),encoding='utf-8')
    rows.append({'id':rec['id'],'status':status,'exit_code':code,'wall_seconds':time.perf_counter()-t,'log':log.name})
    (out/'runs.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in rows),encoding='utf-8')
