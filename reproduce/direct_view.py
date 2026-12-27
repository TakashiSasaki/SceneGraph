"""Create a standalone local browser of exact reply text. No model or web server required."""
import argparse
import base64
import csv
import gzip
import json
from pathlib import Path
import zlib

import direct_inventory as di
from direct_inventory import audit, check

STATIC = Path(__file__).with_name("direct-replies.html.in")
TOKEN = b"@@DIRECT_REPLY_DATA@@"
FIELDS = ("attempt run unit condition source body payload response status tokens call_us chars "
          "complete_edges self_edges nodes edges standard_at eight_at raw_file").split()


def responses(folder):
    with gzip.open(folder/"calls.tsv.gz","rt",encoding="utf8") as fp:
        calls = list(csv.DictReader(fp,delimiter="\t"))
    groups = di.group_by(calls,"raw_file")
    result = {}
    for (name,), group in groups.items():
        path = audit.ROOT/name
        check(path==path.resolve() and path.is_relative_to(di.BASE) and path.name=="responses.jsonl.gz","foreign source")
        needed = di.unique(group,"attempt")
        with gzip.open(path, "rt",encoding="utf8") as fp:
            for rec in map(json.loads,fp):
                key = rec["attempt"]
                if (key,) not in needed:
                    continue
                row = needed[key,]
                text = json.loads(rec["raw"])["choices"][0]["message"]["content"]
                check(key not in result and row["source"]==rec["request"]["image_sha256"]
                      and di.ev.pair(rec)==di.ev.pair(row) and row["payload"]==rec["payload"]
                      and row["body"]==audit.digest(text.encode()) and len(text)==int(row["chars"])
                      and row["response"]==audit.digest(rec["raw"].encode()),"wrong reply")
                result[key] = {k:row[k] for k in FIELDS} | {"text":text}
    check(len(calls)==len(result)>0,"missing content")
    return [result[row["attempt"]] for row in calls]


def assemble(folder=di.HERE):
    data = responses(folder)
    if folder==di.HERE:
        check(len(data)==3088 and len({r["source"] for r in data})==755,"changed baseline sample")
    else:
        # Each TUM sequence has one preceding pilot exposure. Include only the same
        # model's two earlier calls for those files, marked by their original run id.
        pilot = [r for r in responses(di.HERE) if r["run"]=="tum-pilot-v1"]
        index = {(r["condition"],r["source"]) for r in data}
        extra = [r for r in pilot if (r["condition"],r["source"]) in index]
        clips = {r["unit"].rsplit("_",1)[0] for r in data}
        check(len(extra)==len(clips)*2 and clips=={r["unit"].rsplit("_",1)[0] for r in extra},
              "wrong pilot subset")
        data += extra
    selected = set()
    for r in data:
        check(r["attempt"] not in selected,"duplicate attempt")
        selected.add(r["attempt"])
    return json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()


def render(folder, write):
    content = assemble(folder)
    before,after = STATIC.read_bytes().replace(b"\r\n",b"\n").split(TOKEN)
    path = folder/"view.html"
    if write and not path.exists():
        with path.open("xb") as stream:
            stream.write(before+base64.b64encode(zlib.compress(content,9))+after)
    saved = path.read_bytes().replace(b"\r\n",b"\n")
    check(saved.startswith(before) and saved.endswith(after),"changed browser shell")
    raw = base64.b64decode(saved[len(before):-len(after)],validate=True)
    reader = zlib.decompressobj()
    check(reader.decompress(raw)+reader.flush()==content and reader.eof and not reader.unused_data,
          "encoded reply contents differ")
    print("Verified",len(json.loads(content)),"complete replies",len(saved),"bytes")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    parser.add_argument("--tum",choices=("Q","G"))
    parser.add_argument("--through",type=int,choices=range(1,7))
    args = parser.parse_args()
    check(bool(args.tum)==bool(args.through),"use --tum and --through together")
    render(di.HERE/"tum"/args.tum/("through-"+str(args.through)) if args.tum else di.HERE,args.write)
