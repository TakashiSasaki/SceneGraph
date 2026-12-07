"""Save reviewed CC-BY Open Images and CC0 LOCO diagnostic examples."""
import hashlib,json,shutil,zipfile
from pathlib import Path
from PIL import Image
root=Path(__file__).resolve().parent;out=root/'images/extra';out.mkdir(parents=True,exist_ok=True);items=[]
oi=json.loads(Path('.local/data/openimages/extra-review.json').read_text(encoding='utf-8'))
for n in (2,3,7,8):
    x=oi[n];src=Path('.local/data/openimages')/(x['id']+'.jpg');dst=out/('oi_'+x['id']+'.jpg');shutil.copyfile(src,dst)
    with Image.open(dst) as im:w,h=im.size
    items.append({'dataset':'openimages-v6-validation','id':x['id'],'path':dst.relative_to(root).as_posix(),'sha256':x['sha256'],'width':w,'height':h,'source_url':x['source_url'],'metadata':x['metadata'],'annotations':x['annotations'],'group':x['group'],'selection':'ranked candidates, reviewed before inference','limitations':'indoor set lacks clear clutter; tools are screwdrivers rather than industrial parts'})
base=Path('.local/data/loco');review=json.loads((base/'review.json').read_text(encoding='utf-8'));z=zipfile.ZipFile(base/'dataset.zip')
for n in (0,6):
    row=review[n];im=row['image'];b=z.read(im['path'].lstrip('/'));assert hashlib.sha256(b).hexdigest()==row['sha256'];dst=out/f"loco_{im['id']}.jpg";dst.write_bytes(b)
    items.append({'dataset':'LOCO-subset-1-val','id':im['id'],'path':dst.relative_to(root).as_posix(),'sha256':row['sha256'],'width':im['width'],'height':im['height'],'source_archive':'https://go.mytum.de/239870','original_path':im['path'],'annotation_source':'https://github.com/tum-fml/loco/blob/main/rgb/loco-sub1-v1-val.json','license':'CC0-1.0 https://github.com/tum-fml/loco/blob/main/LICENSE','annotations':row['annotations'],'group':row['group'],'selection':'ranked candidates, reviewed before inference','limitations':'same dataset subset; correlated scenes possible'})
assert len(items)==6 and len({x['sha256'] for x in items})==6
(root/'extra_real_manifest.json').write_text(json.dumps({'records':items,'note':'usage-specific diagnostic set; scene and category gaps are explicit'},indent=2,ensure_ascii=False),encoding='utf-8')
