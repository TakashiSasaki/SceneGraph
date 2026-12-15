"""Replay the two exploratory fusion examples after scoring. Never feeds back into ranking."""
from hashlib import sha256
from assess import DETAIL,REPORT,RANKS,OCR,p,load,require,digest,confirm_or_write,packed

EXAMPLES = (("ip16be890579","image_literal_ja"),("ip8acb70200e","fusion_en"))


def check():
    report = load(REPORT/"receipt.json")
    require(report["outputs"]["evidence.jsonl"]==digest(DETAIL/"evidence.jsonl") and
            report["receipt"]==digest(RANKS/"complete.json") and
            load(RANKS/"complete.json")["files"]["ledger.jsonl"]==digest(RANKS/"ledger.jsonl") and
            report["rank"]["queries_sha256"]==digest(p.QUESTIONS) and
            report["rank"]["english_sha256"]==digest(p.HERE/"english.jsonl"),"modified evidence")
    prompts = {q["query_id"]:q for q in p.prompts(p.rows(p.QUESTIONS),p.rows(p.HERE/"english.jsonl"))
               if q["form"]=="text"}
    ledger = p.rows(RANKS/"ledger.jsonl")
    evidence = {(r["query_id"],r["method"]):r for r in p.rows(DETAIL/"evidence.jsonl")
                if r["form"]=="text" and (r["query_id"],r["method"]) in EXAMPLES}
    output = []
    for qid,method in EXAMPLES:
        row = evidence[qid,method]
        lang = method[-2:]
        idx = row["top"]["0"][row["rank"]-1]
        hit = next(f for f in row["frame_evidence"] if f["index"]==idx)
        entry = ledger[idx]
        require(entry["index"]==idx and entry["key"]==hit["key"] and hit["clip"]==row["clip"] and
                abs(hit["time"]-row["target"])<=1000 and digest(OCR/entry["chunk"])==entry["ocr_sha256"],
                "different frame")
        r = load(OCR/entry["chunk"])[entry["row"]]
        require(r["key"]==hit["key"] and sha256(r["passage"].encode()).hexdigest()==entry["passage_sha256"],
                "different OCR")
        q = prompts[qid][lang]
        literal = hit["by_method"]["literal_"+lang]
        require(p.literal(q,r["passage"])==(literal[1] if literal else 0.),"text overlap differs")
        shared = sorted(p.lexical_units(q)&p.lexical_units(r["passage"]))
        output.append(dict(query_id=qid,method=method,clip=row["clip"],reference_ms=row["target"],
                     t_ms=hit["time"],index=idx,order=row["rank"],chunk=entry["chunk"],row=entry["row"],
                     ranking_sources=hit["by_method"],shared_bigrams=shared))
    confirm_or_write(REPORT/"examples.json",packed(output),False)
    print("Verified",len(output),"post-hoc examples")


if __name__=="__main__":
    check()
