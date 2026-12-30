"""Build compact timing and per-question tables using only verified reports."""
import argparse
import csv
import io
import json
from itertools import product

from cases import HERE
from verify import OUT, read, require, verify


def table(rows, header):
    s = io.StringIO()
    w = csv.writer(s, delimiter='\t', lineterminator='\n')
    w.writerow(header.split())
    w.writerows(rows)
    return s.getvalue().encode('utf8')


def triples(s):
    try:
        parsed = json.loads(s)
    except ValueError:
        return 'invalid_json'
    if not isinstance(parsed, list):
        return 'not_array'
    if not 1 <= len(parsed) <= 3:
        return 'count'
    for t in parsed:
        if not isinstance(t, list) or len(t) != 3 or not all(isinstance(x, str) and x.strip() for x in t):
            return 'invalid_triple'
        if t[1] not in ('on', 'inside', 'next_to'):
            return 'predicate'
    return 'valid_syntax'


def rows():
    cases, timing, pairs = [], [], []
    by = {'cpu': [], 'tpu': []}
    for sub in sorted(OUT.glob('*/submission.json')):
        folder = sub.parent
        info = verify(folder)
        if not info.get('success'):
            continue
        req = read(sub)
        r = read(folder / 'result.json')
        dev = r['device']
        by[dev['backend']].append((req, r))
        images = r['outputs']['cases']
        seq = [x['total_s'] for x in images]
        g = list(info['grades'].values())
        timing.append([folder.name, dev['backend'], dev['model'], len(dev['visible']), dev['active'],
                       req['kind'], req['transport'], info['receipt_to_script_s'], info['runtime_s'],
                       round(r['model']['read_and_hash_s'], 3), round(sum(seq), 3), len(images),
                       g.count('correct'), len(g)-g.count('ungraded'), g.count('truncated')])
        for i, x in enumerate(images):
            grade = info['grades'][x['case']]
            fmt = triples(x['output']) if grade == 'ungraded' else '-'
            cases.append([folder.name, i+1, x['case'], x['image_tokens'], x['prompt_tokens'],
                          len(x['generated_ids']), x['stop'], grade, fmt,
                          *[round(x[k], 4) for k in ['vision_s','prefill_s','decode_s','total_s']],
                          json.dumps(x['output'], ensure_ascii=False)])
    for (a, u), (b, v) in product(by['cpu'], by['tpu']):
        if a['kind'] != b['kind']:
            continue
        require(all(u['model'][k] == v['model'][k] for k in ['config_sha256', 'tokenizer_sha256',
                    'weights_sha256']), 'mismatched paired checkpoints')
        for x, y in zip(u['outputs']['cases'], v['outputs']['cases'], strict=True):
            require(all(x[k] == y[k] for k in ['case','sha256','patch_grid','prompt_tokens','max_tokens']),
                    'unmatched paired cases')
            same = x['generated_ids'] == y['generated_ids']
            pairs.append([a['run_id'], b['run_id'], x['case'], same, len(x['generated_ids']),
                          len(y['generated_ids']), round(x['total_s'], 4), round(y['total_s'], 4),
                          round(x['total_s']/y['total_s'], 3) if same else 'NA'])
    return {
        'time.tsv': table(timing, 'run backend hardware visible_devices used_device kind mode '
                          'receipt_to_script_s script_s weight_load_s images_s n correct graded capped_graded'),
        'predictions.tsv': table(cases, 'run order case visual_tokens prompt_tokens generated_tokens '
                                 'stop grade warehouse_format vision_s prefill_s decode_s total_s output_json'),
        'cpu-tpu.tsv': table(pairs, 'cpu_run tpu_run case same_ids cpu_tokens tpu_tokens '
                             'cpu_s tpu_s cpu_over_tpu_if_identical')}


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--write', action='store_true')
    args = cli.parse_args()
    for name, data in rows().items():
        if args.write:
            (HERE / name).write_bytes(data)
        require((HERE / name).read_bytes() == data, 'stale table ' + name)
        print(name, data.count(b'\n') - 1)
