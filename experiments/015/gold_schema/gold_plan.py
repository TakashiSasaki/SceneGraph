"""Paired development diagnosis with fixed labels and boxes. No answer enters the HTTP body."""
from collections import Counter, defaultdict
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
PAIR = EXP/"pair_schema"
sys.path.insert(0, str(PAIR))
import pair_wire as wire
import schema_scores as scoring
from pair_wire import (require, packed, read, digest, sha, lines, write, ec, first,
                       load_evidence, classify, vision, ROOT, SOURCE_KEYS, TARGET_KEYS)
import run_controls as controls
from run_core import select
from sg_log import stream_rows
from PIL import Image
from io import BytesIO

TRIAL = "gold-schema-v1"
SOURCE = controls.destination("gold-dev40-v1", "gold")
DIRECTION = EXP/"diagnostics/direction/direction-v1"
DEST = HERE/".local/runs"/TRIAL
EXPERIMENT = "015-locked-pair-schema"
ARMS = ("repeat", "subject_first")
KEYS = {"original": SOURCE_KEYS, "repeat": SOURCE_KEYS, "subject_first": TARGET_KEYS}
SPLITS = ("dev8", "remaining32")


def prepare(spec, data, arm):
    require(arm in ARMS and spec["settings"]["cache_prompt"] is False, "unknown arm or cache enabled")
    before, after, info = wire.prepare(spec, data)
    if arm == "repeat":
        after = before
        info = dict(info, wire_sha256=digest(before), after=info["before"], changed_path=None)
    require(info["after"]["fields"]["edges"] == KEYS[arm], "incorrect edge order")
    return before, after, info


def send(server, folder, job):
    """Reuse the changed-key transport. Inspect even the unchanged arm on both sides of requests."""
    req, data, arm = job["req"], job["unit"]["data"], job["ticket"]["arm"]
    spec = job["spec"]
    before, after, info = prepare(spec, data, arm)
    require(req == dict(spec, transport=info) and info == job["ticket"]["transport"]
            and server.m == spec["model"], "different transport plan")
    if arm == "subject_first":
        return wire.send(server, folder, req, data)
    write(folder/"crop.jpg", data)
    old = server.client.post
    receipts = []
    def post(url, **opts):
        require(not receipts and opts["data"] == before == after, "repeat changed canonical request")
        write(folder/"wire.bin", before)
        response = old(url, **opts)
        require(response.request.body == before, "HTTP client changed repeat")
        receipts.append(dict(info, prepared_body_sha256=digest(response.request.body)))
        write(folder/"wire.json", receipts[0])
        return response
    server.client.post = post
    try:
        result = server.call(folder, spec, data, "P")
    finally:
        server.client.post = old
    require(len(receipts) == 1 and result["payload_sha256"] == digest(before), "repeat not confirmed")
    return dict(result, transport=receipts[0])


