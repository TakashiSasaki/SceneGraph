"""Grounding DINO, fixed text, Open Images core; no ground truth enters the model."""
import json,hashlib,time,platform,sys,traceback
from pathlib import Path
import torch
from PIL import Image,ImageDraw
from transformers import AutoProcessor,AutoModelForZeroShotObjectDetection

root=Path(__file__).resolve().parent
subset=sys.argv[1] if len(sys.argv)>1 else 'openimages';assert subset in ('openimages','additional','meals','synthetic2d')
out=root/'results'/f'dino-{subset}-v1';out.mkdir(parents=True,exist_ok=True)
prompts={'openimages':'a woman. a dog. a horse. a bottle. a table.','additional':'a person. a chair. a table. a bottle. a box. a shelf. a screwdriver. a wrench. a forklift. a pallet. a container.','meals':'a person. a table. a plate. a bowl. food. a cup. a bottle.','synthetic2d':'a red rectangle. a blue rectangle. a red circle. a blue circle.'}
prompt=prompts[subset]
cfg={'prompt':prompt,'box_threshold':0.25,'text_threshold':0.25,'batch_size':1,'image_ids':'all four Open Images records in core_real_manifest.json','model_source_manifest':'results/dino-smoke/model.json','warmups':2,'measured_runs':3,'timing':'end-to-end preprocessing, device transfer, model, synchronization and postprocessing; excludes image decode and file writes','gt_input':False}
(out/'config.json').write_text(json.dumps(cfg,indent=2),encoding='utf-8')
try:
    source='.local/weights/grounding-dino-tiny'
    assert torch.cuda.is_available()
    t=time.perf_counter();processor=AutoProcessor.from_pretrained(source,local_files_only=True);model=AutoModelForZeroShotObjectDetection.from_pretrained(source,local_files_only=True).eval().to('cuda');torch.cuda.synchronize();load=time.perf_counter()-t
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
    cfg['image_ids']=[x['id'] for x in records];(out/'config.json').write_text(json.dumps(cfg,indent=2),encoding='utf-8')
    results=[]
    for rec in records:
        p=Path(rec['path']) if rec.get('local_path') else root/rec['path']; raw=p.read_bytes(); assert hashlib.sha256(raw).hexdigest()==rec['sha256']
        image=Image.open(p).convert('RGB'); timings=[];output=None;inputs=None
        torch.cuda.reset_peak_memory_stats()
        for n in range(6):
            torch.cuda.synchronize();t=time.perf_counter();inputs=processor(images=image,text=prompt,return_tensors='pt').to('cuda')
            with torch.inference_mode(): pred=model(**inputs)
            torch.cuda.synchronize()
            output=processor.post_process_grounded_object_detection(pred,inputs.input_ids,threshold=cfg['box_threshold'],text_threshold=cfg['text_threshold'],target_sizes=[(image.height,image.width)])[0]
            timings.append(time.perf_counter()-t)
        native={k:v.tolist() if hasattr(v,'tolist') else v for k,v in output.items()}
        overlay=image.copy();draw=ImageDraw.Draw(overlay)
        nodes=[]
        for n,(box,score,label) in enumerate(zip(native['boxes'],native['scores'],native['text_labels'])):
            draw.rectangle(box,outline='red',width=3);draw.text((box[0],box[1]),f'{n}: {label} {score:.2f}',fill='red')
            nodes.append({'id':f'n{n}','label':label,'score':score,'bbox_xyxy_normalized':[box[0]/image.width,box[1]/image.height,box[2]/image.width,box[3]/image.height],'bbox_kind':'unspecified'})
        overlay.save(out/(rec['id']+'.png'))
        result={'image_id':rec['id'],'image_sha256':rec['sha256'],'input_shapes':{k:list(v.shape) for k,v in inputs.items()},'first_seconds':timings[0],'warmup_seconds':timings[1:3],'measured_seconds':timings[3:],'peak_allocated_bytes':torch.cuda.max_memory_allocated(),'peak_reserved_bytes':torch.cuda.max_memory_reserved(),'native':native,'normalized':{'nodes':nodes,'edges':[]}}
        results.append(result)
        (out/'results.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in results),encoding='utf-8')
    (out/'run.json').write_text(json.dumps({'status':'complete','load_seconds':load,'torch':torch.__version__,'python':sys.version,'gpu':torch.cuda.get_device_name(0),'platform':platform.platform(),'count':len(results)},indent=2),encoding='utf-8')
except Exception:
    (out/'error.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
