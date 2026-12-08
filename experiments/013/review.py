import json,sys,math
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
H=Path(__file__).resolve().parent;B=H.parent/'003';sys.path.insert(0,str(B));from evaluate import iou,norm,aliases
images=[json.loads(s) for s in (B/'images.jsonl').read_text(encoding='utf8').splitlines()];gt={r['id']:r for r in map(json.loads,(B/'annotations.jsonl').read_text(encoding='utf8').splitlines())};font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',16);out=H/'review';out.mkdir(exist_ok=True)
for group in ('holding','person_on','wearing','object_on'):
 items=[r for r in images if gt[r['id']]['group']==group];sheet=Image.new('RGB',(1200,1500),'white');draw=ImageDraw.Draw(sheet)
 for k,rec in enumerate(items):
  img=Image.open(B/rec['path']).convert('RGB');img.thumbnail((550,260));x=(k%2)*600;y=(k//2)*300;sheet.paste(img,(x,y));nodes=json.loads((H/'runs/gemma'/(rec['id']+'.json')).read_text())['nodes'];t=gt[rec['id']]
  for side,color in [('subject','lime'),('object','red')]:
   box=t[side]['bbox'];xy=[x+box[0]*img.width,y+box[1]*img.height,x+box[2]*img.width,y+box[3]*img.height];draw.rectangle(xy,outline=color,width=3);cand=[n for n in nodes if norm(n['label'],aliases)==t[side]['label']]
   if cand:
    best=max(cand,key=lambda n:iou(n['bbox'],box));b=best['bbox'];xy=[x+b[0]*img.width,y+b[1]*img.height,x+b[2]*img.width,y+b[3]*img.height];draw.rectangle(xy,outline='cyan',width=2)
  draw.text((x,y+263),f"{rec['id']} {t['subject']['label']} / {t['object']['label']}",font=font,fill='black')
 sheet.save(out/(group+'.jpg'),quality=90)
print('wrote 4 review sheets: GT subject green/object red; best same-class Gemma candidate cyan')
