"""Accepted physical GPUs for new work. The original results keep their actual requests."""

GPU_ORDER=("T4","L4","A100")
KAGGLE_GPU={"NvidiaTeslaT4":"T4","NvidiaL4X1":"L4","NvidiaL4":"L4","NvidiaTeslaA100":"A100"}

def gpu_family(label):
    words=label.split()
    if words[:1]==["NVIDIA"]:words=words[1:]
    if words[:1]==["Tesla"]:words=words[1:]
    if not words:return None
    first=words[0]
    if first in GPU_ORDER:return first
    if first.startswith(("A100-SXM","A100-PCIE","A100-PCIe")):return "A100"
    return None

def allowed_cards(names):
    return bool(names) and all(gpu_family(name) in GPU_ORDER for name in names)

def selection(stage,shape=None):
    if shape is not None:return shape
    if stage.startswith("stage-") or "dino-" in stage:return "NvidiaTeslaT4"
    if stage=="speed":raise ValueError("the L4 speed test needs an explicit L4 request")
    return "None"
