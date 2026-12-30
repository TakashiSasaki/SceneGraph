"""Freeze the Kaggle source before submission. No Kaggle credentials are needed."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re

from cases import check, HERE

PIN = '6f45f8aba96c1dcdadd37565c18769ff7530014f'
MODEL = 'google/gemma-4/transformers/gemma-4-e4b-it/1'


def assemble(run_id, shape, kind, expires=None):
    rows, _ = check()
    assert re.fullmatch('[a-z0-9-]{10,48}', run_id)
    small = kind == 'control'
    spec = dict(run_id=run_id, revision=PIN, model=MODEL,
                backend='cpu' if shape == 'None' else 'tpu', start_before=expires,
                prefill=128 if small else 384, soft_limit=70 if small else 280,
                cases=rows[:2] if small else rows)
    s = 'SPEC = ' + ascii(spec) + '\n\n'
    for name in ['jax_gemma.py', 'worker.py']:
        s += (HERE / name).read_text(encoding='utf8').strip() + '\n\n'
    src = (s.rstrip() + '\n').encode('utf8')
    ast.parse(src)
    return src


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('run_id')
    cli.add_argument('out', type=Path)
    cli.add_argument('--shape', choices=['TpuV5E8', 'TpuV6E8', 'None'], required=True)
    cli.add_argument('--kind', choices=['control','full'], required=True)
    cli.add_argument('--start-before', help='UTC: YYYY-MM-DDTHH:MM:SS+00:00')
    cli.add_argument('--seconds', type=int, default=1800)
    args = cli.parse_args()
    if args.start_before:
        assert re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+00:00', args.start_before)
    b = assemble(args.run_id, args.shape, args.kind, args.start_before)
    target = args.out / args.run_id
    target.mkdir(parents=True, exist_ok=False)
    (target / 'source.py').write_bytes(b)
    req = dict(run_id=args.run_id, machine_shape=args.shape, enable_internet=True,
               model_sources=[MODEL], kernel_sources=[], dataset_sources=[],
               timeout_seconds=args.seconds, kind=args.kind, start_before=args.start_before,
               revision=PIN, code_sha256=hashlib.sha256(b).hexdigest(), code_bytes=len(b))
    (target / 'request.json').write_bytes((json.dumps(req, indent=2)+'\n').encode('utf8'))
    print(req['code_sha256'], len(b))


if __name__ == '__main__':
    main()
