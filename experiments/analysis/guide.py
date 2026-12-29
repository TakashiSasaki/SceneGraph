"""Navigate published evidence and count work units. No network, models or job runner."""
import argparse
from collections import Counter
import statistics
from audit import CAT, HERE, read, require, table, unique

TUM = CAT.parent / "reproduce/inventory/direct-replies/tum/paired/through-6"


def index(topics, observations, basis):
    routes = unique(topics, "topic")
    evidence = unique(observations, "study")
    questions = unique(basis, "id")
    ownership = Counter(study for t in topics for study in t["studies"].split())
    require(ownership == Counter(evidence.keys()),
            f"unassigned {set(evidence) - ownership.keys()}, duplicate or unknown "
            f"{[s for s, n in ownership.items() if n != 1 or s not in evidence]}")
    for r in topics:
        require(set(r["questions"].split()) <= questions.keys(), "unknown question in " + r["topic"])
    for q in questions.values():
        require("--example " + q["id"] in q["command"], q["id"])
    return routes, evidence, questions


def workload():
    jobs = table("queue")
    require([int(r["number"]) for r in jobs] == list(range(1, len(jobs) + 1)), "queue order")
    # A queue entry can cover many frames and calls, or just prepare or replay evidence.
    print("公開済みの共通実行表。実際の稼働・保留の確認は experiments/PROGRESS.md を参照")
    for series in ("015", "016"):
        subset = [r for r in jobs if r["series"] == series]
        done = [r for r in subset if r["state"] == "完了記録あり"]
        print(series, "完了記録 / 予定", len(done), "/", len(subset),
              "成功工程の合計時間(h)", round(sum(float(r["elapsed_s"]) for r in done) / 3600, 2))
    for job in jobs[471:477]:
        print(job["number"], job["state"], job["command"])
    rows = read(TUM / "calls.tsv.gz")
    groups = ["R0-Q", "R1-Q", "R0-G", "R1-G"]
    require(set(groups) == {r["condition"] for r in rows}, "condition list")
    require(len(set(r["attempt"] for r in rows)) == len(rows), "duplicate TUM attempts")
    frames = Counter((r["clip"], r["frame"]) for r in rows)
    print("TUM", len(frames), "枚。モデル呼び出しの時間。再判定と起動は含まない")
    for group in ["all"] + groups:
        batch = [r for r in rows if group == "all" or r["condition"] == group]
        if group != "all":
            require(Counter((r["clip"], r["frame"]) for r in batch) == Counter(frames.keys()), group)
        values = [int(r["call_us"]) / 1e6 for r in batch]
        cut = [v for r, v in zip(batch, values) if r["outcome"] == "truncated"]
        other = [v for r, v in zip(batch, values) if r["outcome"] != "truncated"]
        print(group, len(batch), "件", round(sum(values) / 3600, 3), "時間",
              "打ち切り", len(cut), "件", round(sum(cut) / 3600, 3), "時間",
              f"({sum(cut)/sum(values):.2%})", "中央値秒 全体 / 打ち切り / その他",
              *(round(statistics.median(v), 2) if v else "-" for v in (values, cut, other)))
    eligible = [r for r in read(TUM / "eligibility.tsv") if r["clip"] == "all"]
    require(len(eligible) == 8 and all(int(r["frames"]) == len(frames) for r in eligible),
            "mismatched cohort")
    total = sum(int(r["frames"]) for r in eligible)
    ready = {r["condition"]: int(r["eligible"]) for r in eligible}
    require(len(ready) == 8, "duplicate conditions")
    print("再判定の対象", total, "送信可能", sum(ready.values()),
          "前提を満たさない", total - sum(ready.values()))
    print("方式別に送信可能な件数", ready)


def main():
    topics, studies, basis = index(read(HERE / "topics.tsv"), table("observations"), table("basis"))
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--topic", choices=topics)
    group.add_argument("--study")
    group.add_argument("--workload", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.workload:
        workload()
        return
    print(len(topics), "テーマ", len(studies), "項目", len(basis), "問")
    if args.check:
        return
    if args.study:
        if args.study not in studies:
            parser.error("unknown study " + args.study)
        ids = [args.study]
    elif args.topic:
        t = topics[args.topic]
        print(t["title"], t["goal"])
        for q in t["questions"].split():
            print(basis[q]["command"], basis[q]["question"])
        ids = t["studies"].split()
    else:
        for name, t in topics.items():
            print(name, len(t["studies"].split()), t["title"], t["goal"])
        return
    for sid in ids:
        r = studies[sid]
        print(r["series"], sid, r["name"], f"{r['path']}#L{r['first']}-L{r['last']}")
        if args.study:
            print(r["finding"], r["url"], "関連する問い", r["questions"], sep="\n")


if __name__ == "__main__":
    main()
