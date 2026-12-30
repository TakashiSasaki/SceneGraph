"""CPU test, random tiny weights. Does not measure performance or model quality."""
import numpy as np
import torch
from transformers.models.gemma4 import modeling_gemma4 as hf
import jax
import jax.numpy as jnp

import jax_gemma as sg


def compare(label, got, expected):
    a, b = np.asarray(got), expected.cpu().numpy()
    np.testing.assert_allclose(a, b, atol=3e-5, rtol=3e-4)
    print(label, a.shape, float(np.max(np.abs(a - b))))


@torch.no_grad()
def test_reference():
    torch.manual_seed(1978)
    torch.set_num_threads(2)
    gen = np.random.default_rng(1978)
    t = hf.Gemma4TextConfig(
        vocab_size=320, vocab_size_per_layer_input=320, hidden_size=64,
        hidden_size_per_layer_input=16, num_hidden_layers=6, num_kv_shared_layers=2,
        num_attention_heads=4, num_key_value_heads=2, head_dim=16, global_head_dim=32,
        intermediate_size=112, max_position_embeddings=512, sliding_window=512,
        layer_types=['sliding_attention', 'full_attention'] * 3,
        attention_k_eq_v=False, use_double_wide_mlp=False,
        rope_parameters={'full_attention': dict(rope_type='proportional',
                                                 partial_rotary_factor=.25, rope_theta=1e6),
                         'sliding_attention': dict(rope_type='default', rope_theta=1e4)})
    v = hf.Gemma4VisionConfig(
        hidden_size=64, intermediate_size=128, head_dim=16, num_hidden_layers=2,
        num_attention_heads=4, num_key_value_heads=4, pooling_kernel_size=3,
        use_clipped_linears=True, position_embedding_size=64,
        rope_parameters=dict(rope_type='default', rope_theta=100.))
    cfg = hf.Gemma4Config(text_config=t, vision_config=v, audio_config=None,
                          image_token_id=300, boi_token_id=301, eoi_token_id=302)
    for c in (cfg, v, t):
        c._attn_implementation = 'eager'
    model = hf.Gemma4ForConditionalGeneration(cfg).eval()
    assert model.lm_head.weight.data_ptr() == model.model.language_model.embed_tokens.weight.data_ptr()
    for name, weight in model.named_parameters():
        if 'position_embedding_table' in name:
            weight.normal_(0, .08)
        if 'norm' in name or 'layer_scalar' in name:
            weight.uniform_(.8, 1.2)
    raw = {k: jnp.asarray(v.detach().numpy()) for k, v in model.state_dict().items()}
    lm, vis = sg.organize(raw, cfg.to_dict())
    layers = lm.pop('layers')
    table = lm.pop('embed_tokens_per_layer.weight')
    p = gen.random((54, 768), dtype=np.float32)
    xy = np.stack(np.meshgrid(np.arange(9), np.arange(6)), axis=-1).reshape(-1, 2)
    kw = dict(pixel_values=torch.from_numpy(p[None]), image_position_ids=torch.tensor(xy[None]))
    img = sg.vision(p, xy.astype(np.int32), (6, 9), vis)
    ref = model.model.get_image_features(**kw, return_dict=True)
    compare('vision', img, ref.pooler_output.reshape(-1, t.hidden_size))
    for mixed in (False, True):
        seq = [2, 12, 33] + ([301] + [300] * 6 + [302] if mixed else []) + [43, 29]
        orig = len(seq)
        full = torch.tensor([seq + [15, 72]])
        hf_logits = model(input_ids=full, use_cache=False, **(kw if mixed else {})).logits[0]
        cache = None
        for offset, end in ((0, orig), (orig, orig+1), (orig+1, orig+2)):
            ids = full[0, offset:end].numpy().copy()
            ids[ids == 300] = 0
            if offset == 0:
                ids = np.pad(ids, (0, 32-len(ids)))
            ple = table[ids].reshape(len(ids), t.num_hidden_layers, -1)
            x, per = sg.prepare(ids, ple, lm, img if mixed and not offset else None, 4)
            y, cache = sg.forward(x, per, layers, t.to_dict(), offset, cache)
            logits = sg.scores(y[:end-offset], lm['norm.weight'], lm['embed_tokens.weight'])
            compare(('mixed' if mixed else 'text') + str(offset), logits, hf_logits[offset:end])
            assert list(np.argmax(np.asarray(logits), -1)) == hf_logits[offset:end].argmax(-1).tolist()
    print('PASS', jax.default_backend())


if __name__ == '__main__':
    test_reference()
