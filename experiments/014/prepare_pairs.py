import hashlib,itertools,json,math
from pathlib import Path
from PIL import Image
H=Path(__file__).resolve().parent;R=H.parents[1];B=R/'experiments/003';C=H/'crops';C.mkdir(exist_ok=True)
pre=json.loads((H/'preflight.json').read_text(encoding='utf8')); rows=[]
for rec in pre['dataset']:
 i=rec['id'];p=B/'images'/f'{i}.jpg';assert hashlib.sha256(p.read_bytes()).hexdigest()==rec['expected_sha256'];q=R/'experiments/004/runs/direct1536'/f'{i}-direct.json';assert hashlib.sha256(q.read_bytes()).hexdigest()==rec['candidate_sha256'];nodes=json.loads(q.read_text(encoding='utf8'))['graph']['nodes'];im=Image.open(p).convert('RGB');w,h=im.size
 for a,b in itertools.combinations(nodes,2):
  boxes=[a['bbox'],b['bbox']];xmin=min(z[0] for z in boxes);ymin=min(z[1] for z in boxes);xmax=max(z[2] for z in boxes);ymax=max(z[3] for z in boxes);mx=.05*(xmax-xmin);my=.05*(ymax-ymin);xy=[max(0,math.floor((xmin-mx)*w)),max(0,math.floor((ymin-my)*h)),min(w,math.ceil((xmax+mx)*w)),min(h,math.ceil((ymax+my)*h))];assert xy[0]<xy[2] and xy[1]<xy[3];key=f"{i}-{a['id']}-{b['id']}";dst=C/f'{key}.jpg';im.crop(xy).save(dst,quality=95,subsampling=0);raw=dst.read_bytes();local=[]
  for n in (a,b):
   box=n['bbox'];local.append({'id':n['id'],'label':n['label'],'bbox_crop_xyxy':[round((box[0]*w-xy[0])/(xy[2]-xy[0]),5),round((box[1]*h-xy[1])/(xy[3]-xy[1]),5),round((box[2]*w-xy[0])/(xy[2]-xy[0]),5),round((box[3]*h-xy[1])/(xy[3]-xy[1]),5)]})
  rows.append({'key':key,'image_id':i,'nodes':[a,b],'crop_nodes':local,'crop_xyxy':xy,'crop_sha256':hashlib.sha256(raw).hexdigest(),'crop_path':f'crops/{key}.jpg','image_sha256':rec['image_sha256']})
assert len(rows)==pre['candidate_pairs'];(H/'pairs.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf8');print('pairs',len(rows))
