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
