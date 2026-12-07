"""DINO stage: independent prompts, no ground-truth file is opened."""
import hashlib,json,math,time,traceback
from pathlib import Path
import torch
from torchvision.ops import nms
from PIL import Image
from transformers import AutoModelForZeroShotObjectDetection,AutoProcessor

HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];OUT=HERE/'runs/dino';OUT.mkdir(parents=True,exist_ok=True)
cfg=json.loads((HERE/'config.json').read_text());images=[json.loads(x) for x in (HERE/'images.jsonl').read_text(encoding='utf-8').splitlines()]
weights=ROOT/'.local/weights/grounding-dino-tiny';asset=json.loads((ROOT/'experiments/001/results/dino-smoke/model.json').read_text())
for file in asset['files']:
    path=weights/file['name'];assert hashlib.sha256(path.read_bytes()).hexdigest()==file['sha256'],path
assert torch.cuda.is_available();start=time.perf_counter();processor=AutoProcessor.from_pretrained(weights,local_files_only=True);model=AutoModelForZeroShotObjectDetection.from_pretrained(weights,local_files_only=True).eval().to('cuda');torch.cuda.synchronize();load=time.perf_counter()-start
summary=[]
for record in images:
    t=time.perf_counter();torch.cuda.reset_peak_memory_stats();output={'image_id':record['id'],'image_sha256':record['sha256'],'status':'failed','nodes':[],'queries':[]}
    try:
        path=HERE/record['path'];assert hashlib.sha256(path.read_bytes()).hexdigest()==record['sha256']
        img=Image.open(path).convert('RGB');all_nodes=[]
        for name in cfg['classes']:
            query='a '+name+'.';inputs=processor(images=img,text=query,return_tensors='pt').to('cuda')
            with torch.inference_mode():pred=model(**inputs)
            torch.cuda.synchronize()
            x=processor.post_process_grounded_object_detection(pred,inputs.input_ids,threshold=cfg['dino']['box_threshold'],text_threshold=cfg['dino']['text_threshold'],target_sizes=[(img.height,img.width)])[0]
            raw={k:v.tolist() if hasattr(v,'tolist') else v for k,v in x.items()};output['queries'].append({'class':name,'prompt':query,'input_shapes':{k:list(v.shape) for k,v in inputs.items()},'native':raw})
            boxes=x['boxes'].detach().cpu();scores=x['scores'].detach().cpu()
            if len(boxes)==0:continue
            valid=[j for j,b in enumerate(boxes.tolist()) if all(math.isfinite(v) for v in b) and b[0]<b[2] and b[1]<b[3]]
            if not valid:continue
            selected=nms(boxes[valid],scores[valid],cfg['dino']['nms_iou']).tolist()
            for z in selected:
                j=valid[z];b=boxes[j].tolist();all_nodes.append({'label':name,'score':float(scores[j]),'bbox':[b[0]/img.width,b[1]/img.height,b[2]/img.width,b[3]/img.height]})
        all_nodes.sort(key=lambda x:(-x['score'],x['label'],x['bbox']))
        output['nodes']=[{'id':f'n{i+1}',**v} for i,v in enumerate(all_nodes[:cfg['dino']['max_nodes']])]
        output.update({'status':'ok','candidate_count_before_cap':len(all_nodes),'elapsed_seconds':time.perf_counter()-t,'peak_allocated_bytes':torch.cuda.max_memory_allocated(),'peak_reserved_bytes':torch.cuda.max_memory_reserved()})
    except Exception:output['error']=traceback.format_exc()
    (OUT/(record['id']+'.json')).write_text(json.dumps(output,ensure_ascii=False),encoding='utf-8');summary.append({'id':record['id'],'status':output['status']})
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8');print(len(summary),record['id'],output['status'],len(output['nodes']),flush=True)
(OUT/'environment.json').write_text(json.dumps({'load_seconds':load,'torch':torch.__version__,'gpu':torch.cuda.get_device_name(0),'models':asset,'count':len(summary)},indent=2),encoding='utf-8')
