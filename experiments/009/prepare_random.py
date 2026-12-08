import json,hashlib
from pathlib import Path
H=Path(__file__).resolve().parent;B=H.parent/'003';gt={x['id']:x for x in map(json.loads,(B/'annotations.jsonl').read_text(encoding='utf8').splitlines())};groups=[json.loads(x) for x in (H/'groups.jsonl').read_text(encoding='utf8').splitlines()]
for g in groups:
 if g['source']!='oracle':continue
 i=g['image_id'];sides=sorted(['subject','object'],key=lambda x:hashlib.sha256((i+'|'+x).encode()).hexdigest());g['nodes']=[{'id':'n'+str(j+1),'label':gt[i][side]['label'],'bbox':gt[i][side]['bbox']} for j,side in enumerate(sides)]
(H/'groups-oracle-random.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in groups),encoding='utf8')
