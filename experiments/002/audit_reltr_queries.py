"""Examine archived RelTR queries before confidence filtering and top-10."""
import ast,json,torch
from pathlib import Path
root=Path(__file__).resolve().parents[2];src=root/'.local/sources/RelTR-main/inference.py'
tree=ast.parse(src.read_text(encoding='utf-8'));main=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='main');vocab={}
for x in main.body:
    if isinstance(x,ast.Assign) and len(x.targets)==1 and isinstance(x.targets[0],ast.Name) and x.targets[0].id in ('CLASSES','REL_CLASSES'):vocab[x.targets[0].id]=ast.literal_eval(x.value)
names={'/m/03bt1vf':'woman','/m/03k3r':'horse','/m/04bcr3':'table','/m/04dr76w':'bottle','/m/0bt9lr':'dog'}
def box(r,i):return [float(r[f'XMin{i}']),float(r[f'YMin{i}']),float(r[f'XMax{i}']),float(r[f'YMax{i}'])]
def xyxy(b):cx,cy,w,h=b;return [cx-w/2,cy-h/2,cx+w/2,cy+h/2]
def iou(a,b):
    v=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]));union=max(0,a[2]-a[0])*max(0,a[3]-a[1])+max(0,b[2]-b[0])*max(0,b[3]-b[1])-v
    return v/union if union>0 else 0
out=[]
for rec in json.loads((root/'experiments/001/core_real_manifest.json').read_text(encoding='utf-8'))['records']:
    if rec['dataset']!='openimages-v6-validation':continue
    gt=rec['relations'][0];subject=names[gt['LabelName1']];obj=names[gt['LabelName2']];predicate={'holds':'holding','on':'on'}[gt['RelationshipLabel']]
    d=json.loads((root/'experiments/001/results/reltr-openimages-v1'/f"{rec['id']}.json").read_text());raw=d['native_tensors']
    sp=torch.tensor(raw['sub_logits'])[0].softmax(-1)[:,:-1];op=torch.tensor(raw['obj_logits'])[0].softmax(-1)[:,:-1];rp=torch.tensor(raw['rel_logits'])[0].softmax(-1)[:,:-1]
    sbox=raw['sub_boxes'][0];obox=raw['obj_boxes'][0];ranks=torch.argsort(-(sp.max(-1).values*op.max(-1).values*rp.max(-1).values));rank={int(idx):i+1 for i,idx in enumerate(ranks)}
    eligible=[int(i) for i in ranks if sp[i].max()>.3 and op[i].max()>.3 and rp[i].max()>.3];eligible_rank={i:n+1 for n,i in enumerate(eligible)};matches=[]
    for i,(sb,ob) in enumerate(zip(sbox,obox)):
        si=iou(xyxy(sb),box(gt,1));oi=iou(xyxy(ob),box(gt,2))
        if si>=.5 and oi>=.5:
            matches.append({'query':i,'subject_iou':si,'object_iou':oi,'predicted_subject':vocab['CLASSES'][int(sp[i].argmax())],'predicted_object':vocab['CLASSES'][int(op[i].argmax())],'predicted_relation':vocab['REL_CLASSES'][int(rp[i].argmax())],'target_subject_probability':float(sp[i,vocab['CLASSES'].index(subject)]),'target_object_probability':float(op[i,vocab['CLASSES'].index(obj)]),'target_relation_probability':float(rp[i,vocab['REL_CLASSES'].index(predicate)]),'raw_max_score_rank':rank[i],'rank_after_0_3_filter':eligible_rank.get(i)})
    matches.sort(key=lambda x:x['raw_max_score_rank'])
    out.append({'image_id':rec['id'],'gt':[subject,predicate,obj],'query_count':len(sbox),'both_bbox_iou_0_5_count':len(matches),'matching_queries':matches[:10],'note':'rank is across all queries before per-class threshold; not the post-filter top-10 rank'})
dest=root/'experiments/002/audit/reltr-query-analysis.json';dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(json.dumps(out,indent=2),encoding='utf-8')
