SPEC = {'run_id': 'sg020-l4-20261231-a1', 'revision': '6f45f8aba96c1dcdadd37565c18769ff7530014f', 'model': 'google/gemma-4-E4B-it', 'backend': 'gpu', 'start_before': None, 'prefill': 384, 'soft_limit': 280, 'cases': [{'case': 'synthetic_01', 'image': '001/images/synthetic/synthetic_01.png', 'sha256': '735d78e17f9a5415d81c8a1b2ce0ff1405946f7b1cdeabe2c73c09fc639f4081', 'prompt': 'Is the red square to the LEFT or RIGHT of the blue circle? Reply with just LEFT, RIGHT or UNKNOWN.'}, {'case': 'synthetic_02', 'image': '001/images/synthetic/synthetic_02.png', 'sha256': 'ade00f52ce91a0c6f0031bb627851669bfab40f3e0732e7e22d160a9c3214789', 'prompt': 'Is the red square to the LEFT or RIGHT of the blue circle? Reply with just LEFT, RIGHT or UNKNOWN.'}, {'case': 's01_t0_00', 'image': '019/inputs/s01_t0_00.png', 'sha256': '558a7164d060ae2c73244ea3c63a5d2a562e9928c547af45bcb96d784b8ac49a', 'prompt': '\u300c\u9752\u3044\u30b1\u30fc\u30d6\u30eb\u300d\u306e\u7f6e\u304d\u5834\u6240\u3092\u753b\u50cf\u4e2d\u306e\u300c\u6570\u5b57\uff0b\u6bb5\uff0b\u5de6\u53f3\uff0b\u533a\u300d\u306e\u8868\u8a18\u305d\u306e\u307e\u307e\u3067\u7b54\u3048\u3066\u304f\u3060\u3055\u3044\u3002\u898b\u3048\u306a\u3044\u5834\u5408\u306f UNKNOWN\u3002\u7b54\u3048\u3060\u3051\u3092\u51fa\u529b\u3002'}, {'case': 's01_t2_00', 'image': '019/inputs/s01_t2_00.png', 'sha256': 'b7e8c2a57052ce207dddc4b139b4ffc72de3b32fc9cdbb4e9c9bdc7a08a84098', 'prompt': '\u300c\u9752\u3044\u30b1\u30fc\u30d6\u30eb\u300d\u306e\u7f6e\u304d\u5834\u6240\u3092\u753b\u50cf\u4e2d\u306e\u300c\u6570\u5b57\uff0b\u6bb5\uff0b\u5de6\u53f3\uff0b\u533a\u300d\u306e\u8868\u8a18\u305d\u306e\u307e\u307e\u3067\u7b54\u3048\u3066\u304f\u3060\u3055\u3044\u3002\u898b\u3048\u306a\u3044\u5834\u5408\u306f UNKNOWN\u3002\u7b54\u3048\u3060\u3051\u3092\u51fa\u529b\u3002'}, {'case': 's01_t1_00', 'image': '019/inputs/s01_t1_00.png', 'sha256': 'c58284b2f90cf8fdfe5202997b1e841ac76751147f9ad39d3eb802dc239bc4f7', 'prompt': '\u300c\u9752\u3044\u30b1\u30fc\u30d6\u30eb\u300d\u306e\u7f6e\u304d\u5834\u6240\u3092\u753b\u50cf\u4e2d\u306e\u300c\u6570\u5b57\uff0b\u6bb5\uff0b\u5de6\u53f3\uff0b\u533a\u300d\u306e\u8868\u8a18\u305d\u306e\u307e\u307e\u3067\u7b54\u3048\u3066\u304f\u3060\u3055\u3044\u3002\u898b\u3048\u306a\u3044\u5834\u5408\u306f UNKNOWN\u3002\u7b54\u3048\u3060\u3051\u3092\u51fa\u529b\u3002'}, {'case': 's08_t0_00', 'image': '019/inputs/s08_t0_00.png', 'sha256': '5c21d5b30dc10ed82998e9ab4e70ee8835d08790df2037a6ee66cb15ebd71750', 'prompt': '\u300c\u9280\u8272\u306e\u7559\u3081\u5177\u300d\u306f\u3069\u3053\u3067\u3059\u304b\u3002\u30e9\u30c3\u30af\u306e\u6bb5\u3001C\u304b\u3089\u59cb\u307e\u308b\u7bb1\u756a\u53f7\u3001\u5185\u7bb1\u3001\u5c0f\u888b\u306e\u9806\u306b\u3001\u753b\u50cf\u4e0a\u306e\u540d\u524d\u3092 / \u3067\u9023\u7d50\u3057\u3066\u304f\u3060\u3055\u3044\u3002\u898b\u3048\u306a\u3044\u5834\u5408\u306f UNKNOWN\u3002\u7b54\u3048\u3060\u3051\u3092\u51fa\u529b\u3002'}, {'case': 's08_t2_00', 'image': '019/inputs/s08_t2_00.png', 'sha256': 'cfd4e8a407b3919157056e1f7d7fefc5656835643012a08a721eb2cd88aa08cb', 'prompt': '\u300c\u9280\u8272\u306e\u7559\u3081\u5177\u300d\u306f\u3069\u3053\u3067\u3059\u304b\u3002\u30e9\u30c3\u30af\u306e\u6bb5\u3001C\u304b\u3089\u59cb\u307e\u308b\u7bb1\u756a\u53f7\u3001\u5185\u7bb1\u3001\u5c0f\u888b\u306e\u9806\u306b\u3001\u753b\u50cf\u4e0a\u306e\u540d\u524d\u3092 / \u3067\u9023\u7d50\u3057\u3066\u304f\u3060\u3055\u3044\u3002\u898b\u3048\u306a\u3044\u5834\u5408\u306f UNKNOWN\u3002\u7b54\u3048\u3060\u3051\u3092\u51fa\u529b\u3002'}, {'case': 's08_t1_00', 'image': '019/inputs/s08_t1_00.png', 'sha256': '5e7b5593beb614a4bebf41106f9f816114068b52ee713243c0e0b9ebc047315b', 'prompt': '\u300c\u9280\u8272\u306e\u7559\u3081\u5177\u300d\u306f\u3069\u3053\u3067\u3059\u304b\u3002\u30e9\u30c3\u30af\u306e\u6bb5\u3001C\u304b\u3089\u59cb\u307e\u308b\u7bb1\u756a\u53f7\u3001\u5185\u7bb1\u3001\u5c0f\u888b\u306e\u9806\u306b\u3001\u753b\u50cf\u4e0a\u306e\u540d\u524d\u3092 / \u3067\u9023\u7d50\u3057\u3066\u304f\u3060\u3055\u3044\u3002\u898b\u3048\u306a\u3044\u5834\u5408\u306f UNKNOWN\u3002\u7b54\u3048\u3060\u3051\u3092\u51fa\u529b\u3002'}, {'case': 'loco_9600', 'image': '001/images/extra/loco_9600.jpg', 'sha256': '51f4800d1607c30d50758ef2020a4cdbea3f1f6147599fa1576ce57d7f807232', 'prompt': 'Describe up to three visible storage relations as a JSON array of triples [subject, relation, object]. Use only "on", "inside", or "next_to". Do not guess hidden contents. No explanation.'}, {'case': 'loco_9670', 'image': '001/images/extra/loco_9670.jpg', 'sha256': '1963bee50c14bdf58134cb4b790249dc6c7aa0b8a4449f9b678d7b9467506398', 'prompt': 'Describe up to three visible storage relations as a JSON array of triples [subject, relation, object]. Use only "on", "inside", or "next_to". Do not guess hidden contents. No explanation.'}], 'model_rev': '292a7e278a400932df35f9fd4b1501edd04133a5', 'accelerator': 'L4'}

