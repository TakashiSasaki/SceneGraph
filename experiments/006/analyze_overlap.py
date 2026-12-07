import json,sys
from pathlib import Path
H=Path(__file__).resolve().parent;sys.path.insert(0,str(H.parent/'003'));from evaluate import iou
rows=json.loads((H/'analysis.json').read_text())['per_image'];overlap=[];same=0;different=[]
for r in rows:
 i=r['id'];a=json.loads((H/'runs'/(i+'-dino_numeric.json')).read_text())['graph'];b=json.loads((H/'runs'/(i+'-dino_overlay.json')).read_text())['graph'];same+=a['edges']==b['edges'];n=a['nodes'];value=iou(n[0]['bbox'],n[1]['bbox'])
 if value>=.5:overlap.append({'id':i,'labels':[n[0]['label'],n[1]['label']],'iou':value})
 if a['edges']!=b['edges']:different.append(i)
out={'same_edge_arrays':same,'different_edge_arrays':different,'top2_iou_at_least_half':overlap};(H/'overlap-analysis.json').write_text(json.dumps(out,indent=2),encoding='utf8');print('same edge arrays',same,'overlapping top2',len(overlap))
