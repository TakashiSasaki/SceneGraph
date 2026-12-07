"""Compare each detector box with the fixed annotated dog box."""
import json
from pathlib import Path
root=Path(__file__).resolve().parents[2]
data=json.loads((root/'experiments/002/dino-phrase-probe/result.json').read_text(encoding='utf-8'))
manifest=json.loads((root/'experiments/001/core_real_manifest.json').read_text(encoding='utf-8'))
rec=next(x for x in manifest['records'] if x['id']==data['image_id']);gt=rec['relations'][0];b=[float(gt[k]) for k in ('XMin2','YMin2','XMax2','YMax2')]
def iou(a,b):
    overlap=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]));union=max(0,a[2]-a[0])*max(0,a[3]-a[1])+max(0,b[2]-b[0])*max(0,b[3]-b[1])-overlap
    return overlap/union if union else 0
rows=[]
for x in data['runs']:
    native=x['native'];result=[]
    for label,score,p in zip(native['text_labels'],native['scores'],native['boxes']):
        a=[p[0]/rec['width'],p[1]/rec['height'],p[2]/rec['width'],p[3]/rec['height']]
        result.append({'label':label,'score':score,'dog_iou':iou(a,b)})
    rows.append({'prompt':x['prompt'],'detections':result})
(root/'experiments/002/dino-phrase-probe/analysis.json').write_text(json.dumps({'gt_source':'Open Images relation object box','image_id':rec['id'],'runs':rows},indent=2),encoding='utf-8')
