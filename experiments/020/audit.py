"""Verify Colab receipts, original worker, hardware, tokens and timing. No remote work."""
import argparse
import ast
import csv
from datetime import datetime
import io
import json
import re

from create import HERE, MODEL, PREV, REV, SHAPES, source
from cases import check
from compare import triples
from verify import grade, put, read, require, sha, verify as verify_reference

ROOT = HERE / 'records'
CPU = PREV/'records/sg019-cpu-full-20261231-c2'
TRIALS = {'sg020-l4-20261231-a1':'L4', 'sg020-v5e1-20261231-a1':'V5E1', 'sg020-v6e1-20261231-a1':'V6E1'}


def utc(value):
    return datetime.fromisoformat(value.replace(' UTC','+00:00'))


def validate(path, ref):
    req = read(path/'allocation.json')
    rid, device = path.name, req['accelerator']
    require(TRIALS.get(rid)==device, 'unexpected device or ID')
    require(req['run_id']==rid and req['model_rev']==REV and req['kind']=='full', 'run identity')
    code = source(rid,device,req['kind'])
    require(req['sha256']==sha(code) and req['bytes']==len(code), 'source digest')
    delay = (utc(req['reply_utc'])-utc(req['requested_utc'])).total_seconds()
    require(delay>=0 and req['variant']=='VARIANT_'+SHAPES[device].upper(), 'allocation')
    if req['status']=='mcp_timeout':
        require(device in ('V5E1','V6E1') and req['listed'] is False and req['lookup']=='not_found'
                and utc(req['lookup_utc'])>=utc(req['reply_utc'])
                and not (path/'result.json').exists(), 'ambiguous allocation')
        return None
    require(device=='L4' and req['status']=='exited' and req['returncode']==0 and req['read_back'] is True and
            req['cleanup']=='deleted' and req['unassigned'] is True and req['absent_from_followup_inventory'] is True,
            'exit or cleanup')
    require(req['allocated']=={k:req[k] for k in ('accelerator','shape','variant')} and
            req['upload_bytes']==len(code) and req['upload_sha256']==sha(code)
            and (path/'source.py').read_bytes()==code and sha(code) in req['command'], 'upload')
    spec = ast.literal_eval(ast.parse(code).body[0].value)
    data = (path/'result.json').read_bytes()
    log = (path/'worker.log').read_bytes()
    require(sha(data)==req['result_sha256'] and len(data)==req['result_bytes']
            and sha(log)==req['log_sha256'],'report or log changed')
    observed = [l for l in log.decode().splitlines() if l.startswith("RESULT ")]
    require(observed == [f'RESULT {rid} {sha(data)} success True bytes {len(data)}'], 'worker result marker')
    r = json.loads(data)
    require(r['success'] is True and r['run_id']==rid and r['outputs']['matmul']==256,'inference identity')
    require(utc(req['reply_utc'])<=utc(r['started_utc'])<=utc(r['finished_utc'])<=utc(req['observed_at'])
            and abs((utc(r['finished_utc'])-utc(r['started_utc'])).total_seconds()-r['elapsed_s'])<2,'timing')
    dev = r['device']
    require(dev['backend']==SHAPES[device] and dev['active'] in dev['visible'] and
            dev['parameter_dtype']=='bfloat16' and dev['per_layer_lookup']=='host','device use')
    if dev['backend']=='gpu':
        require(device in dev['model'] and any(device in row for row in r['resources']['nvidia_smi']), 'GPU name')
    if dev['backend']=='tpu':
        require('TPU' in dev['model'].upper(),'TPU name')
    require(r['model']['ref']==MODEL and all(r['model'][k]==ref['model'][k] for k in
            ('config_sha256','tokenizer_sha256','weights_sha256','lookup_bytes','device_bytes')), 'different model')
    require([(x['name'],x['size']) for x in r['downloads']] ==
            [('config.json',5145),('tokenizer.json',32169626),('model.safetensors',15992595884)],'downloads')
    cases, _ = check()
    original = ast.literal_eval(ast.parse((CPU/'source.py').read_bytes()).body[0].value)
    require(spec['cases']==cases and all(spec[k]==original[k] for k in ('cases','revision','soft_limit','prefill')),
            'case list or decoding differs')
    for c,a,b in zip(cases,ref['outputs']['cases'],r['outputs']['cases'],strict=True):
        require(c['case']==a['case']==b['case'] and c['sha256']==a['sha256']==b['sha256']
                and all(a[k]==b[k] for k in ('image_tokens','prompt_tokens','max_tokens','patch_grid'))
                and b['device']==dev['active'],'case setting')
        ids=b['generated_ids']
        require(0<len(ids)<=b['max_tokens'] and all(type(t) is int and 0<=t<262144 for t in ids) and
                not {1,106}.intersection(ids[:-1]) and b['stop']=={1:'eos',106:'end_of_turn'}.get(ids[-1],'length')
                and (b['stop']!='length' or len(ids)==b['max_tokens']),'token sequence')
        require(all(b[k]>=0 for k in ('vision_s','prefill_s','decode_s')) and
                abs(b['total_s']-sum(b[k] for k in ('vision_s','prefill_s','decode_s')))<.001,'per-image timing')
    return r


