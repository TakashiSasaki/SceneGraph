"""Freeze the 8 COCO and 4 Open Images core records after pre-inference review."""
import hashlib,json,shutil
from pathlib import Path
import pyarrow.parquet as pq
from PIL import Image

root=Path(__file__).resolve().parent
old=json.loads((root/'coco_candidates.json').read_text(encoding='utf-8'))
ids=[x['image_id'] for x in old['images'] if x['image_id']!=231097]+[237517]
source=json.loads(Path('.local/coco_instances_val2017.json').read_text(encoding='utf-8'))
licenses={x['id']:x for x in source['licenses']}
annotations={i:[] for i in ids}
for a in source['annotations']:
    if a['image_id'] in annotations: annotations[a['image_id']].append(a)
table=pq.read_table('.local/data/coco-mirror/data/images/val2017/val2017-00000-of-00001.parquet',filters=[('image_id','in',ids)])
dest=Path('.local/data/coco-core');dest.mkdir(parents=True,exist_ok=True)
records=[]
for row in table.to_pylist():
    i=row['image_id']; b=row['image']['bytes']; path=dest/row['file_name'];path.write_bytes(b)
    records.append({'dataset':'coco2017','id':str(i),'path':path.as_posix(),'sha256':hashlib.sha256(b).hexdigest(),'width':row['width'],'height':row['height'],'license':licenses[row['license']],'flickr_url':row['flickr_url'],'source_mirror':'https://huggingface.co/datasets/srishti-kaushik/COCO-2017/tree/3e3628d52b78d7e18860087b297efeb282b5a6a1','annotation_scope':'COCO instances; missing categories unassessed','annotations':annotations[i],'selection':'ranked candidates; meal A selected after visual review' if i==237517 else 'ranked pre-inference candidate'})
oi=json.loads(Path('.local/data/openimages/review.json').read_text(encoding='utf-8'))
out=root/'images/openimages';out.mkdir(parents=True,exist_ok=True)
for n in [0,1,6,7]:
    row=oi['candidates'][n];src=Path('.local/data/openimages')/(row['id']+'.jpg'); dst=out/(row['id']+'.jpg');shutil.copyfile(src,dst)
    with Image.open(dst) as im: w,h=im.size
    records.append({'dataset':'openimages-v6-validation','id':row['id'],'path':dst.relative_to(root).as_posix(),'sha256':row['sha256'],'width':w,'height':h,'source_url':row['source_url'],'metadata':row['metadata'],'annotation_scope':'selected Open Images relationship annotations; other relationships unassessed','relations':row['relations'],'selection':row['category']+' ranked pre-inference; visual review'})
assert len(records)==12 and len({r['sha256'] for r in records})==12
records.sort(key=lambda x:(x['dataset'],x['id']))
(root/'core_real_manifest.json').write_text(json.dumps({'status':'frozen image identities; manual food annotations pending','records':records,'meal_a_rejections':'ranked candidates 0 through 10 rejected by visual review: single dish, no visible meal table, or no prepared multi-dish table; selected index 11','annotation_source':'https://storage.googleapis.com/openimages/v6/oidv6-validation-annotations-vrd.csv'},ensure_ascii=False,indent=2),encoding='utf-8')
