"""Generate GT review sheets; outputs are never used as model input."""
import json
from pathlib import Path
from PIL import Image,ImageDraw
H=Path(__file__).resolve().parent;images={r['id']:r for r in map(json.loads,(H/'images.jsonl').read_text(encoding='utf8').splitlines())};gt=[json.loads(x) for x in (H/'annotations.jsonl').read_text(encoding='utf8').splitlines()]
out=H/'analysis/gt-review';out.mkdir(parents=True,exist_ok=True)
for group in ('holding','person_on','wearing','object_on'):
    items=[x for x in gt if x['group']==group];canvas=Image.new('RGB',(1200,1500),'white');d=ImageDraw.Draw(canvas)
    for n,x in enumerate(items):
        rec=images[x['id']];im=Image.open(H/rec['path']).convert('RGB');draw=ImageDraw.Draw(im)
        for side,color in (('subject','lime'),('object','red')):
            b=x[side]['bbox'];draw.rectangle((b[0]*im.width,b[1]*im.height,b[2]*im.width,b[3]*im.height),outline=color,width=max(2,im.width//250))
        im.thumbnail((590,270));xx=n%2*600;yy=n//2*300;canvas.paste(im,(xx,yy));d.text((xx,yy+272),f"{n} {x['id']} {x['subject']['label']} {x['predicate']} {x['object']['label']}",fill='black')
    canvas.save(out/(group+'.jpg'),quality=88)