"""Small inference-only path for the unquantized Gemma 4 E4B IT checkpoint.

No remote code, PyTorch/XLA, training or CUDA. The per-layer lookup table is
kept on the host. JIT one layer shape at a time to limit compilation. All
dense projections, attention, logits and greedy decisions use the JAX device.
"""
from functools import partial
import hashlib
import json
import math
from pathlib import Path
import time

import jax
import jax.numpy as jnp
import ml_dtypes
import numpy as np

CONTEXT = 512
PREFILL = 384


def rms(x, w=None):
    f = x.astype(jnp.float32)
    y = f * jax.lax.rsqrt(jnp.mean(jnp.square(f), axis=-1, keepdims=True) + 1e-6)
    if w is not None:
        y = y * w.astype(jnp.float32)
    return y.astype(x.dtype)


def rotate(x, pos, base, partial=1):
    h = x.shape[-1] // 2
    n = int(h * partial)
    freq = jnp.pad(base ** (-jnp.arange(n, dtype=jnp.float32) / h), (0, h - n))
    phi = pos[:, None, None] * freq
    c, s = jnp.cos(phi).astype(x.dtype), jnp.sin(phi).astype(x.dtype)
    a, b = jnp.split(x, 2, axis=-1)
    return jnp.concatenate([c * a - s * b, s * a + c * b], axis=-1)


