"""Score all originally registered static and nested cases from public Git objects."""
PATTERNS = [
    "/reproduce/check.py","/reproduce/graphs/",
    "/experiments/003/config.json","/experiments/014/preflight.json",
    "/experiments/015/*.py","/experiments/015/conditions.tsv",
    "/experiments/015/dataset/*.jsonl","/experiments/015/dataset/evaluation/*annotations.jsonl",
    "/experiments/015/measurements/dev40-v1.json","/experiments/015/measurements/test-v1.json",
    "/experiments/016/*.py","/experiments/016/still_storage/*.py",
    "/experiments/016/local_compare/records.py",
    "/experiments/016/render3d_eval/*.py","/experiments/016/scope_grid/registration/units.tsv",
    "/experiments/016/scope_grid/reports/*/receipt.json",
    "/experiments/016/scope_grid/reports/*/results.jsonl.gz",
]


def task(root, target, report):
    report["device"]="cpu"
    sys.path.insert(0,str(root/"reproduce"))
    import check as scoring
    out = report["outputs"]
    for run_name,n in [("dev40-v1",1440),("test-v1",2160)]:
        start = time.perf_counter()
        scores = scoring.still(run_name)
        require(len(scores) == n, "unexpected number of static records")
        rows = [dict(condition=k[0],image=k[1],**v) for k,v in sorted(scores.items())]
        name=run_name+".json"
        out[run_name]=dict(matched=len(scores),source_sha256=file_hash(scoring.predictions(run_name)),
                           file=name,sha256=save(target/name,rows),seconds=time.perf_counter()-start)
    start = time.perf_counter()
    totals = scoring.nested()
    require(totals["n"]==432 and totals["ok"]==44 and totals["hits"]==0, "nested totals")
    out["nested"]=dict(counts=dict(totals),seconds=time.perf_counter()-start)
    out["matched"]=1440+2160+totals["n"]
