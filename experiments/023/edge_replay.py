"""Secondary check against the 016 exact-triple rule, separate from the label rule."""
import argparse
import gzip
import json
import sys

from replay import HERE,inputs,require,put,sha,tsv,table
from label_replay import stream
from label_watch import observe
from edge_watch import EdgeWatch
sys.path.insert(0,str(HERE.parent/"016/scope_grid/prefix"))
from signals import edges


def evaluate(download):
    fixed=table(gzip.decompress((HERE/"warnings.tsv.gz").read_bytes()))
    output=[]
    for (sample,r,raw),old in zip(inputs(download),fixed,strict=True):
        require(sample==old["sample"] and r["attempt"]==old["attempt"],"changed attempt")
        if raw is None:continue
        require(sha(raw)==old["response_sha"],"response hash")
        text=json.loads(raw)["choices"][0]["message"]["content"]
        expected={}
        edges(text,expected)
        if "edge8" in expected and len(text)>=3072:
            expected["gate"]=max(3072,expected["edge8"])
        actual={}
        watcher=EdgeWatch()
        for start in range(0,len(text),37):
            for a in watcher.feed(text[start:start+37]):
                key="gate" if a.minimum_text else "edge"+str(a.copies)
                require(key not in actual,"repeated alarm")
                actual[key]=a.at
        require(actual==expected,"differing triple warnings")
        if not actual:continue
        notices=[]
        list(observe(stream(text),notices.append,relations=True))
        emitted=[a for a in notices if a["kind"]=="edge"]
        require(len(emitted)==len(expected),"observer lost warning")
        for alert in emitted:
            n=alert["at"]
            require(len(EdgeWatch().feed(text[:n-1]))<len(EdgeWatch().feed(text[:n])),"boundary")
        row={k:old[k] for k in ("sample","attempt","task","outcome","tokens","chars","cap_period")}
        row.update({k:actual.get(k,0) for k in ("edge4","edge8","edge16","gate")})
        output.append(row)
    return tsv(output)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--offline",action="store_true")
    mode.add_argument("--download",action="store_true")
    parser.add_argument("--write",action="store_true")
    args=parser.parse_args()
    dest=HERE/"edges.tsv"
    if args.offline or args.download:
        data=evaluate(args.download)
        if args.write:put(dest,data)
        require(data==dest.read_bytes(),"changed edge warnings")
    else:require(not args.write,"require original evidence")
    print(dest.read_text(encoding="utf8").strip())
