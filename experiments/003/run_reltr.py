"""RelTR stage: image manifests only; output native and graph per image."""
import argparse,ast,hashlib,json,sys,time,traceback
from pathlib import Path
import torch
import torchvision.transforms as T
from PIL import Image

HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];OUT=HERE/'runs/reltr';OUT.mkdir(parents=True,exist_ok=True)
cfg=json.loads((HERE/'config.json').read_text());images=[json.loads(x) for x in (HERE/'images.jsonl').read_text(encoding='utf-8').splitlines()]
source=ROOT/'.local/sources/RelTR-main';sys.path.insert(0,str(source));import inference;import models.backbone as backbone
files=json.loads((ROOT/'experiments/001/results/model-sources.json').read_text());weight=ROOT/'.local/weights/reltr-vg.pth'
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(8*1024*1024),b''):h.update(chunk)
    return h.hexdigest()
assert digest(weight)==files['reltr']['checkpoint_sha256'];assert digest(ROOT/'.local/RelTR-main.zip')==files['reltr']['archive_sha256']
tree=ast.parse((source/'inference.py').read_text(encoding='utf-8'));main=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='main');vocab={}
for x in main.body:
    if isinstance(x,ast.Assign) and len(x.targets)==1 and isinstance(x.targets[0],ast.Name) and x.targets[0].id in ('CLASSES','REL_CLASSES'):vocab[x.targets[0].id]=ast.literal_eval(x.value)
backbone.is_main_process=lambda:False;args=inference.get_args_parser().parse_args([]);start=time.perf_counter();model,_,_=inference.build_model(args)
with torch.serialization.safe_globals([argparse.Namespace]):ckpt=torch.load(weight,map_location='cpu',weights_only=True)
model.load_state_dict(ckpt['model']);assert torch.cuda.is_available();model=model.to('cuda').eval();torch.cuda.synchronize();load=time.perf_counter()-start
transform=T.Compose([T.Resize(800),T.ToTensor(),T.Normalize([.485,.456,.406],[.229,.224,.225])]);summary=[]
for record in images:
    output={'image_id':record['id'],'image_sha256':record['sha256'],'status':'failed','nodes':[],'edges':[]};t=time.perf_counter();torch.cuda.reset_peak_memory_stats()
    try:
        path=HERE/record['path'];assert digest(path)==record['sha256'];img=Image.open(path).convert('RGB');x=transform(img).unsqueeze(0).to('cuda')
        with torch.inference_mode():pred=model(x)
        torch.cuda.synchronize();rel=pred['rel_logits'].softmax(-1)[0,:,:-1];sub=pred['sub_logits'].softmax(-1)[0,:,:-1];obj=pred['obj_logits'].softmax(-1)[0,:,:-1]
        rs,ri=rel.max(-1);ss,si=sub.max(-1);os,oi=obj.max(-1);th=cfg['reltr']['threshold'];selected=torch.nonzero((rs>th)&(ss>th)&(os>th),as_tuple=True)[0];selected=selected[torch.argsort(-(rs[selected]*ss[selected]*os[selected]))[:cfg['reltr']['top_k']]]
        def xyxy(v):
            cx,cy,w,h=map(float,v);return [cx-w/2,cy-h/2,cx+w/2,cy+h/2]
        for j,idx in enumerate(selected.tolist()):
            a=f'q{idx}s';b=f'q{idx}o';output['nodes'].extend([{'id':a,'label':vocab['CLASSES'][int(si[idx])],'bbox':xyxy(pred['sub_boxes'][0,idx]),'score':float(ss[idx])},{'id':b,'label':vocab['CLASSES'][int(oi[idx])],'bbox':xyxy(pred['obj_boxes'][0,idx]),'score':float(os[idx])}]);output['edges'].append({'subject_id':a,'predicate':vocab['REL_CLASSES'][int(ri[idx])],'object_id':b,'score':float(rs[idx]),'query':idx})
        output['native_tensors']={k:v.cpu().tolist() for k,v in pred.items() if isinstance(v,torch.Tensor)}
        output.update({'status':'ok','input_shape':list(x.shape),'elapsed_seconds':time.perf_counter()-t,'peak_allocated_bytes':torch.cuda.max_memory_allocated(),'peak_reserved_bytes':torch.cuda.max_memory_reserved()})
    except Exception:output['error']=traceback.format_exc()
    (OUT/(record['id']+'.json')).write_text(json.dumps(output,ensure_ascii=False),encoding='utf-8');summary.append({'id':record['id'],'status':output['status']});(OUT/'summary.json').write_text(json.dumps(summary,indent=2));print(len(summary),record['id'],output['status'],flush=True)
(OUT/'environment.json').write_text(json.dumps({'model_load_seconds':load,'torch':torch.__version__,'gpu':torch.cuda.get_device_name(0),'model':files['reltr']},indent=2))