def source():
    s = controls.checked_snapshot(SOURCE)
    load_evidence(s)
    expected, _ = controls.prepare("gold", "dev40")
    report = read(SOURCE/"report.json")
    require(s.config == dict(expected, weights=s.config["weights"])
            and s.run_id == report["run_id"] == SOURCE.name and report["config_sha256"] == s.fp
            and report["event_seq"] == s.seq and len(s.tasks) == report["scheduled_requests"] == 160
            and report["phase"] == "dev40" and report["diagnostic_only"]
            and not report["training"] and not report["normal_condition"], "wrong locked diagnostic")
    for name, value in s.config["code"].items():
        require(sha(SOURCE/"recipe"/name) == value, "recipe changed "+name)
    targets, checksum = ec.targets(s)
    gt = {x["id"]:x for x in targets}
    sources = {x["id"]:x for x in s.config["sources"]}
    old = {r["id"]:r["sha256"] for r in select("dev8")}
    require(checksum == s.config["annotation_sha256"] and set(gt) == set(sources) and len(gt) == 40
            and len(old) == 8 and all(sources[k]["sha256"] == v for k,v in old.items()), "dev cohorts")
    plan = []
    for m in "QG":
        for tid, code, stage, ident, spec, data, meta in controls.requests(s.config, {}, m):
            if stage != "P":
                continue
            ref = sources[ident]
            ann = gt[ident]
            where = "dev8" if ident in old else "remaining32"
            detection = ec.detect(ann, ref["nodes"])
            require(detection["both"] and all(len(detection[k]["matches"]) == 1
                    for k in ("subject", "object")), "non-unique orientation")
            orientations = [(detection["subject"]["matches"][0], detection["object"]["matches"][0])]
            unit = dict(id=m+"/"+ident, data=data, gt=ann, detection=detection,
                        orientations=orientations, conditions=[code])
            proof, answer = first(s, tid, spec, data, meta)
            require(proof["attempts"] == 1 and proof["first_status"] == "ok" and
                    proof["producer"] == tid and spec["source_scope"] == ["locked-dev-only", ident]
                    and meta["original_sha256"] == ref["sha256"], "wrong first response")
            saved, = (x for x in report["first"]["rows"][code] if x["id"] == ident)
            scored = classify(unit, spec, meta, answer)
            require(controls.gold_row(s, ann, ref, code, True) == saved
                    and all(scored[k] == saved[k] for k in ("hit", "reverse", "edges", "normal_empty"))
                    and scored["accept_riding_hit"] == saved["accept_riding"]
                    and scored["first_role"] in ("A", "B"), "original scoring drift")
            original = dict(proof, **scored, case=unit["id"], split=where, mode="original", arm="original",
                            conditions=[code], started=s.starts[proof["attempt"]]["utc"], server=answer["server"])
            plan.append(dict(unit=unit, spec=spec, model=m, base=original, meta=meta,
                             raw_path=SOURCE/proof["raw_file"]))
    require(len(plan) == len({j["base"]["case"] for j in plan}) == 80, "incomplete originals")
    return s, plan


def schedule(plan):
    """Balance AB/BA exactly within model x cohort x annotation group. Sort blocks independently."""
    layers = defaultdict(list)
    for j in plan:
        r = j["base"]
        key = (r["model"], r["split"], r["group"])
        rank = digest([TRIAL, "order", *key, r["ident"]])
        layers[key].append((rank, j))
    blocks = []
    for key, entries in sorted(layers.items()):
        require(len(entries) % 2 == 0 and len({h for h,_ in entries}) == len(entries), "unbalanced cell")
        for i,(rank,j) in enumerate(sorted(entries)):
            block = digest([TRIAL, "block", j["model"], j["base"]["ident"]])
            blocks.append((j["model"] == "G", block, rank, i, j))
    require(len({b[1] for b in blocks}) == len(plan), "duplicate block")
    work = []
    for _, block, rank, i, j in sorted(blocks):
        r = j["base"]
        arms = ARMS if i%2 == 0 else ARMS[::-1]
        for pos, arm in enumerate(arms, 1):
            spec, data = j["spec"], j["unit"]["data"]
            before, after, info = prepare(spec, data, arm)
            require(digest(before) == r["wire_sha256"] and (before == after) == (arm == "repeat"),
                    "original HTTP body mismatch")
            code = "LOCKED-P-"+r["model"]+"-"+arm
            ticket = dict(task_id=code+"/"+r["ident"], condition=code, ident=r["ident"],
                          model=r["model"], split=r["split"], group=r["group"], case=r["case"],
                          arm=arm, first_arm=arms[0], slot=pos, ordinal=len(work)+1, block_hash=block,
                          rank_hash=rank, rank_within_cell=i, transport=info,
                          spec_sha256=digest(spec), prompt_sha256=digest(spec["prompt"].encode()),
                          meta_sha256=digest(j["meta"]), image_sha256=j["meta"]["original_sha256"],
                          crop_sha256=digest(data), candidates_sha256=digest(r["candidates"]),
                          reference={k:r[k] for k in ("run","task","attempt","artifact","raw_sha256",
                                                       "raw_file","request_sha256","wire_sha256")})
            work.append(dict(j, ticket=ticket, req=dict(spec, transport=info)))
    return work


