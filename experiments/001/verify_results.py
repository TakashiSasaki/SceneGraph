"""Check result coverage and internal references, not model correctness."""
import json,math
from pathlib import Path
r=Path(__file__).resolve().parent; p=r/'results'
groups={'openimages':4,'additional':18,'meals':2,'synthetic2d':12}
for group,n in groups.items():
    rows=[json.loads(x) for x in (p/f'dino-{group}-v1/results.jsonl').read_text(encoding='utf-8').splitlines()]
    assert len(rows)==n and len({x['image_id'] for x in rows})==n
    for row in rows:
        assert len(row['measured_seconds'])==3
        for node in row['normalized']['nodes']:
            b=node['bbox_xyxy_normalized'];assert len(b)==4 and all(math.isfinite(x) for x in b) and b[0]<b[2] and b[1]<b[3]
    folder=p/f'reltr-{group}-v1';info=json.loads((folder/'run.json').read_text());assert info['count']==n
    for size in ('2b','4b'):
        folder=p/f'qwen-{size}-{group}-v1';runs=[json.loads(x) for x in (folder/'runs.jsonl').read_text().splitlines()]
        analysis=json.loads((folder/'format-analysis.json').read_text());assert len(runs)==n and len(analysis)==n
        assert {x['image_id'] for x in runs}=={x['image_id'] for x in analysis}
        assert all((folder/x['log']).is_file() for x in runs)
pg=p/'pgsg-all-rel-30528';rows=json.loads((pg/'summary.json').read_text());assert len(rows)==36 and len({x['image_id'] for x in rows})==36
assert all((pg/(x['image_id']+'.json')).is_file() for x in rows)
for size in ('2b','4b'):
    folder=p/f'qwen-{size}-conditioned-v1';runs=[json.loads(x) for x in (folder/'runs.jsonl').read_text().splitlines()]
    analysis=json.loads((folder/'analysis.json').read_text())['records']
    assert len(runs)==4 and {x['id'] for x in runs}=={x['image_id'] for x in analysis}
    assert all((folder/(x['id']+'-input.json')).is_file() and (folder/(x['id']+'-input.png')).is_file() and (folder/x['log']).is_file() for x in runs)
manual=json.loads((r/'annotations/manual_food_v1.json').read_text())
for item in manual['images']:
    ids={x['id'] for x in item['nodes']};assert all(x['subject'] in ids and x['object'] in ids for x in item['edges'])
print('verified coverage, finite detector boxes, response files, PGSG records and manual edge references')
