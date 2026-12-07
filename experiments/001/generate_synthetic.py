from pathlib import Path
import hashlib, json
from PIL import Image, ImageDraw, __version__ as pillow_version

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'images' / 'synthetic'
OUT.mkdir(parents=True, exist_ok=True)
cases = [
    ([(100, 180, 300, 380, 'rectangle', 'red'), (600, 180, 800, 380, 'ellipse', 'blue')], (960,640)),
    ([(600, 180, 800, 380, 'rectangle', 'red'), (100, 180, 300, 380, 'ellipse', 'blue')], (960,640)),
    ([(100, 180, 300, 380, 'rectangle', 'red'), (600, 180, 800, 380, 'ellipse', 'blue')], (960,640)),
    ([(100, 180, 300, 380, 'rectangle', 'blue'), (600, 180, 800, 380, 'ellipse', 'red')], (960,640)),
    ([(100, 200, 220, 320, 'ellipse', 'red')], (960,640)),
    ([(x, 200, x+120, 320, 'ellipse', 'red') for x in (100,400,700)], (960,640)),
    ([(100, 180, 300, 380, 'rectangle', 'red'), (600, 180, 800, 380, 'ellipse', 'blue')], (960,640)),
    ([(200, 180, 400, 380, 'rectangle', 'red'), (300, 180, 500, 380, 'ellipse', 'blue')], (960,640)),
    ([(96, 128, 288, 320, 'rectangle', 'red'), (576, 320, 768, 512, 'ellipse', 'blue')], (960,640)),
    ([(64, 192, 192, 480, 'rectangle', 'red'), (384, 480, 512, 768, 'ellipse', 'blue')], (640,960)),
    ([], (960,640)),
    ([(-70, 200, 130, 400, 'rectangle', 'red')], (960,640)),
]
manifest=[]
for i,(shapes,size) in enumerate(cases,1):
    im=Image.new('RGB',size,'white'); draw=ImageDraw.Draw(im); nodes=[]
    for x1,y1,x2,y2,kind,color in shapes:
        draw.rectangle((x1,y1,x2-1,y2-1),fill=color) if kind=='rectangle' else draw.ellipse((x1,y1,x2-1,y2-1),fill=color)
        nodes.append({'label':kind,'color':color,'bbox_xyxy_visible':[max(0,x1),max(0,y1),min(size[0],x2),min(size[1],y2)]})
    path=OUT / f'synthetic_{i:02}.png'; im.save(path)
    manifest.append({'id':path.stem,'pair_id':(i+1)//2,'path':path.relative_to(ROOT).as_posix(),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'size':size,'nodes':nodes,'generator':'generate_synthetic.py','pillow':pillow_version,'seed':20261207,'note':'bbox is visible clipped geometry; overlap not subtracted'})
(OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
