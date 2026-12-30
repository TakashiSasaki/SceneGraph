"""Summarize real 018 DINO devices, overlapping intervals and transfer volumes from verified evidence."""
from collections import defaultdict
from datetime import datetime
import argparse
import csv
import io
from capture import RECORDS,HERE,read,require

def summarize(path):
    r=read(path/"result.json")
    s=read(path/"submission.json")
    x=r["outputs"]
    groups=defaultdict(float)
    loads=defaultdict(int)
    for j in x["parts"]:
        prefix=path/f"job-{j['number']:04d}.json"
        entry=read(prefix)
        groups[j["gpu"]]+=j["run_s"]
        loads[j["gpu"]]+=entry["model_loads"]
    wall=r["elapsed_s"]
    n=x["counts"]["frames"]
    total=sum(groups.values())
    require(total<=len(groups)*wall+1 and all(t<=wall+1 for t in groups.values()),"clock mismatch")
    delay=(datetime.fromisoformat(r["started_utc"])-datetime.fromisoformat(s["accepted"])).total_seconds()
    return dict(run=path.name,dataset=s["spec"].get("dataset","tum"),parts="+".join(s["spec"]["parts"]),
                requested=r["machine_shape"],observed="+".join(r["device"]),
                loads=sum(loads.values()),frames=n,queries=x["counts"]["queries"],failures=x["counts"]["failed"],
                graphs=x["counts"]["records"],start_utc=r["started_utc"],end_utc=r["finished_utc"],
                receipt_to_start_s=round(delay,3),script_s=round(wall,3),setup_in_task_s=round(x["prepare_s"],3),
                lane_sum_s=round(total,3),longest_lane_s=round(max(groups.values()),3),
                verify_sum_s=round(sum(j["verify_s"] for j in x["parts"]),3),
                lane_s_per_frame=round(total/n,5),wall_s_per_frame=round(wall/n,5),
                frames_per_wall_hour=round(n*3600/wall,2),
                fraction_in_run=round(total/(len(groups)*wall),6),
                bytes=sum(j["archive"]["bytes"] for j in x["parts"]))

def table(write=False):
    data=[]
    for p in RECORDS.glob("sg018-*"):
        if (p/"result.json").is_file() and "dino-" in read(p/"submission.json")["spec"]["stage"] and read(p/"result.json")["success"]:
            data.append(summarize(p))
    if not data:return
    output=io.StringIO()
    w=csv.DictWriter(output,fieldnames=data[0].keys(),delimiter="\t",lineterminator="\n")
    w.writeheader()
    w.writerows(sorted(data,key=lambda d:d["start_utc"]))
    path=HERE/"throughput.tsv"
    if write:path.write_bytes(output.getvalue().encode())
    require(path.read_bytes()==output.getvalue().encode(),"stale throughput.tsv")
    return data

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write",action="store_true")
    for row in table(p.parse_args().write) or []:print(row["run"],row["frames"],row["wall_s_per_frame"],row["loads"])
