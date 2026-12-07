"""Experimental PGSG adapter: image + original size only, no ground truth.

Uses pinned official source and weight. Compatibility overrides are kept here,
not written into upstream source. Raw generated token strings are captured.
"""
import hashlib,json,os,sys,time,traceback,types
from pathlib import Path
root=Path(__file__).resolve().parent
hypothesis=len(sys.argv)>1 and sys.argv[1]=='hypothesis-rel-30528'
all_images=len(sys.argv)>2 and sys.argv[2]=='all'
assert not all_images or hypothesis
out=root/'results'/('pgsg-all-rel-30528' if all_images else 'pgsg-smoke-rel-30528' if hypothesis else 'pgsg-smoke');out.mkdir(parents=True,exist_ok=True)
src=Path('.local/sources/Pix2Grp_CVPR2024-main').resolve();sys.path.insert(0,str(src))
try:
    import torch
    from PIL import Image
    from omegaconf import OmegaConf
    import lavis
    from lavis.models.blip_models.blip_det import StageBertTokenizer
    from lavis.models.blip_models.blip_rel_det_pgsg import BlipRelDetectionPGSG
    from lavis.processors.blip_processors import BlipDetImageEvalProcessor
    tokenizer_path=Path('.local/weights/bert-base-uncased').resolve()
    def init_tokenizer(cls):
        t=StageBertTokenizer.from_pretrained(str(tokenizer_path),local_files_only=True);v=len(t)
        t.add_special_tokens({'bos_token':'[DEC]'});t.add_special_tokens({'additional_special_tokens':['[ENC]']});t.enc_token_id=t.additional_special_tokens_ids[0]
        for token,attr in [('[CORD]','obj_coord_token_id'),('[OBJ]','obj_s_token_id'),('[OBJ/]','obj_e_token_id'),('[NOS]','noise_token_id')]:
            t.add_tokens([token]);setattr(t,attr,len(t)-1)
        if hypothesis:
            t.add_tokens(['[REL]'])
            assert t.convert_tokens_to_ids('[rel]')==30528
        return t,v,len(t)-v
    BlipRelDetectionPGSG.init_tokenizer=classmethod(init_tokenizer)
    load_records=[];original_load=BlipRelDetectionPGSG.load_checkpoint
    def record_load(self,*args,**kwargs):
        result=original_load(self,*args,**kwargs);load_records.append({'missing_keys':result.missing_keys,'unexpected_keys':result.unexpected_keys});return result
    BlipRelDetectionPGSG.load_checkpoint=record_load
    base=OmegaConf.load(src/'lavis/configs/models/blip_vrd_base_vg.yaml').model
    evaluation=OmegaConf.load(src/'lavis/projects/blip/eval/rel_det_vg_pgsg_eval_ov.yaml').model
    cfg=OmegaConf.merge(base,evaluation)
    cfg.finetuned=str(Path('.local/weights/pgsg/vg_ov_sgg.pth').resolve());cfg.cate_dict_url=str(src/'all_categories_dict/vg/vg_motif_anno/categories_dict.json');cfg.load_finetuned=True
    (out/'config.yaml').write_text(OmegaConf.to_yaml(cfg),encoding='utf-8')
    torch.manual_seed(20261207);t=time.perf_counter()
    model=BlipRelDetectionPGSG.from_config(cfg).eval().to('cuda');torch.cuda.synchronize();load=time.perf_counter()-t
    (out/'checkpoint-load.json').write_text(json.dumps(load_records,indent=2),encoding='utf-8')
    if not load_records or load_records[-1]['missing_keys']:raise RuntimeError('checkpoint load has missing keys; inspect checkpoint-load.json')
    manifest=json.loads((root/'core_real_manifest.json').read_text(encoding='utf-8'))
    if all_images:
        records=[{'id':x['dataset']+'_'+x['id'],'path':x['path'],'sha256':x['sha256'],'local_path':x['dataset']=='coco2017'} for x in manifest['records']]
        records.extend({'id':'extra_'+str(x['id']),'path':x['path'],'sha256':x['sha256']} for x in json.loads((root/'extra_real_manifest.json').read_text(encoding='utf-8'))['records'])
        records.extend({'id':'3d_'+x['id'],'path':'images/synthetic3d/'+x['image'],'sha256':x['sha256']} for x in json.loads((root/'images/synthetic3d/manifest.json').read_text(encoding='utf-8')))
        records.extend({'id':x['id'],'path':x['path'],'sha256':x['sha256']} for x in json.loads((root/'images/synthetic/manifest.json').read_text(encoding='utf-8')))
    else: records=[next(x for x in manifest['records'] if x['id']=='71c3ba0d76771bd1')]
    processor=BlipDetImageEvalProcessor(image_size=384)
    captured={};original=model.seq2instance
    def capture(self,decoder_out,raw_caption,*args,**kwargs):
        captured['raw_tokens']=raw_caption
        captured['raw_token_ids']=decoder_out['sequences'].detach().cpu().tolist()
        (out/(rec['id']+'-raw-tokens.json' if all_images else 'raw-tokens.json')).write_text(json.dumps({'tokens':raw_caption,'token_ids':captured['raw_token_ids']},ensure_ascii=False,indent=2),encoding='utf-8')
        return original(decoder_out,raw_caption,*args,**kwargs)
    model.seq2instance=types.MethodType(capture,model)
    model._gtpostprocess=types.MethodType(lambda self,targets:([],[]),model)
    def convert(x):
        if isinstance(x,torch.Tensor):return x.detach().cpu().tolist()
        if isinstance(x,dict):return {k:convert(v) for k,v in x.items()}
        if isinstance(x,(list,tuple)):return [convert(v) for v in x]
        if hasattr(x,'bbox') and hasattr(x,'extra_fields'):return {'bbox':convert(x.bbox),'fields':convert(x.extra_fields),'size':x.size,'mode':x.mode}
        if isinstance(x,(str,int,float,bool)) or x is None:return x
        return repr(x)
    summary=[]
    for rec in records:
        captured.clear();torch.manual_seed(20261207);t=time.perf_counter()
        try:
            p=Path(rec['path']) if rec.get('local_path') else root/rec['path'];assert hashlib.sha256(p.read_bytes()).hexdigest()==rec['sha256']
            im=Image.open(p).convert('RGB');processed,_=processor(im,None);tensor=processed.unsqueeze(0).to('cuda')
            targets=[{'orig_size':torch.tensor([im.height,im.width],device='cuda')}]
            torch.cuda.reset_peak_memory_stats();torch.cuda.synchronize();t=time.perf_counter()
            with torch.inference_mode():predictions,_,_=model.generate({'image':tensor,'targets':targets},use_nucleus_sampling=False,num_beams=1,max_length=56)
            torch.cuda.synchronize();elapsed=time.perf_counter()-t
            result={'status':'complete','image_id':rec['id'],'image_sha256':rec['sha256'],'input_shape':list(tensor.shape),'metadata_input_only':['orig_size'],'gt_input':False,'load_seconds':load,'inference_seconds':elapsed,'peak_allocated':torch.cuda.max_memory_allocated(),'peak_reserved':torch.cuda.max_memory_reserved(),'max_length':56,'beams':1,'sampling':False,'seed':20261207,'tokenizer_hypothesis':'30528 is [REL]' if hypothesis else None,'raw_tokens':captured.get('raw_tokens'),'raw_token_ids':captured.get('raw_token_ids'),'predictions':convert(predictions),'torch':torch.__version__}
        except Exception:
            result={'status':'failed','image_id':rec['id'],'image_sha256':rec['sha256'],'error':traceback.format_exc(),'raw_tokens':captured.get('raw_tokens'),'raw_token_ids':captured.get('raw_token_ids'),'tokenizer_hypothesis':'30528 is [REL]' if hypothesis else None}
        (out/(rec['id']+'.json' if all_images else 'result.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        summary.append({'image_id':rec['id'],'status':result['status']})
        (out/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
except Exception:
    (out/'error.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
