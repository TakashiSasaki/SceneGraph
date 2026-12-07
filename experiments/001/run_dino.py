"""Small fixed smoke test. Run from repository root in the recorded environment."""
import hashlib, json, os, time, traceback
from pathlib import Path
import torch
from PIL import Image
from huggingface_hub import HfApi, snapshot_download
from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor

root=Path(__file__).resolve().parent
out=root/'results'/'dino-smoke'; out.mkdir(parents=True,exist_ok=True)
repo='IDEA-Research/grounding-dino-tiny'
try:
    rev=HfApi().model_info(repo).sha
    local=snapshot_download(repo,revision=rev,local_dir='.local/weights/grounding-dino-tiny',allow_patterns=['*.json','*.safetensors','*.txt','*.model'])
    files=[]
    for p in sorted(Path(local).iterdir()):
        if p.is_file():
            h=hashlib.sha256()
            with p.open('rb') as f:
                for chunk in iter(lambda:f.read(8*1024*1024),b''): h.update(chunk)
            files.append({'name':p.name,'bytes':p.stat().st_size,'sha256':h.hexdigest()})
    (out/'model.json').write_text(json.dumps({'repo':repo,'revision':rev,'source':'https://huggingface.co/'+repo,'files':files},indent=2))
    device='cuda' if torch.cuda.is_available() else 'cpu'
    start=time.perf_counter(); processor=AutoProcessor.from_pretrained(local); model=AutoModelForZeroShotObjectDetection.from_pretrained(local).to(device).eval()
    if device=='cuda': torch.cuda.synchronize()
    load=time.perf_counter()-start
    image=Image.open(root/'images/synthetic/synthetic_01.png').convert('RGB')
    prompt='a red rectangle. a blue circle.'
    inputs=processor(images=image,text=prompt,return_tensors='pt').to(device)
    if device=='cuda': torch.cuda.reset_peak_memory_stats()
    timings=[]; outputs=None
    for _ in range(6):
        if device=='cuda': torch.cuda.synchronize()
        t=time.perf_counter()
        with torch.inference_mode(): outputs=model(**inputs)
        if device=='cuda': torch.cuda.synchronize()
        timings.append(time.perf_counter()-t)
    result=processor.post_process_grounded_object_detection(outputs,inputs.input_ids,threshold=0.25,text_threshold=0.25,target_sizes=[(image.height,image.width)])[0]
    result={k:(v.tolist() if hasattr(v,'tolist') else v) for k,v in result.items()}
    payload={'device':device,'torch':torch.__version__,'image':'synthetic_01.png','prompt':prompt,'input_shapes':{k:list(v.shape) for k,v in inputs.items()},'load_seconds':load,'first_inference_seconds':timings[0],'warmups':timings[1:3],'measured_inference_seconds':timings[3:],'peak_allocated':torch.cuda.max_memory_allocated() if device=='cuda' else None,'peak_reserved':torch.cuda.max_memory_reserved() if device=='cuda' else None,'result':result,'note':'model forward only; excludes preprocessing and postprocessing'}
    (out/'result.json').write_text(json.dumps(payload,indent=2,ensure_ascii=False),encoding='utf-8')
except Exception:
    (out/'error.txt').write_text(traceback.format_exc(),encoding='utf-8'); raise
