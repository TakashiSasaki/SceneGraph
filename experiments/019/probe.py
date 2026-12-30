"""Verify a TPU calculation and the pinned Kaggle Gemma model before inference."""
import hashlib
import importlib.metadata as im
import json
from pathlib import Path
import time


def probe():
    import jax
    import jax.numpy as jnp
    import numpy as np
    versions = {}
    for name in ("jax", "jaxlib", "libtpu", "torch", "torch-xla", "transformers",
                 "gemma", "flax", "safetensors", "pillow", "tokenizers", "numpy"):
        try:
            versions[name] = im.version(name)
        except im.PackageNotFoundError:
            versions[name] = None
    devs = jax.devices("tpu")
    assert devs and all(d.platform == "tpu" for d in devs)
    a = jax.device_put(np.ones((256, 256), np.float32), devs[0])
    t = time.perf_counter()
    y = jax.jit(lambda x: x.astype(jnp.bfloat16) @ x.astype(jnp.bfloat16))(a)
    y.block_until_ready()
    elapsed = time.perf_counter() - t
    assert all(d.platform == "tpu" for d in y.devices()) and np.all(np.asarray(y) == 256)
    r = dict(packages=versions, devices=[str(d) for d in devs], kind=devs[0].device_kind,
             elapsed_s=elapsed, compute=str(y.device), value=float(np.asarray(y)[0, 0]))
    print("TPU_PROBE", json.dumps(r), flush=True)
    model, = Path("/kaggle/input").rglob("model.safetensors")
    assert model.stat().st_size == 15992595884
    cfg = model.with_name("config.json").read_bytes()
    assert json.loads(cfg)["model_type"] == "gemma4"
    r.update(weights_bytes=model.stat().st_size, config_sha256=hashlib.sha256(cfg).hexdigest())
    print("GEMMA_PROBE", json.dumps(r), flush=True)
    return r


if __name__ == "__main__":
    probe()
