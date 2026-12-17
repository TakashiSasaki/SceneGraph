"""Register every target and search request before running catalog retrieval."""
from collections import Counter, defaultdict
import gzip
from itertools import product
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import search_saved as s
from search_saved import S, c, m, digest, packed, require, save_or_check, sha, stream_rows

SCOPES = ("given", "scene", "medium", "all")
CUES = ("parsed", "color", "strict")
ORDERS = ("plain", "spread", "linked")
LIMITS = (1, 3, 10)


def ask(q):
    return dict(ja=q["ja"], label=q["label"], code=q["code"], hint=q["hint"],
                adjacent=q["predicates"][0] == "left_of")


def universe(refs, i, scope):
    require(scope in SCOPES, "scope")
    if scope == "given":
        return (i,)
    if scope == "all":
        return tuple(sorted(refs))
    return tuple(sorted(z for z in refs if refs[z][scope] == refs[i][scope]))


def plan(save=False):
    refs, questions, single = s.plan()
    where = [q for q in questions if q["kind"] == "where"]
    sources = {r["id"]: r for r in stream_rows(S / "panel/inputs.jsonl")}
    methods = sorted({(x["family"], x["condition"]) for x in single})
    require(len(methods) == 54 and len({q["ja"] for q in where}) == 20, "scope drift")
    groups = defaultdict(list)
    for scope, q in product(SCOPES, where):
        images = universe(refs, q["image"], scope)
        groups[scope, images, q["ja"]].append(q)
    requests = []
    for k, ((scope, images, ja), targets) in enumerate(sorted(groups.items())):
        query = ask(targets[0])
        require(all(ask(x) == query and x["ja"] == ja for x in targets), "ambiguous prompt")
        require(len(targets) == len({x["image"] for x in targets}), "repeated image")
        requests.append(dict(id=f"q{k:03}", scope=scope, images=images, query=query,
                             targets=sorted(x["id"] for x in targets)))
    require(Counter(x["scope"] for x in requests) == dict(given=24, scene=24, medium=20, all=20),
            "unexpected sharing")
    jobs = [dict(family=f, condition=k, request=r["id"], scope=r["scope"], cue=cue, order=order,
                 positive=target)
            for (f, k), r, cue, order in product(methods, requests, CUES, ORDERS)
            for target in r["targets"]]
    require(len(jobs) == 46656, "denominator")
    paths = [Path(__file__), HERE / "PROTOCOL.md", Path(s.__file__), Path(c.__file__), Path(m.__file__),
             S / "panel/inputs.jsonl", S / "evaluation/lock.json", S / "evaluation/queries.jsonl",
             S / "evaluation/reference.jsonl", *(S / folder / "units.jsonl" for folder in set(s.INPUTS.values())),
             *(HERE.parent / "reports" / mode / "receipt.json" for mode in s.MODES)]
    files = {"requests.jsonl": b"".join(packed(x) + b"\n" for x in requests),
             "plan.tsv.gz": gzip.compress(c.as_tsv(jobs), mtime=0)}
    proof = dict(methods=len(methods), graph_count=len(methods)*len(refs), targets=len(jobs),
                 requests=len(requests)*len(methods)*len(CUES)*len(ORDERS), limits=LIMITS,
                 files={k: digest(data) for k, data in files.items()},
                 inputs={p.relative_to(S).as_posix(): sha(p) for p in paths})
    files["registration.json"] = packed(proof) + b"\n"
    for name, body in files.items():
        save_or_check(HERE / name, body, save)
    return refs, questions, methods, requests, jobs, sources


if __name__ == "__main__":
    _, _, methods, requests, jobs, _ = plan("--save" in sys.argv)
    print(len(methods), len(requests), len(jobs), sha(HERE / "registration.json"))
