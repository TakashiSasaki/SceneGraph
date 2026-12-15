"""Select validation videos under the preregistered, label-only rule."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
DATA = ROOT / '.local/data/perception_valid016'
URL = 'https://storage.googleapis.com/dm-perception-test/zip_data/valid_annotations.zip'
AUTH = 'https://raw.githubusercontent.com/google-deepmind/perception_test/main/README.md'
NAMES = {46:'Putting something into something', 53:'Taking something out of something',
         38:'Pretending to put something into something'}
PAIRS = tuple((a, b) for a in ('book','pen','bottle','bag') for b in ('bag','box'))

def digest(raw):
    return sha256(raw).hexdigest()

def pack(obj):
    return (json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False) + '\n').encode()

def choose(db, limit=25):
    candidates = {pair:set() for pair in PAIRS}
    for video, item in db.items():
        if item['metadata']['is_cup_game']:
            continue
        tracks = {o['id']:o['label'] for o in item['object_tracking']}
        if len(tracks) != len(item['object_tracking']):
            raise ValueError('duplicate track ID')
        for action in item['action_localisation']:
            k, ids = action['label_id'], action['parent_objects']
            if k not in NAMES or len(ids) != 2:
                continue
            if action['label'] != NAMES[k]:
                raise ValueError('unexpected action label')
            if len(set(ids)) != 2 or any(i not in tracks for i in ids):
                continue
            pair = tuple(tracks[i] for i in ids)
            if pair in candidates:
                candidates[pair].add(video)
    order = sorted(PAIRS, key=lambda p:(len(candidates[p]),p))
    assigned = {pair:[] for pair in PAIRS}
    for video in sorted(set().union(*candidates.values())):
        pair = next(p for p in order if video in candidates[p])
        assigned[pair].append(video)
    for pair in order:
        assigned[pair].sort(key=lambda v:(digest(('perception-valid016-v1:'+v).encode()),v))
    selected = []
    rounds = 0
    while len(selected) < limit:
        before = len(selected)
        for pair in order:
            if rounds < len(assigned[pair]) and len(selected) < limit:
                selected.append((assigned[pair][rounds],pair))
        if len(selected) == before:
            break
        rounds += 1
    return candidates, assigned, order, selected

def store(path, raw):
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError('frozen output mismatch: '+str(path))
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)

def build():
    receipt = json.loads((DATA/'annotations_receipt.json').read_text(encoding='utf8'))
    archive = DATA/'valid_annotations.zip'
    if receipt['url'] != URL or digest(archive.read_bytes()) != receipt['sha256']:
        raise ValueError('archive identity mismatch')
    with zipfile.ZipFile(archive) as z:
        db = json.loads(z.read('all_valid.json'))
    if not isinstance(db, dict) or not db:
        raise ValueError('validation labels unavailable')
    for item in db.values():
        if not isinstance(item.get('object_tracking'), list) or not isinstance(item.get('action_localisation'), list):
            raise ValueError('validation tracking or action labels unavailable')
    if not any(item['action_localisation'] and item['object_tracking'] for item in db.values()):
        raise ValueError('validation labels are empty')
    candidates, assigned, order, selected = choose(db)
    if not selected:
        raise ValueError('no eligible validation videos; no video download')
    train = set((ROOT/'experiments/016/perception_media/selected_ids.txt').read_text(encoding='utf8').splitlines())
    if train.intersection(db):
        raise ValueError('validation IDs overlap the development train selection')
    ids = sorted(v for v,p in selected)
    family = {v:'-'.join(p) for v,p in selected}
    raw_ids = ''.join(v+'\n' for v in ids).encode()
    truth = b''.join(pack(dict(video=v, family=family[v], **{k:db[v][k] for k in
                            ('metadata','action_localisation','object_tracking')})) for v in ids)
    audit = pack({'candidates':{'-'.join(p):sorted(candidates[p]) for p in order},
                  'assigned':{'-'.join(p):assigned[p] for p in order},
                  'round_order':[[v,'-'.join(p)] for v,p in selected]})
    selected_counts = Counter(p for _,p in selected)
    summary = {'source':URL,'documentation':AUTH,'credit':'Copyright 2022 DeepMind Technologies Limited',
               'license':'https://creativecommons.org/licenses/by/4.0/',
               'archive':{'valid_annotations.zip':receipt['sha256'],
                          'README.md':digest((ROOT/'.local/data/perception016/README.md').read_bytes())},
               'split':'valid','n':len(db), 'selected':{v:'valid-stratified' for v in ids},
               'selection':[{'family':'-'.join(p),'eligible':len(candidates[p]),
                             'assigned':len(assigned[p]),'selected_count':selected_counts[p]} for p in order],
               'video_ids':digest(raw_ids),'reference':digest(truth),'selection_audit_sha256':digest(audit),
               'plan_sha256':digest((HERE/'PLAN.md').read_bytes()),
               'annotation_receipt':receipt}
    store(HERE/'selected_ids.txt',raw_ids)
    store(HERE/'.local/reference.jsonl',truth)
    store(HERE/'.local/selection_audit.json',audit)
    store(HERE/'sampling.json',pack(summary))
    print('validation videos:',len(db),'eligible:',len(set().union(*candidates.values())),
          'selected:',len(ids),'shortfall:',max(0,25-len(ids)))
    print('candidate/assigned/selected per stratum:',[(len(candidates[p]),len(assigned[p]),selected_counts[p]) for p in order])

if __name__ == '__main__':
    build()
