"""Capture sanitized, digest-checked Kaggle reports and regrade from a clean clone."""
import argparse
import ast
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import unicodedata

from build import MODEL, PIN
from cases import HERE, check

OUT = HERE / 'records'
LOCAL = HERE.parents[1] / '.local/019'


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def packed(r):
    return (json.dumps(r, ensure_ascii=False, sort_keys=True, allow_nan=False) + '\n').encode('utf8')


def put(p, b):
    if p.is_file():
        require(b == p.read_bytes(), 'frozen file differs: ' + p.name)
        return
    p.parent.mkdir(exist_ok=True, parents=True)
    with p.open('xb') as f:
        f.write(b)


def read(p):
    return json.loads(p.read_bytes())


def capture(rid):
    require(re.fullmatch('sg019-[a-z0-9-]{4,42}', rid), 'run id')
    src, dst = LOCAL / rid, OUT / rid
    code = (src / 'source.py').read_bytes()
    req = read(src / 'request.json')
    require(req['code_sha256'] == sha(code) and len(code) == req['code_bytes'] and
            req['run_id'] == rid and req['model_sources'] == [MODEL], 'request integrity')
    if (src / 'interactive.json').exists():
        rec = read(src / 'interactive.json')
        require(rec['shape'] == req['machine_shape'] and rec['kernel_deleted'] is True and
                rec['session_cancel_requested'] is True, 'interactive cleanup')
        req.update(transport='interactive', accepted=rec['accepted'], ready=rec['ready'])
    else:
        rec = read(src / 'receipt.json')
        at_queue = src / 'queued-metadata.json'
        m = read(at_queue if at_queue.is_file() else src / 'kernel-metadata.json')
        require(rec['run_id'] == rid and rec['state'] == 'submitted' and rec['source_sha256'] == sha(code)
                and rec['version_number'] == 1 and m['is_private']
                and m['kernel'] == rec['notebook'] + '/1', 'receipt mismatch')
        require(rec['machine_shape'] == m['machine_shape'] == req['machine_shape'] and
                m['enable_internet'] and not m['enable_gpu'] and
                m['enable_tpu'] == (req['machine_shape'] != 'None') and
                [v.lower() for v in m['model_sources']] == [MODEL] and
                not any(m.get(k) for k in ('dataset_sources', 'competition_sources','kernel_sources')),
                'saved runtime mismatch')
        req.update(transport='batch', accepted=rec['created_at'], version=rec['version_number'],
                   docker_image=m['docker_image'] or None, inputs_sha256=rec['inputs_sha256'])
        if at_queue.is_file() and (src / 'kernel-metadata.json').is_file():
            actual = read(src / 'kernel-metadata.json')
            fields = ['kernel', 'machine_shape', 'model_sources', 'enable_gpu', 'enable_tpu',
                      'enable_internet', 'is_private', 'kernel_sources', 'dataset_sources']
            require(all(m[f] == actual[f] for f in fields), 'runtime metadata changed')
            if actual['docker_image']:
                put(dst / 'runtime.json', packed(dict(docker_image=actual['docker_image'])))
    put(dst / 'submission.json', packed(req))
    put(dst / 'source.py', code)
    if (src / 'terminal.json').is_file():
        end = read(src / 'terminal.json')
        raw = packed(end['report'])
        require(sha(raw) == end['sha256'] and len(raw) == end['bytes'], 'terminal digest')
        require(end['result'] == f"RESULT {rid} {sha(raw)} success {end['report']['success']} bytes {len(raw)}",
                'worker confirmation')
        put(dst / 'result.json', raw)
        put(dst / 'outcome.json', packed({k: end[k] for k in ['scheduler', 'bytes', 'sha256', 'result']}))


def norm(s):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', s)).upper()


def grade(row, target):
    if target is None:
        return 'ungraded'
    if row['stop'] == 'length':
        return 'truncated'
    return 'correct' if norm(row['output']) == norm(target) else 'incorrect'


def check_sessions():
    def parse(t):
        return datetime.strptime(t, '%Y-%m-%d %H:%M:%S UTC')

    for path in sorted((HERE / 'interactive').glob('*.json')):
        state = read(path)
        require(state['session_matched'] and state['saved_as_private'] and
                state['verified_model_source'] and state['model'] == MODEL, 'session identity')
        start = parse(state['submitted_utc'])
        elapsed, observed_ready = 0, False
        for obs in state['observations']:
            dt = int((parse(obs['t']) - start).total_seconds())
            require(dt >= elapsed and dt == obs['elapsed'], 'session observation time')
            require(obs['ready'] == bool(obs['done'] and obs['state'] == 'submitted' and
                                         obs['error'] is None), 'inconsistent readiness')
            elapsed, observed_ready = dt, observed_ready or obs['ready']
        closed = state['cancellation']
        after = state.get('final_observation')
        if closed:
            require((parse(closed['at']) - start).total_seconds() == closed['elapsed'] >= elapsed,
                    'cancellation order')
        if after:
            require(closed and parse(after['at']) >= parse(closed['at']), 'closure order')
        print(path.stem, state['shape'], 'last_check_s', elapsed, 'ready_observed', observed_ready,
              'closure_observed', bool(after and after['done']))