def capture(rid, ref):
    require(re.fullmatch('sg020-[a-z0-9-]+',rid),'bad identifier')
    path = HERE.parents[1]/'.local/020'/rid
    r = validate(path,ref)
    names = ['allocation.json']
    if r:
        names += ['source.py','worker.log','result.json']
    for name in names:
        data = (path/name).read_bytes()
        require(not re.search(rb'(?i)(?:bearer\s|connectionInfo|x-goog-signature=|x-amz-signature=|[?&]token=|\\users\\)',data),
                'review export')
        put(ROOT/rid/name,data)


def summarize(r, ref, gold):
    out = []
    for a,b in zip(ref['outputs']['cases'],r['outputs']['cases'],strict=True):
        label=gold[b['case']]
        out.append(dict(run=r['run_id'], case=b['case'],device=r['device']['model'],tokens=len(b['generated_ids']),
                        stop=b['stop'], grade=grade(b,label),syntax=triples(b['output']) if label is None else '-',
                        same_ids=int(b['generated_ids']==a['generated_ids']), same_text=int(b['raw']==a['raw']),
                        cpu_s=round(a['total_s'],5), colab_s=round(b['total_s'],5),
                        first_token_s=round(b['vision_s']+b['prefill_s'],5),decode_s=round(b['decode_s'],5)))
    return out


def check_all(ref,write=False):
    _,gold=check()
    rows=[]
    require({p.parent.name for p in ROOT.glob('*/allocation.json')}==set(TRIALS), 'missing or unknown trial')
    for p in sorted(ROOT.glob('*/allocation.json')):
        reply=validate(p.parent,ref)
        if not reply:
            print(p.parent.name,'allocation response timed out, no runtime confirmed')
            continue
        results=summarize(reply,ref,gold)
        print(p.parent.name,len(results),'images',sum(x['same_ids'] for x in results),'identical sequences',
              sum(x['grade']=='correct' for x in results),'correct',sum(x['grade']!='ungraded' for x in results),'graded')
        rows+=results
    require(rows, 'no completed Colab trial')
    buf=io.StringIO()
    writer=csv.DictWriter(buf,fieldnames=rows[0],delimiter='\t',lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    f=HERE/'comparison.tsv'
    if write:f.write_bytes(buf.getvalue().encode())
    require(f.read_bytes()==buf.getvalue().encode(), 'stale comparison')


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--capture',nargs='+',default=[])
    cli.add_argument('--write',action='store_true')
    args=cli.parse_args()
    require(verify_reference(CPU)['success'], 'CPU reference')
    ref=read(CPU/'result.json')
    for rid in args.capture:
        capture(rid,ref)
    check_all(ref,args.write)
