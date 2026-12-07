"""RelTR fixed Open Images batch-one diagnostic; no annotations passed in."""
import argparse,ast,hashlib,json,sys,time,traceback
from pathlib import Path
import torch
import torchvision.transforms as T
from PIL import Image
root=Path(__file__).resolve().parent
subset=sys.argv[1] if len(sys.argv)>1 else 'openimages';assert subset in ('openimages','additional','meals','synthetic2d')
out=root/'results'/f'reltr-{subset}-v1';out.mkdir(parents=True,exist_ok=True)
source=Path('.local/sources/RelTR-main').resolve();sys.path.insert(0,str(source))
try:
    import inference
    import models.backbone as backbone
    tree=ast.parse((source/'inference.py').read_text(encoding='utf-8'))
    main=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='main')
    vocab={}
    for item in main.body:
        if isinstance(item,ast.Assign) and len(item.targets)==1 and isinstance(item.targets[0],ast.Name) and item.targets[0].id in ('CLASSES','REL_CLASSES'):
            vocab[item.targets[0].id]=ast.literal_eval(item.value)
    backbone.is_main_process=lambda:False
    args=inference.get_args_parser().parse_args([]);t=time.perf_counter();model,_,_=inference.build_model(args)
    with torch.serialization.safe_globals([argparse.Namespace]): ckpt=torch.load('.local/weights/reltr-vg.pth',map_location='cpu',weights_only=True)
    model.load_state_dict(ckpt['model']);model=model.to('cuda').eval();torch.cuda.synchronize();load=time.perf_counter()-t
    transform=T.Compose([T.Resize(800),T.ToTensor(),T.Normalize([.485,.456,.406],[.229,.224,.225])])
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
    cfg={'images':[x['id'] for x in records],'preprocess':'torchvision resize shortest side 800, tensor, ImageNet normalization','threshold':0.3,'top_k':10,'warmups':2,'timing':'forward only with CUDA synchronization','gt_input':False,'model_source':'results/model-sources.json'}
    (out/'config.json').write_text(json.dumps(cfg,indent=2),encoding='utf-8')
    for rec in records:
        p=Path(rec['path']) if rec.get('local_path') else root/rec['path'];assert hashlib.sha256(p.read_bytes()).hexdigest()==rec['sha256']
        im=Image.open(p).convert('RGB');x=transform(im).unsqueeze(0).to('cuda');torch.cuda.reset_peak_memory_stats();times=[]
        for _ in range(6):
            torch.cuda.synchronize();t=time.perf_counter()
            with torch.inference_mode(): pred=model(x)
            torch.cuda.synchronize();times.append(time.perf_counter()-t)
        rel=pred['rel_logits'].softmax(-1)[0,:,:-1];sub=pred['sub_logits'].softmax(-1)[0,:,:-1];obj=pred['obj_logits'].softmax(-1)[0,:,:-1]
        rs,ri=rel.max(-1);ss,si=sub.max(-1);os,oi=obj.max(-1)
        selected=torch.nonzero((rs>.3)&(ss>.3)&(os>.3),as_tuple=True)[0]
        selected=selected[torch.argsort(-(rs[selected]*ss[selected]*os[selected]))[:10]]
        def xyxy(v):
            cx,cy,w,h=map(float,v);return [cx-w/2,cy-h/2,cx+w/2,cy+h/2]
        triples=[]
        for idx in selected.tolist():
            triples.append({'query_id':idx,'subject':vocab['CLASSES'][int(si[idx])],'predicate':vocab['REL_CLASSES'][int(ri[idx])],'object':vocab['CLASSES'][int(oi[idx])],'subject_bbox_xyxy':xyxy(pred['sub_boxes'][0,idx]),'object_bbox_xyxy':xyxy(pred['obj_boxes'][0,idx]),'subject_score':float(ss[idx]),'relation_score':float(rs[idx]),'object_score':float(os[idx]),'bbox_kind':'unspecified'})
        raw={k:v.cpu().tolist() for k,v in pred.items() if isinstance(v,torch.Tensor)}
        payload={'image_id':rec['id'],'image_sha256':rec['sha256'],'input_shape':list(x.shape),'timings_seconds':times,'peak_allocated':torch.cuda.max_memory_allocated(),'peak_reserved':torch.cuda.max_memory_reserved(),'triples':triples,'native_tensors':raw}
        (out/(rec['id']+'.json')).write_text(json.dumps(payload),encoding='utf-8')
    (out/'run.json').write_text(json.dumps({'status':'complete','count':len(records),'model_load_seconds':load,'torch':torch.__version__,'gpu':torch.cuda.get_device_name(0)},indent=2))
except Exception:
    (out/'error.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