def check_observations(accepted, rows):
    """Check observed states. No observation reveals the exact allocation time."""
    begin = datetime.fromisoformat(accepted)
    last = begin
    ended = False
    require(rows and begin.tzinfo, 'missing observation time')
    for r in rows:
        t = datetime.fromisoformat(r['t'].replace(' UTC', '+00:00'))
        require(not ended and t.tzinfo and t >= last, 'invalid observation order')
        require(abs((t-begin).total_seconds() - r['elapsed_s']) < 1, 'observation elapsed')
        ended = r['status'] in ('COMPLETE','ERROR','CANCEL_ACKNOWLEDGED')
        require(r['terminal'] is ended and (ended or r['status'] in ('QUEUED','RUNNING','CANCEL_REQUESTED')),
                'inconsistent scheduler state')
        last = t
    return dict(status=rows[-1]['status'], observed_at=rows[-1]['t'], elapsed_s=rows[-1]['elapsed_s'])


def verify(folder):
    cases, gold = check()
    rid = folder.name
    req = read(folder / 'submission.json')
    code = (folder / 'source.py').read_bytes()
    require(sha(code) == req['code_sha256'] and len(code) == req['code_bytes'], 'source digest')
    spec = ast.literal_eval(ast.parse(code).body[0].value)
    expected = cases[:2] if req['kind'] == 'control' else cases
    require(req['run_id'] == spec['run_id'] == rid and spec['model'] == MODEL and
            spec['cases'] == expected and spec['revision'] == PIN and
            spec['backend'] == ('cpu' if req['machine_shape'] == 'None' else 'tpu'), 'worker inputs')
    timeline = folder / 'status.json'
    observed_status = check_observations(req['accepted'], read(timeline)) if timeline.exists() else None
    if not (folder / 'outcome.json').exists():
        require(not (folder / 'result.json').exists(), 'missing outcome')
        return {'run': rid, 'status': 'no terminal report', 'last_observation': observed_status}
    end = read(folder / 'outcome.json')
    b = (folder / 'result.json').read_bytes()
    r = json.loads(b)
    require(len(b) == end['bytes'] and sha(b) == end['sha256'] and r['run_id'] == rid and
            end['result'] == f"RESULT {rid} {sha(b)} success {r['success']} bytes {len(b)}",
            'result identity')
    require(end['scheduler'] in ('COMPLETE', 'ERROR', 'INTERACTIVE'), 'non-terminal')
    out = r['outputs']
    observed = out['cases']
    require([c['case'] for c in observed] == [c['case'] for c in expected[:len(observed)]], 'case order')
    if r['success']:
        require(len(observed) == len(expected) and end['scheduler'] in ('COMPLETE', 'INTERACTIVE'),
                'missing cases')
    if observed:
        require(out['matmul'] == 256 and r['device']['backend'] == spec['backend'] and
                r['model']['ref'] == MODEL and r['model']['tokenizer_sha256'] ==
                'cc8d3a0ce36466ccc1278bf987df5f71db1719b9ca6b4118264f45cb627bfe0f' and
                r['model']['weights_sha256'] ==
                'cfbd3d2f1cd71bd471c37fe2bf8546d5028d41e5736f64e1ca6c6b8893125503', 'execution identity')
    for c, row in zip(expected, observed):
        ids = row['generated_ids']
        require(row['sha256'] == c['sha256'] and row['device'] == r['device']['active'] and
                0 < len(ids) <= row['max_tokens'] and 0 < row['image_tokens'] <= spec['soft_limit'] and
                row['prompt_tokens'] + row['max_tokens'] <= 512 and
                all(isinstance(t, int) and 0 <= t < 262144 for t in ids), 'invalid case')
        require(not set(ids[:-1]) & {1, 106} and row['stop'] ==
                {106: 'end_of_turn', 1: 'eos'}.get(ids[-1], 'length') and
                (row['stop'] != 'length' or len(ids) == row['max_tokens']), 'stop reason')
        require(abs(row['total_s'] - sum(row[k] for k in ('vision_s','prefill_s','decode_s'))) < .001,
                'timing')
    wall = (datetime.fromisoformat(r['finished_utc']) - datetime.fromisoformat(r['started_utc'])).total_seconds()
    require(abs(wall - r['elapsed_s']) < 2, 'duration')
    start_delay = (datetime.fromisoformat(r['started_utc']) - datetime.fromisoformat(req['accepted'])).total_seconds()
    return dict(run=rid, backend=spec['backend'], success=r['success'], n=len(observed),
                receipt_to_script_s=round(start_delay, 2), runtime_s=round(wall, 2),
                grades={row['case']: grade(row, gold[row['case']]) for row in observed})


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--capture', nargs='+', default=[])
    for run_id in ap.parse_args().capture:
        capture(run_id)
    check_sessions()
    for p in sorted(OUT.glob('*/submission.json')):
        print(json.dumps(verify(p.parent), ensure_ascii=False))
