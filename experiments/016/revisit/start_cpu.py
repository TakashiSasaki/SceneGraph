"""Launch detection or scoring with the import order used in the earlier Windows CPU runs."""
import sys


def main():
    if sys.argv[1:] not in (["detect"],["score"],["score","--save"]):
        raise SystemExit("usage: start_cpu.py detect | score [--save]")
    sys.path.insert(0,"experiments/016")
    import torch, transformers
    from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor
    if torch.cuda.is_initialized():
        raise RuntimeError("not CPU-only")
    import runpy
    sys.path.insert(0,"experiments/016/revisit")
    prog="experiments/016/revisit/"
    sys.argv=([prog+"detect.py","run"] if sys.argv[1]=="detect"
              else [prog+"retake_score.py",*sys.argv[2:]])
    runpy.run_path(sys.argv[0],run_name="__main__")


if __name__=="__main__":
    main()
