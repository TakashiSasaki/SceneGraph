"""Freeze the input inventory, code, protocol and existing comparator files before any requests."""
import argparse
import json
import execute
from execute import HERE,ROOT,require,log

PINNED=("register.py","PROTOCOL.md","execute.py","score.py","../reports/answers.jsonl",
        "../checkpoints.tsv","../observations.py","../citations.py","../run.py","../lookup.py",
        "../../storage_history/replay.py","../../storage_history/scenario.py","../../storage_history/annotations.tsv",
        "../../storage_history/reports/checks.json","../../storage_media/cases.jsonl",
        "../../storage_media/observations.jsonl","../../storage_media/sequence_compare.py")


def build():
    jobs=execute.jobs()
    cfg=execute.registration(jobs)
    return dict(config_sha256=log.digest(cfg),scope="development; exploratory, not independent",
                source_tasks=execute.BASE_SHA,primary="pair_cited / 40 versus SEQ",
                cap=execute.CAP,questions=execute.QUESTIONS,prompt=execute.PROMPT,
                requests={t:{k:meta[k] for k in ("panel_sha256","spec_sha256")} for t,(_,_,meta) in jobs.items()},
                files={name:log.sha(HERE/name) for name in PINNED})


def check(save):
    path=HERE/"registration.json"
    obj=build()
    raw=(json.dumps(obj,ensure_ascii=False,indent=2,sort_keys=True)+"\n").encode()
    if save and not path.exists():
        require(not ROOT.exists(),"new registration after preparation or execution")
        with path.open("xb") as f:
            f.write(raw)
    require(path.is_file() and path.read_bytes()==raw,"registration drift or missing")
    print(obj["config_sha256"],len(obj["requests"]),"registered, registry SHA-256",log.sha(path))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save",action="store_true")
    check(parser.parse_args().save)
