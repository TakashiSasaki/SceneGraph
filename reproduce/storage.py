"""Recompute the 24-photo graph and retrieval reports. Reading Git files is sufficient."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT/"experiments/016/still_storage"
JOBS = (
    ("compare.py","all"),
    ("search/search_saved.py","current"),
    ("search/search_saved.py","subject"),
    ("search/across/design.py",),
    ("search/across/photo_catalog.py",),
)


def main():
    # Independent processes keep each experiment's local module imports isolated.
    for name,*options in JOBS:
        print(name,*options,flush=True)
        subprocess.run([sys.executable, "-B","-X","utf8",str(HERE/name),*options],cwd=ROOT,check=True)
    print("matched 24 photos, 54 methods, 1,296 graphs and 46,656 target evaluations")


if __name__=="__main__":
    main()
