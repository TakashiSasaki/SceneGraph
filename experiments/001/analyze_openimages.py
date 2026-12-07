"""Exploratory post-hoc diagnostic of one selected GT relationship per image."""
import json
from pathlib import Path
root=Path(__file__).resolve().parent
names={'/m/03bt1vf':'Woman','/m/03k3r':'Horse','/m/04bcr3':'Table','/m/04dr76w':'Bottle','/m/0bt9lr':'Dog'}
gt=json.loads((root/'core_real_manifest.json').read_text(encoding='utf-8'))['records']
dino={x['image_id']:x for x in map(json.loads,(root/'results/dino-openimages-v1/results.jsonl').read_text(encoding='utf-8').splitlines())}
def box(r,n):return [float(r[f'XMin{n}']),float(r[f'YMin{n}']),float(r[f'XMax{n}']),float(r[f'YMax{n}'])]
def iou(a,b):
    area=lambda x:max(0,x[2]-x[0])*max(0,x[3]-x[1])
    overlap=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    return overlap/(area(a)+area(b)-overlap) if area(a)+area(b)>overlap else 0
out=[]
for x in gt:
    if x['dataset']!='openimages-v6-validation':continue
    rel=x['relations'][0];subject=names[rel['LabelName1']].lower();obj=names[rel['LabelName2']].lower();predicate={'holds':'holding','on':'on'}.get(rel['RelationshipLabel'],rel['RelationshipLabel'])
    d=dino[x['id']]['normalized']['nodes']
    best=[]
    for n,label in ((1,subject),(2,obj)):
        matches=[iou(v['bbox_xyxy_normalized'],box(rel,n)) for v in d if v['label'].strip().lower() in (label,'a '+label)]
        best.append(max(matches,default=0))
    reltr=json.loads((root/'results/reltr-openimages-v1'/(x['id']+'.json')).read_text(encoding='utf-8'))
    matches=[t for t in reltr['triples'] if t['subject']==subject and t['object']==obj and t['predicate']==predicate]
    passes=[{'subject_iou':iou(t['subject_bbox_xyxy'],box(rel,1)),'object_iou':iou(t['object_bbox_xyxy'],box(rel,2))} for t in matches]
    out.append({'image_id':x['id'],'gt':[subject,rel['RelationshipLabel'],obj],'dino_best_iou':best,'dino_both_iou_0_5':all(v>=.5 for v in best),'reltr_label_matches':passes,'reltr_joint_iou_0_5':any(v['subject_iou']>=.5 and v['object_iou']>=.5 for v in passes)})
dest=root/'results/openimages-diagnostic.json'
dest.write_text(json.dumps({'scope':'exploratory post-hoc exact-label mapping; one annotated positive per image; no precision or generalization claim','mapping':'holds -> holding; on -> on; labels matched exactly; compound phrases not credited','bbox_rule':'IoU >= 0.5 for both boxes','records':out},indent=2),encoding='utf-8')
