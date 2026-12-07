"""Diagnostic sweep: fixed prompt and six synthetic pairs, batch 1."""
import json,time
from pathlib import Path
import torch
from PIL import Image
from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor

root=Path(__file__).resolve().parent
model_dir='.local/weights/grounding-dino-tiny'
proc=AutoProcessor.from_pretrained(model_dir,local_files_only=True)
model=AutoModelForZeroShotObjectDetection.from_pretrained(model_dir,local_files_only=True).to('cuda').eval()
prompt='a red rectangle. a blue rectangle. a red circle. a blue circle.'
results=[]
for item in json.loads((root/'images/synthetic/manifest.json').read_text(encoding='utf-8')):
    image=Image.open(root/item['path']).convert('RGB')
    t=time.perf_counter(); inputs=proc(images=image,text=prompt,return_tensors='pt').to('cuda')
    torch.cuda.synchronize()
    with torch.inference_mode(): output=model(**inputs)
    torch.cuda.synchronize()
    prediction=proc.post_process_grounded_object_detection(output,inputs.input_ids,threshold=.25,text_threshold=.25,target_sizes=[(image.height,image.width)])[0]
    elapsed=time.perf_counter()-t
    results.append({'image_id':item['id'],'image_sha256':item['sha256'],'prompt':prompt,'threshold':.25,'text_threshold':.25,'elapsed_seconds_e2e':elapsed,'native':{k:v.tolist() if hasattr(v,'tolist') else v for k,v in prediction.items()}})
out=root/'results/dino-synthetic.jsonl'
out.write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in results),encoding='utf-8')