def linear(x, w, name):
    if name + '.weight' in w:
        return x @ w[name + '.weight'].T
    z = name + '.'
    x = jnp.clip(x, w[z + 'input_min'], w[z + 'input_max'])
    y = x @ w[z + 'linear.weight'].T
    return jnp.clip(y, w[z + 'output_min'], w[z + 'output_max'])


def ffn(x, att, w):
    x = x + rms(linear(att, w, 'self_attn.o_proj'), w['post_attention_layernorm.weight'])
    y = rms(x, w['pre_feedforward_layernorm.weight'])
    h = jax.nn.gelu(linear(y, w, 'mlp.gate_proj')) * linear(y, w, 'mlp.up_proj')
    return x + rms(linear(h, w, 'mlp.down_proj'), w['post_feedforward_layernorm.weight'])


def attend(q, k, v, mask=None):
    repeat = q.shape[1] // k.shape[1]
    k, v = (jnp.repeat(z, repeat, axis=1) for z in (k, v))
    s = jnp.einsum('thd,shd->hts', q, k, preferred_element_type=jnp.float32)
    if mask is not None:
        s = jnp.where(mask, s, -jnp.inf)
    prob = jax.nn.softmax(s, axis=-1).astype(v.dtype)
    return jnp.einsum('hts,shd->thd', prob, v).reshape(q.shape[0], -1)


@jax.jit
def vision_block(x, w, xy):
    norm = rms(x, w['input_layernorm.weight'])
    def proj(label):
        n = 'self_attn.' + label
        hd = w['self_attn.q_norm.weight'].shape[0]
        a = linear(norm, w, n + '_proj').reshape(len(x), -1, hd)
        a = rms(a, w.get(n + '_norm.weight'))
        if label == 'v':
            return a
        return jnp.concatenate([rotate(part, xy[:, i], 100.)
                                for i, part in enumerate(jnp.split(a, 2, axis=-1))], axis=-1)
    return ffn(x, attend(proj('q'), proj('k'), proj('v')), w)


@jax.jit
def patch_embed(patches, xy, table, weight):
    return (patches * 2 - 1).astype(weight.dtype) @ weight.T + (
        table[0, xy[:, 0]] + table[1, xy[:, 1]])


