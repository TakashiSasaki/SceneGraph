"""Count eligible official validation labels before any image selection."""
import csv, json, hashlib
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / '.local/data/openimages'
NAMES = ['box','bottle','book','shelf','bookcase','drawer','table','chair','desk','suitcase']
ids = {name: mid for mid,name in csv.reader((DATA/'classes.csv').open(encoding='utf8')) if name.lower() in NAMES for name in [name.lower()]}
boxes = defaultdict(set)
with (DATA/'bbox.csv').open(encoding='utf8', newline='') as f:
    for r in csv.DictReader(f):
        if r['LabelName'] in ids.values() and all(r[k]=='0' for k in ('IsGroupOf','IsDepiction','IsInside')):
            boxes[r['LabelName']].add(r['ImageID'])
absent=defaultdict(set)
with (DATA/'validation-annotations-human-imagelabels.csv').open(encoding='utf8', newline='') as f:
    for r in csv.DictReader(f):
        if r['LabelName'] in ids.values() and r['Confidence']=='0': absent[r['LabelName']].add(r['ImageID'])
licensed=set()
with (DATA/'images.csv').open(encoding='utf8', newline='') as f:
    for r in csv.DictReader(f):
        if r['Subset']=='validation' and r['License'].rstrip('/')=='https://creativecommons.org/licenses/by/2.0': licensed.add(r['ImageID'])
print(json.dumps({'class_ids':ids,'validation_metadata_cc_by_2_count':len(licensed),'counts_before_exclusions':{n:{'eligible_individual_box':len(boxes[ids[n]] & licensed),'human_absent':len(absent[ids[n]] & licensed)} for n in NAMES},'source_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [DATA/'classes.csv',DATA/'images.csv',DATA/'bbox.csv',DATA/'validation-annotations-human-imagelabels.csv']}},indent=2))
