import json
from pathlib import Path
p=Path(__file__).resolve().parent
rows=[json.loads(x) for x in (p/'images.jsonl').read_text(encoding='utf-8').splitlines()]
lines=['# Image attribution','','Open Images V6 validation images, distributed by CVDF at maximum side length 1024. Image metadata below is from Open Images; all selected images are CC BY 2.0.','']
for x in rows:
    m=x['metadata'];lines.append(f"- `{x['id']}` — {m['Title']} by {m['Author']}; [source]({m['OriginalLandingURL']}); [license]({m['License']}); image `{x['path']}`.")
(p/'ATTRIBUTION.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
