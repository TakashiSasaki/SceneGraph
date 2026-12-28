"""Compare two failures on the same source frame, with counts for the entire paired sample."""
import argparse
import json
from pathlib import Path

from tum_pairs import BASE, MODELS, audit, boxes, check, destination, ev, gl, td, tsv, unique, write_or_verify

FRAME = "freiburg1_desk:00000233"
TEMPLATE = Path(__file__).with_name("same-frame.html.in")


def aggregate(pairs):
    def cut(r):
        check((r["boundary"] != "stop") == (r["outcome"] == "truncated"), "wrong boundary")
        return r["boundary"] != "stop"
    flags = [(cut(q),cut(g)) for q,g in pairs]
    both = [(q,g) for (q,g),(a,b) in zip(pairs,flags,strict=True) if a and b]
    different = [(q,g) for q,g in both if int(q["edge_run"]) >= 8 and int(g["periodic_chars"]) > 0]
    return dict(frames=len(flags), both=len(both), q_only=flags.count((True,False)),
                g_only=flags.count((False,True)), neither=flags.count((False,False)),
                two_signals=sum(q["signal"] == g["signal"] == "1" for q,g in both),
                q_edges_g_text=len(different),
                q_edges_g_text_no_edge_repeat=sum(int(g["top_edge"]) < 8 for _,g in different))


def table(frames, calls):
    data = []
    for clip in ["all"]+list(dict.fromkeys(f["clip"] for f in frames)):
        for group in ("all", "new", "pilot"):
            part = [f for f in frames if (clip == "all" or f["clip"] == clip)
                    and (group == "all" or int(f["pilot"]) == int(group == "pilot"))]
            if not part:
                continue
            rows = []
            for f in part:
                pair = [calls[f[m+"_attempt"],] for m in MODELS]
                check(all(r["frame"] == f["frame"] and r["source"] == f["image"]
                          and r["condition"] == "R1-"+m and f[m+"_boundary"] == r["boundary"]
                          for m,r in zip(MODELS,pair,strict=True)), "different sources or tasks")
                rows.append(tuple(pair))
            data.append(dict(clip=clip, sample=group, **aggregate(rows)))
    return data


def details(msg, prompt, context, cap, attempt):
    u = msg["usage"]
    top, = msg["choices"]
    txt = top["message"]["content"]
    check(top["finish_reason"] == "length" and u["completion_tokens"] == cap == 4096
          and u["prompt_tokens"] == prompt and u["total_tokens"] == prompt+cap < context == 8192,
          "not the recorded output boundary")
    return dict(text=txt, prompt=prompt, generated=cap, spare=context-prompt-cap, attempt=attempt,
                body=audit.digest(txt.encode()), **gl.graph_details(txt))


def page(src, photo, replies):
    q, g = (replies[k] for k in MODELS)
    check(q["complete_edges"] == q["self_edges"] == 132 and q["edge_run"] == 37
          and q["last_edge"] == "n96 on n96" and q["complete_nodes"] == 0, "different Qwen repetition")
    size, copies, width = gl.periodic_end(g["text"])
    start = len(g["text"])-size
    check((size,copies,width) == (11610,1935,6) and g["text"][start:] == "_black"*copies
          and g["text"][:start].endswith('"label": "laptop_computer_1') and g["complete_nodes"] == 0
          and g["complete_edges"] == g["distinct_edges"] == 5, "different Gemma repetition")
    q_start = q["text"].index('"object_id": "n96"')
    data = dict(q=q, g=g, qStart=q_start, gStart=start, ms=src["t_ms"], image=src["sha256"], photo=photo[1])
    template = TEMPLATE.read_text(encoding="utf8")
    check(template.count("__FRAME_JSON__") == 1 and src["frame_id"] == FRAME, "different example")
    encoded = json.dumps(data, ensure_ascii=True, separators=(",",":")).replace("<", "\\u003c")
    return template.replace("__FRAME_JSON__", encoded).encode("utf8")


def example(frames, calls, pixels):
    row, = [f for f in frames if f["frame"] == FRAME]
    src, = [s for s in td.inputs()[0] if s["frame_id"] == FRAME]
    clip = row["clip"]
    photo = boxes.preview(src) if pixels else boxes.saved_images(td.where("Q",clip)/"compare.html")[src["id"]]
    replies = {}
    for model in MODELS:
        call = calls[row[model+"_attempt"],]
        _, block = ev.block(td.where(model,clip),False)
        rec, = [r for r in block if r["attempt"] == call["attempt"]]
        check(rec["task"] == call["task"] == "R1-"+model+"/"+src["id"]
              and audit.digest(rec["raw"].encode()) == call["response"]
              and rec["request"]["image_sha256"] == row["image"] == src["sha256"], "wrong example")
        if pixels:
            audit.verify_pixels(src, rec["request"], rec["payload"])
        r = details(json.loads(rec["raw"]), int(call["prompt"]), int(call["context"]),
                    rec["request"]["settings"]["max_tokens"], call["attempt"])
        check(all(str(r[k]) == call[k] for k in r if k != "text"), "example changed")
        replies[model] = r
    return page(src, photo, replies)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--through", type=int, choices=range(1,7), required=True)
    ap.add_argument("--pixels", action="store_true")
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    dest = destination(args.through)
    frames = list(gl.read_table(dest/"frames.tsv"))
    calls = unique((x for x in td.rows(dest/"calls.tsv.gz") if x["output"] == "graph"), "attempt")
    check(len(unique(frames,"frame"))*2 == len(calls) == 2*sum(td.CLIPS[k] for k in td.indices(args.through)),
          "incomplete pairs")
    both = table(frames,calls)
    image = example(frames,calls,args.pixels)
    write_or_verify(dest, {"cut-pairs.tsv":tsv(both)},args.write)
    write_or_verify(BASE/"views", {"frame-233.html":image}, args.write)


if __name__ == "__main__":
    main()
