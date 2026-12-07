"""Restore exactly frozen COCO image bytes from the pinned local parquet."""
import hashlib,json
from pathlib import Path
import pyarrow.parquet as pq
root=Path(__file__).resolve().parent
records=[x for x in json.loads((root/'core_real_manifest.json').read_text(encoding='utf-8'))['records'] if x['dataset']=='coco2017']
expected={int(x['id']):x for x in records}
p=Path('.local/data/coco-mirror/data/images/val2017/val2017-00000-of-00001.parquet')
table=pq.read_table(p,filters=[('image_id','in',list(expected))])
assert table.num_rows==len(expected)
for row in table.to_pylist():
    record=expected[row['image_id']];data=row['image']['bytes'];assert hashlib.sha256(data).hexdigest()==record['sha256']
    out=Path(record['path']);out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(data)
print(f'verified {len(expected)} frozen COCO images')
