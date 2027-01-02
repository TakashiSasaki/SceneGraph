"""Check an independent L4 replay against the published T4 under the same 144 requests."""
import argparse
import gzip
import json
from pathlib import Path

import compare as c

REFERENCE = "sg022-fixed-20270101-a3"


def load_run(folder, gpu, pc):
    files = {name: (folder / name).read_bytes() for name in c.FILES}
    report = json.loads(files["result.json"])
    rid = report["run_id"]
    c.check((gpu == "T4" and rid == REFERENCE) or (gpu == "L4" and rid != REFERENCE),
            "expected distinct T4 reference and L4 replay IDs")
    _, plan = c.build(rid, gpu)
    serial, direct, _, _ = c.measurements(rid, plan, pc, files)
    driver = report["driver"].strip().splitlines()
    c.check(len(driver) == 2 and driver[1].split(",")[0].strip() == report["device"][0]
            and ("GPU " + "\n".join(driver)) in files["worker.log"].decode().replace("\r\n", "\n"),
            "GPU driver log mismatch")
    out = report["outputs"]
    setup = dict(run=rid, gpu=gpu, device=report["device"][0], driver=driver[1].split(",")[1].strip(),
                 torch=report["versions"]["torch"], cuda=report["cuda"], cpu=report["cpu"],
                 worker_s=report["elapsed_s"], download_s=out["download_s"],
                 verification_s=out["model_verification_s"], request_prep_s=out["request_preparation_s"],
                 startup_s=sum(x["startup"]["seconds"] for x in out["servers"]), warmup_s=out["timing"]["warmup"])
    return setup, [r for r in serial if r["mode"] == "serial"] + direct


def paired(t4, l4):
    rows = []
    for a, b in zip(t4, l4, strict=True):
        c.check(all(a[k] == b[k] for k in ("model", "attempt", "payload", "mode", "task", "image")),
                "different requests")
        x, y = a["colab"], b["colab"]
        rows.append(dict(mode=a["mode"], model=a["model"], image=a["image"], attempt=a["attempt"],
                         payload=a["payload"], t4=x, l4=y, same_text=x["text"] == y["text"],
                         same_counts=(x["prompt"], x["generated"]) == (y["prompt"], y["generated"]),
                         t4_outcome=a.get("outcome", "ok"), l4_outcome=b.get("outcome", "ok")))
    c.check(len(rows) == len({r["attempt"] for r in rows}) == 144, "expected 144 distinct requests")
    return rows


def summarize(rows):
    results = []
    for mode, n in (("serial", 64), ("direct", 8)):
        for model in ("Q", "G", "QG"):
            sample = [r for r in rows if r["mode"] == mode and r["model"] in model]
            c.check(len(sample) == n * len(model) and len({r["image"] for r in sample}) == 8,
                    "incomplete request set")
            matched = [r for r in sample if r["same_text"] and r["same_counts"]]
            for name, data in (("all", sample), ("same_counts_and_text", matched)):
                if not data:
                    continue
                a, b = (c.total([r[key] for r in data]) for key in ("t4", "l4"))
                row = dict(task=mode, model=model, subset=name, n=len(data),
                           same_text=sum(r["same_text"] for r in data),
                           same_counts=sum(r["same_counts"] for r in data),
                           l4_faster=sum(r["t4"]["http_s"] > r["l4"]["http_s"] for r in data),
                           l4_speed_ratio=a["http_s"] / b["http_s"])
                for gpu, stats in (("t4", a), ("l4", b)):
                    row[gpu + "_ok"] = sum(r[gpu + "_outcome"] == "ok" for r in data)
                    row.update({gpu + "_" + k: v for k, v in stats.items() if k != "n"})
                results.append(row)
    return results


def compare(folder):
    pc = json.loads(gzip.decompress(c.PC.read_bytes()))
    c.compare_pc(pc)
    c.audit(REFERENCE, pc)
    t_info, t_rows = load_run(c.HERE / "records" / REFERENCE, "T4", pc)
    l_info, l_rows = load_run(folder, "L4", pc)
    return [t_info, l_info], summarize(paired(t_rows, l_rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("l4_folder", type=Path, help="six files recovered from the L4 worker")
    args = parser.parse_args()
    setup, times = compare(args.l4_folder)
    print("L4 independent replay. Transfer and allocation not verified.")
    print(c.tsv(setup).decode())
    print(c.tsv(times).decode(), end="")