def duplicate_audit(plan, tickets):
    """Search exact identities, separating actual endpoint (Q/G) from the model='local' body."""
    predicted = list(stream_rows(PAIR/"preflight/requests.jsonl"))
    require(len(predicted) == 92 and sha(PAIR/"preflight/requests.jsonl") ==
            read(PAIR/"preflight/config.json")["requests_sha256"], "predicted plan changed")
    previous = ec.Snapshot(DIRECTION)
    load_evidence(previous)
    require(previous.config["parent"] == read(SOURCE/"manifest.json")["config_sha256"],
            "unrelated role diagnostic")
    altered = []
    for tid, task in previous.tasks.items():
        if task["stage"] == "P":
            spec = previous.load(tid, request=True)
            prior = previous.result(tid, True)
            require(prior and task["state"] == "finished" and not task["cacheable"], "prior role probe")
            altered.append((spec["model"], prior["payload_sha256"]))
    require(len(altered) == 240, "role diagnostic size")
    new = {(t["model"],t["transport"]["wire_sha256"]) for t in tickets}
    original = {(j["model"],j["base"]["wire_sha256"]) for j in plan}
    expected = {(t["model"], t["transport"]["wire_sha256"]) for t in tickets if t["arm"] == "repeat"}
    require(new & original == expected and len(expected) == 80 and len(new) == 160,
            "unexpected within-model request repetition")
    by_image = {j["base"]["ident"]:j for j in plan if j["model"] == "Q"}
    paths = {r["id"]:ROOT/r["path"] for r in select("dev40")}
    originals, crops = defaultdict(list), defaultdict(list)
    for k, j in by_image.items():
        for data, bank in ((paths[k].read_bytes(), originals), (j["unit"]["data"], crops)):
            with Image.open(BytesIO(data)) as im:
                bank[digest([im.size, digest(im.convert("RGB").tobytes())])].append(k)
    predicted_wire = {(t["model"], t["transport"][k]) for t in predicted
                      for k in ("canonical_sha256", "wire_sha256")}
    image_ids = set(by_image)
    overlap = {t["crop_sha256"] for t in tickets} & {t["crop_sha256"] for t in predicted}
    return dict(images=len(image_ids), image_hashes=len({t["image_sha256"] for t in tickets}),
                crop_hashes=len({t["crop_sha256"] for t in tickets}),
                image_rgb_duplicates=[x for x in originals.values() if len(x)>1],
                crop_rgb_duplicates=[x for x in crops.values() if len(x)>1],
                unique_model_wire=len(new), unique_wire_ignoring_model=len({h for _,h in new}),
                unique_model_canonical=len(original), intentional_original_repeats=len(new & original),
                direction_P_checked=len(altered), direction_P_overlap=len(new & set(altered)),
                pair_schema_images=sorted(image_ids & {t["ident"] for t in predicted}),
                pair_schema_crop_overlap=len(overlap),
                pair_schema_shared_crops=sorted({t["ident"] for t in predicted if t["crop_sha256"] in overlap}),
                pair_schema_checked=len(predicted_wire), pair_schema_overlap=len(new & predicted_wire))


def protocol():
    s, plan = source()
    work = schedule(plan)
    tickets = [j["ticket"] for j in work]
    require(len(tickets) == len({t["task_id"] for t in tickets}) == 160, "missing trial")
    audit = duplicate_audit(plan, tickets)
    files = [HERE/n for n in ("gold_plan.py","gold_probe.py","gold_scores.py")]
    files.extend(PAIR/n for n in ("pair_wire.py","schema_scores.py"))
    files.extend(EXP/n for n in (*controls.FILES, "pair_roles/baseline.py", "pair_roles/pair_report.py",
                                 "pair_roles/probe.py", "role_probe.py", "isolation/replay.py"))
    files.extend(wire.SIXTEEN/n for n in ("schema_order.py","schema_order/order_transport.py",
                                           "schema_order/order_probe.py"))
    cfg = dict(run=TRIAL, source=s.run_id, phase="dev40", source_sha256=s.fp,
               source_report_sha256=sha(SOURCE/"report.json"), source_ledger_sha256=sha(SOURCE/"attempts.jsonl"),
               scope="post-hoc diagnostic, locked labels and boxes", training=False, independent=False,
               normal_condition=False, cacheable=False, first_attempt_only=True, keys=KEYS, arms=list(ARMS),
               weights=s.config["weights"], settings=s.config["settings"], planned=len(work),
               requests_sha256=digest(lines(tickets)), duplicates=audit,
               strata=Counter("/".join(t[k] for k in ("model","split","group","first_arm"))
                              for t in tickets if t["slot"] == 1),
               code={f.relative_to(ROOT).as_posix():sha(f) for f in files})
    require(len(cfg["strata"]) == 32 and all(n == (1 if "/dev8/" in k else 4)
            for k,n in cfg["strata"].items()), "unbalanced treatment order")
    return cfg, work
