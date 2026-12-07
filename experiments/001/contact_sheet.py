import json
from pathlib import Path
from PIL import Image, ImageDraw
root=Path(__file__).resolve().parent
data=json.loads((root/'coco_candidates.json').read_text(encoding='utf-8'))
sheet=Image.new('RGB',(800,800),'white'); draw=ImageDraw.Draw(sheet)
for n,row in enumerate(data['images']):
    im=Image.open(row['path']).convert('RGB'); im.thumbnail((390,180))
    x,y=(n%2)*400,(n//2)*200
    sheet.paste(im,(x,y)); draw.text((x,y+180),f"{row['image_id']} people={row['person_count']} meal={row['meal_candidate']}",fill='black')
sheet.save('.local/coco-contact.png')
