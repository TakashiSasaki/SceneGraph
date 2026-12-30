"""Joined to jax_gemma.py by build.py. All model paths are pinned by the submission."""
import io
import importlib.metadata as im
import sys
import urllib.request
import traceback
from datetime import datetime, timezone


def now():
    return datetime.now(timezone.utc).isoformat()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def event(stage, **data):
    print("STAGE", now(), stage, json.dumps(data, ensure_ascii=True), flush=True)


def pixels(case):
    from PIL import Image
    url = ('https://raw.githubusercontent.com/TakashiSasaki/SceneGraph/' +
           SPEC['revision'] + '/experiments/' + case['image'])
    for i in range(3):
        try:
            with urllib.request.urlopen(url, timeout=25) as r:
                data = r.read(200000)
            break
        except OSError:
            if i == 2:
                raise
            time.sleep(2 ** i)
    if sha(data) != case['sha256']:
        raise ValueError('image digest mismatch')
    return Image.open(io.BytesIO(data)).convert('RGB')


def load_tokenizer(folder, report):
    from tokenizers import Tokenizer
    f = folder / 'tokenizer.json'
    report['tokenizer_sha256'] = sha(f.read_bytes())
    assert f.stat().st_size == 32169626
    assert report['tokenizer_sha256'] == 'cc8d3a0ce36466ccc1278bf987df5f71db1719b9ca6b4118264f45cb627bfe0f'
    t = Tokenizer.from_file(str(f))
    markers = ['<bos>', '<|turn>', '<turn|>', '<|image>', '<image|>', '<|image|>']
    assert [t.token_to_id(s) for s in markers] == [2, 105, 106, 255999, 258882, 258880]
    return t


def prompt_ids(tok, question, n):
    s = ('<bos><|turn>user\n<|image>' + '<|image|>' * n + '<image|>\n' +
         question + '<turn|>\n<|turn>model\n')
    a = tok.encode(s, add_special_tokens=False).ids
    assert a[:2] == [2, 105] and a.count(258880) == n
    start = a.index(258880)
    assert a[start - 1] == 255999 and a[start + n] == 258882
    a[start:start+n] = [0] * n
    return a, start


@jax.jit
def decide(y, end, scale, weight):
    logits = scores(y[end], scale, weight)
    return jax.lax.top_k(logits, 2)


def ask(tok, case, image, lm, layers, table, vis, cfg, dev):
    t0 = time.perf_counter()
    cap = 96 if case['case'].startswith('loco_') else 48
    p, xy, shape = as_patches(image, SPEC['soft_limit'])
    soft = vision(p, xy, shape, vis).block_until_ready()
    assert soft.devices() == {dev}
    t1 = time.perf_counter()
    seq, first = prompt_ids(tok, case['prompt'], len(soft))
    width = SPEC['prefill']
    assert len(seq) <= width <= PREFILL and len(seq) + cap <= CONTEXT
    pos = len(seq) - 1
    tokens = np.pad(np.asarray(seq, np.int32), (0, width - len(seq)))
    out, cache, margin = [], None, []
    reason = 'length'
    for k in range(cap):
        offset = 0 if not k else pos + k
        ple = table[tokens].reshape(len(tokens), len(layers), -1)
        x, per = prepare(tokens, ple, lm, soft if k == 0 else None, first)
        y, cache = forward(x, per, layers, cfg, offset, cache)
        v, idx = decide(y, pos if not k else 0, lm['norm.weight'], lm['embed_tokens.weight'])
        assert idx.devices() == {dev}
        token = int(np.asarray(idx)[0])
        top = np.asarray(v)
        if not np.isfinite(top).all():
            raise ValueError('non-finite scores')
        margin.append(round(float(top[0] - top[1]), 5))
        out.append(token)
        if not k:
            t2 = time.perf_counter()
            event('first_token', case=case['case'], seconds=round(t2-t0, 3))
        if token in (1, 106):
            reason = 'eos' if token == 1 else 'end_of_turn'
            break
        tokens = np.asarray([token], np.int32)
    t3 = time.perf_counter()
    return dict(case=case['case'], sha256=case['sha256'], image_tokens=len(soft),
                patch_grid=list(shape), prompt_tokens=len(seq), max_tokens=cap, generated_ids=out,
                raw=tok.decode(out, skip_special_tokens=False), output=tok.decode(out).strip(),
                stop=reason, first_margin=margin[0], min_margin=min(margin), device=str(dev),
                vision_s=t1-t0, prefill_s=t2-t1, decode_s=t3-t2, total_s=t3-t0)