@jax.jit
def image_pool(x, weight):
    h, w, d = x.shape
    pooled = x.astype(jnp.float32).reshape(h // 3, 3, w // 3, 3, d).mean((1, 3))
    pooled = (pooled.astype(x.dtype) * math.sqrt(d)).reshape(-1, d)
    return rms(pooled) @ weight.T


def as_patches(image, limit=280):
    from PIL import Image
    w, h = image.size
    scale = math.sqrt(limit / (w * h))
    nx, ny = int(w * scale) * 3, int(h * scale) * 3
    if not (nx and ny and nx * ny <= limit * 9):
        raise ValueError('unsupported aspect ratio')
    im = image.convert('RGB').resize((nx * 16, ny * 16), Image.Resampling.BICUBIC)
    px = np.asarray(im, dtype=np.float32) / 255
    p = px.reshape(ny, 16, nx, 16, 3).transpose(0, 2, 1, 3, 4).reshape(-1, 768)
    xy = np.stack(np.meshgrid(np.arange(nx), np.arange(ny)), axis=-1).reshape(-1, 2)
    return p, xy.astype(np.int32), (ny, nx)


def vision(p, xy, shape, w):
    x = patch_embed(p, xy, w['patch_embedder.position_embedding_table'],
                    w['patch_embedder.input_proj.weight'])
    for layer in w['layers']:
        x = vision_block(x, layer, xy)
    return image_pool(x.reshape(*shape, -1), w['project'])


@jax.jit
def prepare(ids, per, w, img, index):
    d = w['embed_tokens.weight'].shape[1]
    x = w['embed_tokens.weight'][ids] * math.sqrt(d)
    if img is not None:
        x = jax.lax.dynamic_update_slice_in_dim(x, img, index, axis=0)
    proj = linear(x, w, 'per_layer_model_projection') * (d ** -0.5)
    proj = rms(proj.reshape(per.shape), w['per_layer_projection_norm.weight'])
    ple = (proj + per * math.sqrt(per.shape[-1])) * (2 ** -0.5)
    return x, ple.transpose(1, 0, 2)


@partial(jax.jit, static_argnames=('wide', 'shared'))
def text_block(x, per, w, offset, kv, wide, shared):
    # The registered prompt+answer budget fits inside the 512-token sliding window.
    pos = offset + jnp.arange(len(x), dtype=jnp.int32)
    norm = rms(x, w['input_layernorm.weight'])

    def proj(label):
        n = 'self_attn.' + label
        dim = w['self_attn.q_norm.weight'].shape[0]
        a = linear(norm, w, n + '_proj').reshape(len(x), -1, dim)
        a = rms(a, w.get(n + '_norm.weight'))
        if label == 'v':
            return a
        return rotate(a, pos, 1e6, .25) if wide else rotate(a, pos, 1e4)

    if not shared:
        def update(past, z):
            if past is None:
                return jnp.pad(z, ((0, CONTEXT - len(x)), (0, 0), (0, 0)))
            return jax.lax.dynamic_update_slice_in_dim(past, z, offset, axis=0)
        kv = (update(kv[0], proj('k')), update(kv[1], proj('v')))
    mask = jnp.arange(CONTEXT)[None, :] <= pos[:, None]
    x = ffn(x, attend(proj('q'), *kv, mask=mask), w)
    y = jax.nn.gelu(linear(x, w, 'per_layer_input_gate')) * per
    y = rms(linear(y, w, 'per_layer_projection'), w['post_per_layer_input_norm.weight'])
    return (x + y) * w['layer_scalar'], kv


@jax.jit
def scores(x, norm, table):
    z = rms(x, norm) @ table.T
    return 30 * jnp.tanh(z.astype(jnp.float32) / 30)


def forward(x, per, layers, cfg, offset=0, cache=None):
    count = cfg['num_hidden_layers'] - cfg['num_kv_shared_layers']
    assert len(layers) == len(cfg['layer_types']) and count > 0
    if cache is None:
        cache = [(None, None)] * count
    most_recent = {}
    for i, (w, kind) in enumerate(zip(layers, cfg['layer_types'], strict=True)):
        if i < count:
            most_recent[kind] = i
        index = most_recent[kind]
        x, pair = text_block(x, per[i], w, offset, cache[index],
                             wide=kind == 'full_attention', shared=i >= count)
        if i < count:
            cache[index] = pair
    return x, cache


def group(weights, prefix, n, layers):
    base = {k.removeprefix(prefix): v for k, v in weights.items()
            if k.startswith(prefix) and not k.startswith(prefix + layers)}
    base['layers'] = []
    for idx in range(n):
        key = f'{prefix}{layers}{idx}.'
        base['layers'].append({k[len(key):]: v for k, v in weights.items() if k.startswith(key)})
    return base


def organize(weights, cfg):
    lm = group(weights, 'model.language_model.', cfg['text_config']['num_hidden_layers'], 'layers.')
    vis = group(weights, 'model.vision_tower.', cfg['vision_config']['num_hidden_layers'], 'encoder.layers.')
    vis['project'] = weights['model.embed_vision.embedding_projection.weight']
    return lm, vis


def read_weights(path, dev, progress):
    # The 5.64 GB token-specific PLE table is a CPU lookup. Transfer only selected rows.
    with path.open('rb') as f:
        n = int.from_bytes(f.read(8), 'little')
        assert n < 1 << 22
        header = f.read(n)
    entries = json.loads(header)
    w = {}
    digest = hashlib.sha256((n.to_bytes(8, 'little') + header))
    start = n + 8
    offsets = [(v['data_offsets'], k, v) for k, v in entries.items() if k != '__metadata__']
    with path.open('rb') as f:
        f.seek(start)
        for i, ((a, b), name, spec) in enumerate(sorted(offsets)):
            shape = spec['shape']
            assert spec['dtype'] == 'BF16' and b - a == 2 * math.prod(shape) and f.tell() == start + a
            host = name == 'model.language_model.embed_tokens_per_layer.weight'
            skip = ('audio' in name or (name.startswith('model.language_model.layers.')
                    and int(name.split('.')[3]) >= 24 and name.endswith(
                        ('self_attn.k_proj.weight', 'self_attn.k_norm.weight', 'self_attn.v_proj.weight'))))
            buf = None if skip else np.empty(math.prod(shape), dtype=ml_dtypes.bfloat16)
            view = None if skip else memoryview(buf.view(np.uint8))
            for off in range(0, b - a, 2**24):
                length = min(2**24, b - a - off)
                if skip:
                    data = f.read(length)
                    assert len(data) == length
                else:
                    data = view[off:off + length]
                    assert f.readinto(data) == length
                digest.update(data)
            if not skip:
                value = buf.reshape(shape)
                w[name] = value if host else jax.device_put(value, dev).block_until_ready()
            if i % 400 == 0 or host:
                progress('loaded', tensors=i + 1, through_byte=start + b)
        assert not f.read(1)
    return w, digest.hexdigest()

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


"""Add Colab preflight and obtain public, pinned files without a user token."""
import os
import shutil
import subprocess
import urllib.error

def resources(report, dev):
    info = report["resources"] = dict(host_bytes=os.sysconf('SC_PAGE_SIZE')*os.sysconf('SC_PHYS_PAGES'),
                                      cpus=os.cpu_count(), free_bytes=shutil.disk_usage('/content').free)
    stats = dev.memory_stats() or {}
    info['device_limit'] = stats.get('bytes_limit')
    if dev.platform == 'gpu':
        info['nvidia_smi'] = subprocess.check_output(
            ['nvidia-smi','--query-gpu=name,memory.total,driver_version','--format=csv,noheader'],
            text=True).strip().splitlines()
    event('resources', **info)
    assert info['free_bytes'] > 19_000_000_000
    if not report['packages']['tokenizers']:
        subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '--disable-pip-version-check',
                        'tokenizers==0.23.3'], timeout=90, check=True)
        report['packages']['tokenizers'] = im.version('tokenizers')
    assert report['packages']['tokenizers']


