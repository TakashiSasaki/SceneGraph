import json
from pathlib import Path
root=Path(__file__).resolve().parent
core=json.loads((root/'core_real_manifest.json').read_text(encoding='utf-8'))['records']
extra=json.loads((root/'extra_real_manifest.json').read_text(encoding='utf-8'))['records']
lines=['# Image attribution','','Open Images metadata is reproduced as supplied by the dataset; CC BY 2.0 applies to these selected images. Derivative BBox visualizations are identified in the result directory.','']
for r in core+extra:
    if not r['dataset'].startswith('openimages'):continue
    m=r['metadata'];lines.append(f"- `{r['id']}`: {m['Title']} — {m['Author']}; [original]({m['OriginalLandingURL']}); [CC BY 2.0]({m['License']}); dataset derivative resized to at most 1024 pixels. Saved as `{r['path']}`.")
lines.extend(['','LOCO images are from [LOCO: Logistics Objects in Context](https://github.com/tum-fml/loco), Mayershofer et al., ICMLA 2020, [CC0 1.0](https://github.com/tum-fml/loco/blob/main/LICENSE); original IDs and archive paths are in `extra_real_manifest.json`.','','COCO image files are stored locally only pending further attribution review; per-image license and source links are recorded in `core_real_manifest.json`.'])
(root/'ATTRIBUTION.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
