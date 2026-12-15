"""Freeze prior exclusions and the ordered Open Images validation candidate pools."""
import csv
import hashlib
import json
import re
from pathlib import Path

H=Path(__file__).resolve().parent
ROOT=H.parents[3]
BASE=ROOT/'experiments/016/objects_media'
DATA=ROOT/'.local/data/openimages'
NAMES=['box','bottle','book','shelf','bookcase','drawer','table','chair','desk','suitcase']
ID=re.compile(r'(?<![0-9a-f])[0-9a-f]{16}(?![0-9a-f])')
SHA=re.compile(r'(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])')

def digest(b):return hashlib.sha256(b).hexdigest()
def hashfile(p):return digest(p.read_bytes())
def lines(p):return [json.loads(s) for s in p.read_text(encoding='utf8').splitlines()]
def put(path,obj):
    data=(json.dumps(obj,ensure_ascii=False,indent=2)+'\n').encode('utf8')
    if path.exists():
        if path.read_bytes()!=data:raise ValueError('refuse to alter frozen '+path.name)
    else:path.write_bytes(data)

def prior_sources():
    paths=set()
    for root in [ROOT/'experiments/015/dataset']:
        for p in root.rglob('*'):
            if p.is_file() and p.suffix.lower() in ('.jsonl','.csv','.json') and p.stat().st_size<20_000_000:
                paths.add(p)
    paths.update([ROOT/'experiments/001/core_real_manifest.json',ROOT/'experiments/001/extra_real_manifest.json',
                  ROOT/'experiments/003/images.jsonl'])
    # Only image/source manifests; no model predictions or score tables are read.
    source_names={'images.jsonl','inputs.jsonl','assets.jsonl','credits.jsonl','sources.jsonl',
                  'attribution.jsonl','sample_frames.jsonl','still_frames.jsonl','wrist_inputs.jsonl',
                  'selected_ids.txt','exclusions.jsonl'}
    for directory in (ROOT/'experiments/016').iterdir():
        if directory.is_dir() and directory.name.endswith('_media'):
            for p in directory.rglob('*'):
                if p.is_file() and p.name in source_names and '.local' not in p.parts and p.stat().st_size<20_000_000:
                    paths.add(p)
    paths.add(BASE/'exclusions.jsonl')
    missing=[str(p) for p in paths if not p.is_file()]
    if missing:raise ValueError('missing prior manifests: '+str(missing))
    return sorted(paths)

def snapshot():
    paths=prior_sources(); ids=set(); shas=set(); files={}
    for path in paths:
        raw=path.read_bytes()
        files[path.relative_to(ROOT).as_posix()]=digest(raw)
        text=raw.decode('utf8',errors='ignore').lower()
        ids.update(ID.findall(text));shas.update(SHA.findall(text))
    # 015 dev8 and dev40 are JSONL and covered above; record both positive and
    # rejected IDs, including old objects_media/exclusions.jsonl.
    old=lines(BASE/'images.jsonl')
    rejected=lines(BASE/'exclusions.jsonl')
    if not {r['id'] for r in old+rejected}<=ids:raise ValueError('old excluded IDs missing')
    ordering=json.loads((BASE/'candidate_order.json').read_text(encoding='utf8'))
    if ordering['seed']!='objects016-v1:' or set(ordering['class_ids'])!=set(NAMES):raise ValueError('changed original order')
    lists={n:{kind:[i for i in ordering['candidate_lists'][n][kind] if i not in ids]
              for kind in ('positive','absent')} for n in NAMES}
    for n in NAMES:
        for kind in ('positive','absent'):
            original=ordering['candidate_lists'][n][kind]
            if len(original)!=len(set(original)) or original!=sorted(original,key=lambda x:digest(('objects016-v1:'+x).encode())):
                raise ValueError('original candidate order mismatch')
    datafiles=[DATA/'classes.csv',DATA/'bbox.csv',DATA/'images.csv',DATA/'validation-annotations-human-imagelabels.csv',BASE/'candidate_order.json']
    return {'selection':'original objects016-v1: SHA-256 order; old IDs excluded before candidate acquisition',
            'order':ordering['order'],'class_ids':ordering['class_ids'],'candidate_lists':lists,
            'available_before_download':{n:{k:len(v) for k,v in x.items()} for n,x in lists.items()},
            'excluded_ids':sorted(ids),'excluded_shas':sorted(shas),'prior_source_sha256':files,
            'data_sha256':{p.relative_to(ROOT).as_posix():hashfile(p) for p in datafiles}}

if __name__=='__main__':
    result=snapshot()
    put(H/'candidate_order.json',result)
    print('frozen order',result['order'])
    print(json.dumps(result['available_before_download'],ensure_ascii=True,sort_keys=True))
