"""RelTR exploratory single-image smoke test; local upstream source required."""
import argparse,json,sys,time,traceback
from pathlib import Path
import torch
import torchvision.transforms as T
from PIL import Image

root=Path(__file__).resolve().parent
out=root/'results/reltr-smoke'; out.mkdir(parents=True,exist_ok=True)
try:
    sys.path.insert(0,str(Path('.local/sources/RelTR-main').resolve()))
    import inference
    import models.backbone as backbone
    backbone.is_main_process=lambda:False # checkpoint already contains backbone weights
    args=inference.get_args_parser().parse_args([])
    start=time.perf_counter(); model,_,_=inference.build_model(args)
    with torch.serialization.safe_globals([argparse.Namespace]):
        ckpt=torch.load('.local/weights/reltr-vg.pth',map_location='cpu',weights_only=True)
    model.load_state_dict(ckpt['model']); model=model.to('cuda').eval(); torch.cuda.synchronize()
    load=time.perf_counter()-start
    image=Image.open(root/'images/synthetic/synthetic_01.png').convert('RGB')
    transform=T.Compose([T.Resize(800),T.ToTensor(),T.Normalize([.485,.456,.406],[.229,.224,.225])])
    x=transform(image).unsqueeze(0).to('cuda'); times=[]
    torch.cuda.reset_peak_memory_stats()
    for _ in range(6):
        torch.cuda.synchronize(); t=time.perf_counter()
        with torch.inference_mode(): pred=model(x)
        torch.cuda.synchronize(); times.append(time.perf_counter()-t)
    result={k:v.cpu().tolist() for k,v in pred.items() if isinstance(v,torch.Tensor)}
    payload={'device':'cuda','image':'synthetic_01.png','input_shape':list(x.shape),'load_seconds':load,'first_forward_seconds':times[0],'warmups_seconds':times[1:3],'measured_forward_seconds':times[3:],'peak_allocated':torch.cuda.max_memory_allocated(),'peak_reserved':torch.cuda.max_memory_reserved(),'output':result}
    (out/'raw.json').write_text(json.dumps(payload),encoding='utf-8')
except Exception:
    (out/'error.txt').write_text(traceback.format_exc(),encoding='utf-8'); raise
