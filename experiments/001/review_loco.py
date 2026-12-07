"""Select ranked LOCO candidates and create an inspection sheet."""
import collections,hashlib,io,json,zipfile
from pathlib import Path
from PIL import Image,ImageDraw
base=Path('.local/data/loco'); data=json.loads((base/'annotations.json').read_text(encoding='utf-8'))
anns=collections.defaultdict(list)
for a in data['annotations']:anns[a['image_id']].append(a)
def rank(i):return hashlib.sha256(f'tufa15-sgg-v1.1|20261207|loco|val|{i}'.encode()).hexdigest()
groups=[lambda a:sum(x['category_id'] in (3,7) for x in a)>=5,lambda a:any(x['category_id'] in (5,11) for x in a)]
items=[];seen=set();z=zipfile.ZipFile(base/'dataset.zip')
for group,pred in enumerate(groups):
    for im in sorted(data['images'],key=lambda x:rank(x['id'])):
        if im['id'] in seen or not pred(anns[im['id']]):continue
        try:b=z.read(im['path'].lstrip('/'))
        except KeyError:continue
        seen.add(im['id']);items.append({'image':im,'group':'pallets-containers' if group==0 else 'vehicle','annotations':anns[im['id']],'sha256':hashlib.sha256(b).hexdigest()})
        if sum(x['group']==('pallets-containers' if group==0 else 'vehicle') for x in items)==6:break
sheet=Image.new('RGB',(1200,900),'white');draw=ImageDraw.Draw(sheet)
for n,item in enumerate(items):
    im=Image.open(io.BytesIO(z.read(item['image']['path'].lstrip('/')))).convert('RGB');im.thumbnail((390,200));x=n%3*400;y=n//3*225;sheet.paste(im,(x,y));draw.text((x,y+202),f"{n} {item['group']} id={item['image']['id']}",fill='black')
sheet.save('.local/loco-review.jpg',quality=90)
(base/'review.json').write_text(json.dumps(items,indent=2),encoding='utf-8')
