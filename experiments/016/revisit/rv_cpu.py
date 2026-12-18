"""Initialize the CPU libraries before importing the rendering/evaluation modules on Windows."""
import os


def prepare():
    os.environ.update(CUDA_VISIBLE_DEVICES="-1", OMP_NUM_THREADS="2", MKL_NUM_THREADS="2",
                      TOKENIZERS_PARALLELISM="false")
    import torch
    import transformers
    from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor
    torch.set_num_threads(2)
    if torch.cuda.is_initialized() or torch.get_num_threads()!=2:
        raise RuntimeError("unexpected accelerator or thread count")
    print("CPU", torch.__version__, transformers.__version__, "threads", torch.get_num_threads(), flush=True)
