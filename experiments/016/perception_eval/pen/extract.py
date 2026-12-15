"""Read only image inputs, saved detections and raw scores here. Rank without consulting labels."""
import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
sys.path[:0] = [str(EXP/"last_seen"), str(EXP.parent/"objects_replica/record")]
import retrieve as r
from retrieve import sha, packed, read, digest, check, stream_rows
import detect as d
import reconstruct as tensors

CUTS = (30, 20, 15, 10, 5)
PLAN = "6ec43980171b19eb7a7adf749b1b36254e7605a9203a2df48309e5026618618d"
PINS = {HERE/"PLAN.md": PLAN,
        EXP/"predictions/receipt.json": "52e92aeffbff56a9e1e2366660e9eb10a67cddf43c6282b29ac833f34d9b86fd",
        Path(tensors.__file__): "8a55ca6e9f1b9f8c50e0fa93f0ba6ced360969dd09dc0ff91030cc30f8aff0b6"}


def pen_index(queries):
    index, = [i for i, q in enumerate(queries) if "pen" in [t.strip() for t in q.split(".")]]
    return index


def proposal_boxes(x, width, height):
    center, half = x[:, :2], x[:, 2:]*np.float32(.5)
    scale = np.asarray([width, height, width, height], np.float32)
    pixels = np.concatenate((center-half, center+half), axis=1)*scale
    return (pixels.astype(np.float64)/scale).clip(0., 1.)


def raw(path, receipt, item, prompt, tok):
    import torch
    aid = receipt["attempt"]
    request = read(path.with_name("input.json"))
    blob = read(path)
    check(path.resolve() == d.RUN/"raw"/aid[:2]/aid/"output.json"
          and sha(path) == receipt["sha256"] and blob["request_sha256"] == receipt["request"]
          and digest([item["job"], request]) == receipt["request"] and blob["outcome"] == "ok"
          and request == d.replay.expected(dict(stage="D", query=prompt, image=item["sha256"]), None),
          "wrong request/response")
    file = path.with_name("raw.npz")
    out, info = tensors.from_npz(file, blob["result"], request, tok, sha)
    check((out["width"], out["height"]) == (item["width"], item["height"]), "image dimensions")
    with np.load(file, allow_pickle=False) as z:
        boxes = proposal_boxes(z["pred_boxes"], item["width"], item["height"])
        scores = torch.from_numpy(z["logits"]).sigmoid().numpy()
    encoding = tok.encode(prompt)
    col, = [j for j, (token, (a, b)) in enumerate(zip(encoding.tokens, encoding.offsets))
            if token == "pen" and prompt[a:b] == "pen"]
    maximum = scores.max(axis=1)
    names = {}
    for v in out["rows"]:
        i = v["index"]
        maximum[i] = v["score"]  # Use actual GPU fp32 for original box thresholds.
        names[i] = v["decoded"]["0.25"].strip().lower().strip(".")
    check(np.all(maximum[[i for i in range(len(maximum)) if i not in names]] <= np.float32(.20)),
          "a censored row could decode")
    return dict(boxes=boxes, pen=scores[:, col].copy(), maximum=maximum, names=names,
                task=receipt["task"], attempt=aid, path=receipt["path"], sha256=info["sha256"],
                image=item["id"], width=item["width"], height=item["height"], col=col), out


def select_token(block, threshold):
    """Keep assigned-name proposals separate from detector text decoding."""
    proposals = []
    for j in np.flatnonzero(block["pen"] > np.float32(threshold)).tolist():
        box = block["boxes"][j].tolist()
        if box[0] < box[2] and box[1] < box[3]:
            proposals.append(dict(label="pen", bbox=box, score=float(block["pen"][j]), raw_index=j))
    proposals.sort(key=lambda x: (-x["score"], x["bbox"], x["raw_index"]))
    return d.r.merge([("pen-score", proposals)], threshold=.50)[0]


def native_check(block, out, row, qi):
    replayed = [n for n in d.r.detector_nodes([out], int(row["condition"].split("-")[1])/100)[0]
                if n["label"] == "pen"]
    saved = [n for n in row["nodes"] if n["label"] == "pen"]
    check(len(replayed) == len(saved), "replayed count")
    for a, b in zip(replayed, saved):
        j = a["raw_index"][1]
        check(b["raw_index"] == [qi, j] and b["bbox"] == a["bbox"] == block["boxes"][j].tolist()
              and a["score"] == b["score"] and block["names"][j] == "pen", "replayed node")


def token_query(q, nodes, cut):
    prefix = [n for n in nodes if n["frame"] <= q["end_frame"]]
    group = q["condition"].split("-")[0]
    return dict(q, condition=f"{group}-token-{cut:02d}", orders={k: r.rank(prefix,k) for k in r.RULES})


def extract():
    import torch
    torch.set_num_threads(1)
    for p, value in PINS.items():
        check(sha(p) == value, "prior changed "+p.name)
    pred, queries, plan = r.run(False)
    cfg = read(EXP/"registration/config.json")
    check(all(sha(d.ROOT/k) == v for k, v in cfg["code"].items())
          and sha(d.base.d.WEIGHTS/"tokenizer.json") == cfg["versions"]["grounding-dino-tiny/tokenizer.json"],
          "changed detector code or tokenizer")
    digest_config = digest(cfg)
    src = {x["id"]:x for x in cfg["sources"]}
    with gzip.open(EXP/"predictions/attempts.jsonl.gz") as z:
        attempts = [a for a in map(json.loads,z) if a["selected"]]
    records = {a["task"]: a for a in attempts}
    check(len(records) == len(attempts) == 6200 and all(a["outcome"] == "ok" for a in attempts), "run failures")
    tokenizer = tensors.native_tokenizer(d.base.d)
    by_key = {(row["id"],row["condition"]): row for row in pred}
    blocks, added, evidence = {}, defaultdict(list), []
    for item in src.values():
        check(sha(d.MEDIA/item["path"]) == item["sha256"], "wrong image")
        clip, frame = item["clip"], item["frame"]
        for group, prompts in d.QUERIES.items():
            qi = pen_index(prompts)
            receipt = records[d.job_id(item, group, qi)]
            b, out = raw(d.RUN/receipt["path"], receipt, dict(item, job=digest_config), prompts[qi], tokenizer)
            blocks[clip,frame,group] = b
            for cut in (30,20):
                native_check(b, out, by_key[item["id"],f"{group}-{cut}"], qi)
            evidence.append(dict(clip=clip, frame=frame, group=group, t_us=item["t_us"], image=item["id"],
                image_sha=item["sha256"], task=b["task"], attempt=b["attempt"], path=b["path"],
                raw_sha256=b["sha256"], token_column=b["col"], decoded_rows=len(out["rows"])))
            keep = select_token(b,.05)
            for cut in CUTS:
                for n in keep:
                    if n["score"] > float(np.float32(cut/100)):
                        added[clip,group,cut].append(dict(frame=frame,t_us=item["t_us"],node=n["id"],image=item["id"],
                            bbox=n["bbox"],score=n["score"],request=b["task"],raw=n["raw_index"]))
    check(len(blocks) == 1240, "missing pen opportunity")
    original = [q for q in queries if q["label"] == "pen"]
    extra = [token_query(q, added[q["clip"],q["condition"].split("-")[0],cut], cut)
             for q in original if q["condition"].endswith("-20") for cut in CUTS]
    check(len(original)==200 and len(extra)==500, "query count")
    print("replayed", len(blocks), "arrays;", len(blocks)*900, "rows", flush=True)
    return pred, original+extra, blocks, evidence, plan
