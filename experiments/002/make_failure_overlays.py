"""Draw GT and selected archived predictions; see 001/ATTRIBUTION.md."""
import json
from pathlib import Path
from PIL import Image,ImageDraw
root=Path(__file__).resolve().parents[2];out=root/'experiments/002/audit/overlays';out.mkdir(parents=True,exist_ok=True)
records=json.loads((root/'experiments/001/core_real_manifest.json').read_text(encoding='utf-8'))['records'];lookup={x['id']:x for x in records if x['dataset']=='openimages-v6-validation'}
for image_id,query in [('1a04c113301b09f8',41),('d90df9e98df1fc17',8),('e990dc4d8efe963c',12)]:
    rec=lookup[image_id];im=Image.open(root/'experiments/001'/rec['path']).convert('RGB');draw=ImageDraw.Draw(im);gt=rec['relations'][0]
    pred=json.loads((root/'experiments/001/results/reltr-openimages-v1'/f'{image_id}.json').read_text())['native_tensors']
    def pixels(b):return [b[0]*im.width,b[1]*im.height,b[2]*im.width,b[3]*im.height]
    def xyxy(v):cx,cy,w,h=v;return [cx-w/2,cy-h/2,cx+w/2,cy+h/2]
    for n,color in ((1,'lime'),(2,'yellow')):
        b=[float(gt[f'XMin{n}']),float(gt[f'YMin{n}']),float(gt[f'XMax{n}']),float(gt[f'YMax{n}'])];draw.rectangle(pixels(b),outline=color,width=4)
    for key,color in (('sub_boxes','red'),('obj_boxes','cyan')):draw.rectangle(pixels(xyxy(pred[key][0][query])),outline=color,width=3)
    im.save(out/(image_id+'.png'))
(out/'README.md').write_text('GT subject: green; GT object: yellow; RelTR subject: red; RelTR object: cyan. Query IDs are in make_failure_overlays.py. Images are derived from Open Images CC BY 2.0 images; original authors and links are recorded in ../../../001/ATTRIBUTION.md. These overlays are illustrative, not new annotation.\n',encoding='utf-8')
