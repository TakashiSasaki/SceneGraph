import json,itertools,math,hashlib,shutil
from pathlib import Path
from PIL import Image
H=Path(__file__).resolve().parent;B=H.parent/'003';C=H/'crops';C.mkdir(exist_ok=True);imgs=[json.loads(s) for s in (B/'images.jsonl').read_text(encoding='utf8').splitlines()];old=[json.loads(s) for s in (H.parent/'008/groups.jsonl').read_text(encoding='utf8').splitlines()];rows=[]
for rec in imgs:
 i=rec['id'];g=next(x for x in old if x['image_id']==i and x['source']=='oracle');dst=C/(i+'-oracle.jpg');shutil.copyfile(H.parent/'008'/g['crop_path'],dst);assert hashlib.sha256(dst.read_bytes()).hexdigest()==g['crop_sha256'];rows.append({'id':i,'source':'oracle','count':2,'nodes':g['nodes'],'crop_path':'crops/'+dst.name,'crop_sha256':g['crop_sha256'],'crop_pixel_xyxy':g['crop_pixel_xyxy'],'source_sha256':rec['sha256']})
for rec in imgs:
 i=rec['id'];p=H.parent/'004/runs/direct1536'/(i+'-direct.json');r=json.loads(p.read_text());assert r['status']=='ok';nodes=r['graph']['nodes'][:4];im=Image.open(B/rec['path']).convert('RGB');w,h=im.size
 for k in range(2,min(4,len(nodes))+1):
  for grp in itertools.combinations(nodes,k):
   boxes=[n['bbox'] for n in grp];xmin=min(b[0] for b in boxes);ymin=min(b[1] for b in boxes);xmax=max(b[2] for b in boxes);ymax=max(b[3] for b in boxes);mx=.05*(xmax-xmin);my=.05*(ymax-ymin);xy=[max(0,math.floor((xmin-mx)*w)),max(0,math.floor((ymin-my)*h)),min(w,math.ceil((xmax+mx)*w)),min(h,math.ceil((ymax+my)*h))];assert xy[0]<xy[2] and xy[1]<xy[3];name=i+'-qwen-'+'-'.join(n['id'] for n in grp)+'.jpg';dst=C/name;im.crop(tuple(xy)).save(dst,quality=95,subsampling=0);rows.append({'id':i,'source':'qwen','count':k,'nodes':list(grp),'crop_path':'crops/'+name,'crop_sha256':hashlib.sha256(dst.read_bytes()).hexdigest(),'crop_pixel_xyxy':xy,'source_sha256':rec['sha256']})
(H/'groups.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in rows),encoding='utf8');from collections import Counter;print(len(rows),Counter((x['source'],x['count']) for x in rows))
