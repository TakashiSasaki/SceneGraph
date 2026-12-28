"""Inspect the recorded GGUF context fields and check the smaller TUM server settings."""
import argparse
import csv
import hashlib
import struct
from pathlib import Path

import generation_limits as gl
import models
from generation_limits import check, td, tsv, write_or_verify
from reply_time import MODELS


def context(handle):
    """Read early metadata of the two pinned little-endian GGUF v3 files only."""
    def take(n):
        check(n <= 65536 and handle.tell()+n <= 65536, "GGUF metadata beyond expected prefix")
        data = handle.read(n)
        check(len(data) == n, "incomplete GGUF header")
        return data

    def number(code):
        return struct.unpack("<"+code, take(struct.calcsize("<"+code)))[0]

    def string():
        return take(number("Q")).decode("utf8")

    def field(tag, array=False):
        if tag == 8:
            return string()
        if tag == 9:
            check(not array, "unexpected nested array")
            item, n = number("I"), number("Q")
            check(n <= 1024, "unexpected early array")
            for _ in range(n):
                field(item, True)
            return None
        formats = {0:"B",1:"b",2:"H",3:"h",4:"I",5:"i",6:"f",7:"?",10:"Q",11:"q",12:"d"}
        check(tag in formats, "unexpected GGUF type")
        return number(formats[tag])

    magic, version, _, entries = struct.unpack("<4sIQQ", take(24))
    check(magic == b"GGUF" and version == 3 and entries <= 10000, "not the pinned GGUF format")
    arch = None
    for _ in range(entries):
        key = string()
        tag = number("I")
        offset = handle.tell()
        value = field(tag)
        if key == "general.architecture":
            check(tag == 8 and value and not arch, "ambiguous architecture")
            arch = value
        if arch and key == arch+".context_length":
            check(tag in (4,10) and value > 0, "bad context field")
            return dict(key=key, value_offset=offset, type_id=tag, context_length=value)
    raise ValueError("missing GGUF context field")


def verify(args):
    measured = []
    for m, path, meta in models.models():
        if m not in MODELS or path.name != MODELS[m]:
            continue
        file = (args.qwen if m == "Q" else args.gemma) or path
        base = dict(model=m, file=path.name, sha256=meta["sha256"], bytes=meta["bytes"])
        if args.weights:
            with file.open("rb") as handle:
                fields = context(handle)
                handle.seek(0)
                check(file.stat().st_size == meta["bytes"] and
                      hashlib.file_digest(handle, "sha256").hexdigest() == meta["sha256"],
                      "different model file")
            measured.append(dict(**base, **fields))
        else:
            with (gl.HERE/"models.tsv").open(encoding="utf8") as f:
                row, = [r for r in csv.DictReader(f,delimiter="\t") if r["model"] == m]
            check(all(str(v) == row[k] for k,v in base.items()), "model provenance mismatch")
            measured.append(row)
    check([r["model"] for r in measured] == ["Q","G"], "missing models")
    write_or_verify(gl.HERE, {"models.tsv":tsv(measured)}, args.write)
    if args.through:
        group = td.BASE/"paired"/f"through-{args.through}"
        servers = gl.unique(gl.read_table(group/"servers.tsv"), "run", "server")
        calls = list(td.rows(group/"calls.tsv.gz"))
        check(len(calls) == 4*sum(td.CLIPS[x] for x in td.indices(args.through)), "incomplete TUM")
        for row in calls:
            props = servers[row["run"],row["server"]]
            check(props["slots"] == "1" and props["context"] == row["context"] == "8192"
                  and row["cap"] == "4096" and row["server"].startswith(row["model"]+"-")
                  and int(row["prompt"])+int(row["generated"])+int(row["spare"]) == 8192,
                  "wrong server or request context")
        print(len(calls), "TUM calls verified against", len(servers), "servers")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--through", type=int, choices=range(1,7))
    parser.add_argument("--weights", action="store_true", help="check full local model files")
    parser.add_argument("--qwen", type=Path)
    parser.add_argument("--gemma", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if not args.weights and (args.write or args.qwen or args.gemma):
        parser.error("writing or selecting files requires --weights")
    verify(args)
