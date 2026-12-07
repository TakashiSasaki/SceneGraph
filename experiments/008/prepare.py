import hashlib,json,math,itertools
from pathlib import Path
from PIL import Image
H=Path(__file__).resolve().parent;B=H.parent/'003';C=H/'crops';C.mkdir(exist_ok=True)
ims=[json.loads(s) for s in (B/'images.jsonl').read_text(encoding='utf8').splitlines()];gt={r['id']:r for r in map(json.loads,(B/'annotations.jsonl').read_text(encoding='utf8').splitlines())}
def overlap(a,b):return max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
def area(a):return max(0,a[2]-a[0])*max(0,a[3]-a[1])
def iou(a,b):
 inter=overlap(a,b);den=area(a)+area(b)-inter;return inter/den if den else 0
rows=[];selection=[]
for rec in ims:
 i=rec['id'];raw=(B/rec['path']).read_bytes();assert hashlib.sha256(raw).hexdigest()==rec['sha256'];im=Image.open(B/rec['path']).convert('RGB');d=json.loads((B/'runs/dino'/(i+'.json')).read_text());assert d['status']=='ok';accepted=[];discard=[];capped=[]
 for n in d['nodes']:
  bbox=[max(0,min(1,v)) if -.0001<=v<=1.0001 else v for v in n['bbox']];node={'id':n['id'],'label':n['label'],'bbox':bbox,'score':n['score']}
  if any(iou(bbox,a['bbox'])>=.8 for a in accepted):discard.append(node)
  elif len(accepted)<4:accepted.append(node)
  else:capped.append(node)
 selection.append({'id':i,'accepted':accepted,'discarded_overlap':discard,'discarded_cap':capped})
 sides=sorted(['subject','object'],key=lambda s:hashlib.sha256((i+'|'+s).encode()).hexdigest());oracle=[{'id':'n'+str(j+1),'label':gt[i][side]['label'],'bbox':gt[i][side]['bbox']} for j,side in enumerate(sides)]
 for source,nodes in [('oracle',oracle),('dino',accepted)]:
  for count in range(2,min(4,len(nodes))+1):
   for group in itertools.combinations(nodes,count):
    w,h=im.size;boxes=[x['bbox'] for x in group];xmin=min(x[0] for x in boxes);ymin=min(x[1] for x in boxes);xmax=max(x[2] for x in boxes);ymax=max(x[3] for x in boxes);mx=(xmax-xmin)*.05;my=(ymax-ymin)*.05;px=[max(0,math.floor((xmin-mx)*w)),max(0,math.floor((ymin-my)*h)),min(w,math.ceil((xmax+mx)*w)),min(h,math.ceil((ymax+my)*h))];assert px[0]<px[2] and px[1]<px[3]
    name=f"{i}-{source}-{'-'.join(x['id'] for x in group)}.jpg";path=C/name;im.crop(tuple(px)).save(path,quality=95,subsampling=0);cw=px[2]-px[0];ch=px[3]-px[1]
    def relative(n):
     b=n['bbox'];return {'id':n['id'],'label':n['label'],'bbox':[(b[0]*w-px[0])/cw,(b[1]*h-px[1])/ch,(b[2]*w-px[0])/cw,(b[3]*h-px[1])/ch]}
    contained=max((overlap(a,b)/min(area(a),area(b)) if min(area(a),area(b)) else 0) for a,b in itertools.combinations(boxes,2))
    rows.append({'image_id':i,'source':source,'count':count,'image_path':rec['path'],'image_sha256':rec['sha256'],'original_size':[w,h],'nodes':list(group),'crop_nodes':[relative(n) for n in group],'crop_path':'crops/'+name,'crop_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'crop_pixel_xyxy':px,'crop_area_fraction':cw*ch/(w*h),'max_pair_containment_fraction':contained})
(H/'groups.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf8');(H/'selection.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in selection),encoding='utf8');from collections import Counter;print('images',len(ims),'groups',len(rows),Counter((r['source'],r['count']) for r in rows))