def task(report):
    device = SPEC['backend']
    assert device in ('cpu', 'tpu')
    devs = jax.devices(device)
    dev = devs[0]
    assert dev.platform == device
    report['device'] = dict(backend=dev.platform, model=dev.device_kind, visible=list(map(str, devs)),
                            active=str(dev), parameter_dtype='bfloat16', per_layer_lookup='host')
    event('device', **report['device'])
    with jax.default_device(dev):
        a = jax.device_put(np.ones((256, 256), dtype=ml_dtypes.bfloat16), dev)
        y = jax.jit(lambda a: a @ a)(a)
        assert y.devices() == {dev} and np.all(np.asarray(y) == 256)
        report['outputs']['matmul'] = 256
        event('matmul_ok')
        files = list(Path('/kaggle/input').rglob('model.safetensors'))
        assert len(files) == 1 and files[0].stat().st_size == 15992595884
        root = files[0].parent
        b = (root / 'config.json').read_bytes()
        cfg = json.loads(b)
        info = report['model'] = dict(ref=SPEC['model'], config_sha256=sha(b))
        assert info['config_sha256'] == '33b10c02df3c2e8536cf323d29d53262aaa2f4d11dbe19bc729373fbe90295d4'
        tok = load_tokenizer(root, info)
        images = [pixels(c) for c in SPEC['cases']]
        event('verified_inputs', count=len(images))
        tic = time.perf_counter()
        w, sha256 = read_weights(files[0], dev, event)
        info.update(weights_sha256=sha256, read_and_hash_s=time.perf_counter()-tic)
        assert sha256 == 'cfbd3d2f1cd71bd471c37fe2bf8546d5028d41e5736f64e1ca6c6b8893125503'
        lm, vis = organize(w, cfg)
        del w
        table = lm.pop('embed_tokens_per_layer.weight')
        layers = lm.pop('layers')
        leaves = jax.tree.leaves((lm, vis, layers))
        assert all(x.devices() == {dev} for x in leaves)
        info.update(lookup_bytes=table.nbytes, device_bytes=sum(x.nbytes for x in leaves))
        event('verified_weights', device_bytes=info['device_bytes'])
        for c, img in zip(SPEC['cases'], images, strict=True):
            r = ask(tok, c, img, lm, layers, table, vis, cfg['text_config'], dev)
            report['outputs']['cases'].append(r)
            event('answer', case=r['case'], tokens=len(r['generated_ids']), stop=r['stop'],
                  seconds=round(r['total_s'], 3))
        stats = dev.memory_stats() or {}
        report['device']['peak_bytes'] = stats.get('peak_bytes_in_use')


def run():
    tic = time.perf_counter()
    report = dict(run_id=SPEC['run_id'], started_utc=now(), success=False,
                  outputs=dict(cases=[]), device={}, python=sys.version.split()[0], packages={})
    try:
        if SPEC.get('start_before') and now() >= SPEC['start_before']:
            raise TimeoutError('expired before allocation')
        for name in ['jax','jaxlib','libtpu','ml_dtypes','numpy','tokenizers','pillow']:
            try:
                report['packages'][name] = im.version(name)
            except im.PackageNotFoundError:
                report['packages'][name] = None
        task(report)
        report['success'] = True
    except Exception as exc:
        lines = traceback.extract_tb(exc.__traceback__)
        report.update(error=type(exc).__name__, error_frames=[[f.name, f.lineno] for f in lines[-8:]])
        event('error', kind=type(exc).__name__, frames=report['error_frames'])
        raise
    finally:
        report.update(finished_utc=now(), elapsed_s=time.perf_counter()-tic)
        b = (json.dumps(report, ensure_ascii=False, sort_keys=True, allow_nan=False) + '\n').encode()
        assert len(b) <= 65536
        Path('/kaggle/working/result.json').write_bytes(b)
        print('RESULT', SPEC['run_id'], sha(b), 'success', report['success'], 'bytes', len(b), flush=True)


if __name__ == '__main__':
    run()
