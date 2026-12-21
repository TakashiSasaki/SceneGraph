"""Run the original offline checks for 002-014, comparing in memory without altering the reports."""
import argparse
from contextlib import chdir
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import runpy
from unittest.mock import patch

EX = Path(__file__).resolve().parents[1]/"experiments"
STUDIES = [f"{n:03d}" for n in range(2,15)]


def check(study):
    if not __debug__:
        raise RuntimeError("The original checks use assertions. Do not use python -O.")
    script = {"002":"audit_saved_outputs.py", "003":"verify_materials.py", "010":"evaluate.py", "014":"analyze_v2.py"}.get(study,"verify.py")
    seen = []

    def compare(path, body, *args, **kwargs):
        if path.suffix==".json":
            same = json.loads(body)==json.loads(path.read_bytes())
        else:
            same = body.replace("\r\n","\n")==path.read_text("utf8")
        if not same:
            raise ValueError("different result: "+str(path))
        seen.append(path.resolve().relative_to(EX).as_posix())
        return len(body)

    with chdir(EX.parent), patch.object(Path,"write_text",compare), redirect_stdout(io.StringIO()):
        runpy.run_path(str(EX/study/script),run_name="__main__")
    if len(seen)!=(2 if study=="014" else 1):
        raise ValueError("unexpected number of reports for "+study)
    print("matched",*seen,flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("studies",nargs="*")
    for name in parser.parse_args().studies or STUDIES:
        if name not in STUDIES:
            parser.error("choose from 002 to 014")
        check(name)
