"""Offline scoring of the frozen direction-v1. F and P artifacts aren't indexed by core Snapshot."""
import role_probe as rp
from sg_log import sha,read,write,stream_rows,digest
from pathlib import Path


def replay():
    folder=rp.HERE/"diagnostics/direction/direction-v1"
    s=rp.baseline()
    snap=rp.controls.ec.Snapshot(folder)
    if snap.config!=rp.config(s) or len(snap.tasks)!=480 or snap.fp!=digest(snap.config):
        raise ValueError("unexpected inputs")
    if any(t["state"]!="finished" for t in snap.tasks.values()):
        raise ValueError("pending trials")
    for a in stream_rows(folder/"artifacts.jsonl"):
        path=(folder/a["path"]).resolve()
        if (not path.is_relative_to(folder.resolve()) or sha(path)!=a["sha256"]
                or path.stat().st_size!=a["size"] or a["task_id"] not in snap.tasks):
            raise ValueError("invalid artifact")
        snap.artifacts[a["artifact_id"]]=a
    for tid in snap.tasks:
        snap.load(tid,request=True)
        snap.load(tid)
    output=dict(parent=s.fp,trial=snap.fp,diagnostic_only=True,conditions={},
                replay=sha(Path(__file__)),artifacts=len(snap.artifacts))
    for m in "QG":
        for stage in "FP":
            key=m+"-"+stage
            rows={mode:rp.rows_for(s if mode=="original" else snap,mode,m,stage) for mode in rp.MODES}
            comp={a+"->"+b:rp.delta(rows[a],rows[b]) for a,b in
                   [("original","swap"),("roles","swap_roles"),("original","roles"),("swap","swap_roles")]}
            counts={mode:rp.summary(rs) for mode,rs in rows.items()}
            output["conditions"][key]=dict(summary=counts,changes=comp,rows=rows)
            for name,r in counts.items():
                print(key,name,*(r["overall"][k] for k in ["hits","reverse","first","edges"]),
                      r["subject_first"]["hits"],r["subject_second"]["hits"],flush=True)
    dest=rp.HERE/"measurements"/(folder.name+".json")
    if not dest.exists():
        write(dest,output)
    if read(dest)!=output:
        raise ValueError("changed report")


if __name__=="__main__":
    replay()
