"""Compare fixed multi-class prompt with individual labels on same image."""
import hashlib,json,time
from pathlib import Path
import torch
from PIL import Image
from transformers import AutoProcessor,AutoModelForZeroShotObjectDetection
root=Path(__file__).resolve().parents[2];out=root/'experiments/002/dino-phrase-probe';out.mkdir(parents=True,exist_ok=True)
path=root/'experiments/001/images/openimages/71c3ba0d76771bd1.jpg'
records=json.loads((root/'experiments/001/core_real_manifest.json').read_text(encoding='utf-8'))['records'];rec=next(x for x in records if x['id']==path.stem)
assert hashlib.sha256(path.read_bytes()).hexdigest()==rec['sha256']
img=Image.open(path).convert('RGB');model_dir=root/'.local/weights/grounding-dino-tiny';proc=AutoProcessor.from_pretrained(model_dir,local_files_only=True);model=AutoModelForZeroShotObjectDetection.from_pretrained(model_dir,local_files_only=True).to('cuda').eval()
prompts=['a woman. a dog. a horse. a bottle. a table.','a dog.','a woman.','a horse.'];rows=[]
for prompt in prompts:
    torch.cuda.synchronize();t=time.perf_counter();inp=proc(images=img,text=prompt,return_tensors='pt').to('cuda')
    with torch.inference_mode():pred=model(**inp)
    torch.cuda.synchronize();result=proc.post_process_grounded_object_detection(pred,inp.input_ids,threshold=.25,text_threshold=.25,target_sizes=[(img.height,img.width)])[0];elapsed=time.perf_counter()-t
    native={k:v.tolist() if hasattr(v,'tolist') else v for k,v in result.items()}
    rows.append({'prompt':prompt,'threshold':.25,'text_threshold':.25,'elapsed_seconds':elapsed,'input_shapes':{k:list(v.shape) for k,v in inp.items()},'native':native})
(out/'result.json').write_text(json.dumps({'image_id':path.stem,'image_sha256':rec['sha256'],'model_source':'experiments/001/results/dino-smoke/model.json','gt_input':False,'runs':rows},indent=2),encoding='utf-8')
