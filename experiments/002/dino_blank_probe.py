"""Inspect query and threshold effects for the synthetic empty image."""
import hashlib,json
from pathlib import Path
import torch
from PIL import Image
from transformers import AutoProcessor,AutoModelForZeroShotObjectDetection
root=Path(__file__).resolve().parents[2];path=root/'experiments/001/images/synthetic/synthetic_11.png';image=Image.open(path).convert('RGB')
model_dir=root/'.local/weights/grounding-dino-tiny';processor=AutoProcessor.from_pretrained(model_dir,local_files_only=True);model=AutoModelForZeroShotObjectDetection.from_pretrained(model_dir,local_files_only=True).eval().to('cuda')
rows=[]
for prompt in ('a red rectangle. a blue rectangle. a red circle. a blue circle.','a red rectangle.','a blue circle.'):
    inputs=processor(images=image,text=prompt,return_tensors='pt').to('cuda')
    with torch.inference_mode():pred=model(**inputs)
    torch.cuda.synchronize()
    for threshold in (.25,.4,.5,.6):
        output=processor.post_process_grounded_object_detection(pred,inputs.input_ids,threshold=threshold,text_threshold=.25,target_sizes=[(image.height,image.width)])[0]
        rows.append({'prompt':prompt,'box_threshold':threshold,'text_threshold':.25,'outputs':{k:v.tolist() if hasattr(v,'tolist') else v for k,v in output.items()}})
out=root/'experiments/002/dino-blank-probe';out.mkdir(parents=True,exist_ok=True)
(out/'result.json').write_text(json.dumps({'image_id':path.stem,'image_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'model_source':'experiments/001/results/dino-smoke/model.json','note':'one forward per prompt; postprocessing thresholds do not change logits','runs':rows},indent=2),encoding='utf-8')
