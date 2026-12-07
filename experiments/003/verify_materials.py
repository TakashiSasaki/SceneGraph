"""Verify saved inputs, all outputs, and the cascade's detector-only inputs."""
import hashlib
import json
from collections import Counter
from pathlib import Path

H = Path(__file__).resolve().parent
read = lambda p: json.loads(p.read_text(encoding='utf-8'))
images = [json.loads(s) for s in (H / 'images.jsonl').read_text(encoding='utf-8').splitlines()]
targets = [json.loads(s) for s in (H / 'annotations.jsonl').read_text(encoding='utf-8').splitlines()]
assert len(images) == len(targets) == 40
assert len({r['id'] for r in images}) == len({r['sha256'] for r in images}) == 40
assert {r['id'] for r in images} == {r['id'] for r in targets}
assert Counter(r['group'] for r in targets) == {'holding': 10, 'person_on': 10, 'wearing': 10, 'object_on': 10}
config = read(H / 'runs/qwen/configuration.json')
assert config['ground_truth_used'] is False and config['cache_prompt'] is False
counts = Counter()
adjustments = []
cached_tokens = Counter()
for rec in images:
    ident = rec['id']
    assert hashlib.sha256((H / rec['path']).read_bytes()).hexdigest() == rec['sha256']
    assert rec['metadata']['ImageID'] == ident
    dino = read(H / 'runs/dino' / (ident + '.json'))
    reltr = read(H / 'runs/reltr' / (ident + '.json'))
    assert dino['image_sha256'] == rec['sha256']
    assert reltr['image_sha256'] == rec['sha256']
    counts['dino:' + dino['status']] += 1
    counts['reltr:' + reltr['status']] += 1
    for mode in ('direct', 'cascade'):
        result = read(H / 'runs/qwen' / (ident + '-' + mode + '.json'))
        request = read(H / 'runs/qwen' / (ident + '-' + mode + '-request.json'))
        response = read(H / 'runs/qwen' / (ident + '-' + mode + '-response.txt'))
        assert result['id'] == ident and result['image_sha256'] == request['image_sha256'] == rec['sha256']
        assert request['cache_prompt'] is False
        if mode == 'direct':
            assert request['given_nodes'] is None and request['prompt'] == config['direct_prompt']
        else:
            expected = []
            for n in dino['nodes']:
                box = [max(0., min(1., v)) if -0.0001 <= v <= 1.0001 else v for v in n['bbox']]
                expected.append({'id': n['id'], 'label': n['label'], 'bbox': box})
            assert request['given_nodes'] == expected
            assert request['prompt'] == config['cascade_prompt_prefix'] + json.dumps(expected, separators=(',', ':'))
            adjustments += [{'image': ident, **a} for a in request['coordinate_adjustments']]
        counts[mode + ':' + result['status']] += 1
        cache = response.get('timings', {}).get('prompt_n', None)
        detail = response.get('usage', {}).get('prompt_tokens_details', {})
        cached_tokens[str(detail.get('cached_tokens', 'not_reported'))] += 1
summary = {'images': len(images), 'counts': dict(counts), 'coordinate_adjustments': adjustments,
           'response_cached_tokens': dict(cached_tokens), 'notes': 'Checks saved requests against DINO output; it cannot prove runtime behavior beyond the recorded artifacts.'}
(H / 'analysis' / 'verification.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
print(json.dumps(summary, indent=2))
