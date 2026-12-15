"""Replay OCR once, capture native stderr interleaved with IDs, and verify every raw TSV."""
import argparse
import subprocess
import sys

from capture import HERE, ANGLES, geometry, sha, keep, zipdata, packed, require, unzip


def child():
    import readcuts
    source=readcuts.perform
    rotated=readcuts.rotated
    current=[]
    def track(api,pic,task):
        current[:]=[task["key"]]
        result=source(api,pic,task)
        print("END",file=sys.stderr,flush=True)
        return result
    def mark(img,angle):
        print("PASS",current[0],angle,file=sys.stderr,flush=True)
        return rotated(img,angle)
    readcuts.perform=track
    readcuts.rotated=mark
    readcuts.words(repeat=True)


def parse(raw, plan):
    warnings={}
    outside=[]
    expected=[(t["key"],angle) for t in plan["tasks"] for angle in ANGLES]
    active=None
    seen=[]
    for line in raw.splitlines():
        if line.startswith("PASS "):
            _,k,a=line.split()
            active=(k,int(a))
            seen.append(active)
        elif line=="END":
            active=None
        elif line.strip():
            if active is None:
                outside.append(line)
            else:
                warnings.setdefault(active,[]).append(line)
    require(seen==expected,"replay did not log every reading")
    return dict(readings=len(expected),outside=outside,
                flagged=[dict(key=k,angle=a,messages=w) for (k,a),w in warnings.items()])


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    mode=cli.add_mutually_exclusive_group()
    mode.add_argument("--child",action="store_true",help=argparse.SUPPRESS)
    mode.add_argument("--save",action="store_true")
    mode.add_argument("--repeat",action="store_true")
    opt=cli.parse_args()
    if opt.child:
        child()
        return
    _,spec=geometry()
    path=HERE/"replay-log.json.gz"
    if opt.save or opt.repeat:
        proc=subprocess.run([sys.executable,"-B",__file__,"--child"],stderr=subprocess.PIPE)
        if proc.returncode:
            raise RuntimeError(proc.stderr[-2000:].decode("utf8",errors="replace"))
        raw=proc.stderr.decode("utf8").replace("\r\n","\n")
        zipdata(path,packed(raw),opt.save)
    raw=unzip(path)
    logged=parse(raw,spec)
    logged.update(code=sha(__file__),log=sha(path),ocr=sha(HERE/"ocr-lock.json"))
    keep(HERE/"warnings.json",packed(logged)+b"\n",opt.save)
    print(len(logged["flagged"]),"readings with native stderr,",len(logged["outside"]),"other lines")


if __name__=="__main__":
    main()