def download(report, name, size):
    target = Path('/content/sg020-input') / name
    target.parent.mkdir(exist_ok=True)
    url = 'https://huggingface.co/' + SPEC['model'] + '/resolve/' + SPEC['model_rev'] + '/' + name
    start = time.perf_counter()
    info = dict(name=name,size=size,attempts=0,failures=[])
    report.setdefault('downloads',[]).append(info)
    for i in range(3):
        if target.exists() and target.stat().st_size == size:
            info["reused"] = True
            break
        offset = target.stat().st_size if target.exists() else 0
        assert 0 <= offset < size
        req = urllib.request.Request(url, headers={'Accept-Encoding':'identity',
                    'User-Agent':'SceneGraph-020', **({'Range':f'bytes={offset}-'} if offset else {})})
        info['attempts'] += 1
        try:
            with urllib.request.urlopen(req, timeout=75) as r:
                assert r.url.startswith('https://')
                if offset and r.status == 200:
                    offset = 0
                assert (not offset and r.status == 200) or (r.status == 206 and
                        r.headers.get('Content-Range') == f'bytes {offset}-{size-1}/{size}')
                with target.open('ab' if offset else 'wb') as f:
                    while chunk := r.read(8*1024*1024):
                        assert f.tell()+len(chunk) <= size
                        f.write(chunk)
                        if f.tell()//(2**30) != (f.tell()-len(chunk))//(2**30):
                            event('download', name=name, bytes=f.tell())
            if target.stat().st_size == size:
                break
            raise EOFError('incomplete file')
        except Exception as err:
            code = getattr(err,'code',None)
            info['failures'].append([type(err).__name__,code])
            event('download_error', name=name, kind=type(err).__name__, status=code)
            if code in (401,403,404) or i==2 or isinstance(err,AssertionError):
                raise RuntimeError('asset download failed') from None
            time.sleep(3*(i+1))
    assert target.stat().st_size == size
    info['seconds'] = time.perf_counter()-start
    event('downloaded', name=name, seconds=round(info['seconds'],3))
    return target


def weights_for_colab(report, dev):
    resources(report, dev)
    download(report,'config.json',5145)
    download(report,'tokenizer.json',32169626)
    return download(report,'model.safetensors',15992595884)


def task(report):
    device = SPEC['backend']
    assert device in ('cpu', 'tpu', 'gpu')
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
        files = [weights_for_colab(report, dev)]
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
        raise SystemExit(2) from None
    finally:
        report.update(finished_utc=now(), elapsed_s=time.perf_counter()-tic)
        b = (json.dumps(report, ensure_ascii=False, sort_keys=True, allow_nan=False) + '\n').encode()
        assert len(b) <= 65536
        Path('/content/'+SPEC['run_id']+'.json').write_bytes(b)
        print('RESULT', SPEC['run_id'], sha(b), 'success', report['success'], 'bytes', len(b), flush=True)


if __name__ == '__main__':
    run()
