"""Independent single-worker OCR replay, preserving native warnings and API completion flags."""
from evidence import digest, parse, provenance, publish, read, require, sha, stable
import subprocess
import sys


def worker():
    from unittest.mock import patch
    import read_text
    binding = read_text.ocr.t
    original = binding.PyTessBaseAPI

    class Observed:
        def __init__(self,**kwargs):
            self.context = original(**kwargs)
            self.index = 0

        def __enter__(self):
            self.api = self.context.__enter__()
            return self

        def __exit__(self,*args):
            return self.context.__exit__(*args)

        def __getattr__(self,name):
            return getattr(self.api,name)

        def Recognize(self):
            print("JOB",self.index,file=sys.stderr,flush=True)
            self.index += 1
            ok = self.api.Recognize()
            print("DONE",int(ok),file=sys.stderr,flush=True)
            return ok

    sys.argv.remove("--worker")
    require("--check" in sys.argv and "--save" not in sys.argv,"read-only child required")
    with patch.object(binding,"PyTessBaseAPI",Observed):
        read_text.main()


def audit(stream,total):
    failed, warnings = [],{}
    seen = finished = 0
    for line in stream.decode("utf8","replace").splitlines():
        if line.startswith("JOB "):
            require(int(line.split()[1])==seen,"wrong job sequence")
            seen+=1
        elif line.startswith("DONE "):
            require(finished<seen,"completion before start")
            if not int(line.split()[1]):
                failed.append(seen-1)
            finished+=1
        elif line.strip():
            warnings.setdefault(str(seen-1),[]).append(line)
    require(finished==seen==total,"not all Tesseract calls returned")
    return dict(jobs=seen,returned_false=failed,native_stderr=warnings,
                affected=len(warnings),stderr_sha256=digest(stream))


def main():
    folder,check = parse(__doc__)
    meta = read(folder/"ocr/manifest.json")
    result = subprocess.run([sys.executable,"-B",__file__,"--worker","--check",folder.name],
                            stderr=subprocess.PIPE)
    if result.returncode:
        raise RuntimeError(result.stderr[-1200:].decode("utf8","replace"))
    data = audit(result.stderr,meta["jobs"])
    summary = dict(ocr_sha256=sha(folder/"ocr/manifest.json"),code=provenance(["check_ocr.py"]),
                   full_byte_replay=True,jobs=data["jobs"],api_false=len(data["returned_false"]),
                   native_stderr_jobs=data["affected"])
    publish(folder/"ocr_replay",summary,{"diagnostics.json":stable(data)},check)
    print(summary)


if __name__=="__main__":
    worker() if "--worker" in sys.argv else main()
