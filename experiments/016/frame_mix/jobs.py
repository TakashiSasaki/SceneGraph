"""Print pending study specifications without editing the dispatch plan."""
from schedule import read_rows, HERE, EXP, naming, split, require
from collections import Counter


def extra(name,include_r3=True):
    parent = f"{name}-k2-v1"
    run = f"{name}-k2-local-v1"
    suffix = "" if include_r3 else " --families R4"
    yield f"016/local_compare/run.py prepare {parent} {run}"+suffix
    yield f"016/local_compare/run.py execute {run} Q G"
    yield f"016/local_compare/run.py report {run} --out experiments/016/measurements/{run}.json"
    if include_r3:
        yield f"016/k2_rank/run_rank.py build {name}-local-all-v1 --source {parent} --local {run} --conditions R3-Q R3-G R4-Q R4-G --require-full"
        yield f"016/k2_rank/run_rank.py replay {name}-local-all-v1 --original"


def phases():
    detector = ["016/frame_dino/schedule_dino.py","016/frame_mix/schedule.py"]
    joint = []
    refinement = []
    for name in ("box","tum","ego"):
        refinement.extend(extra(name,name!="box"))
    d = read_rows(EXP/"frame_dino/plan/runs.tsv")
    m = read_rows(HERE/"plan/blocks.tsv")
    require(len(d)==56 and len(m)==112,"invalid studies")
    for phase in ("k2","shuffle","equal","rest"):
        for row in d:
            if row["part"]!=phase:
                continue
            arg = " ".join(row[key] for key in ("dataset","clip","part"))
            if row["action"]=="run":
                detector.append("016/frame_dino/run_dino.py run "+arg)
            detector.append("016/frame_dino/run_dino.py verify "+arg)
            if phase=="rest":
                for suffix in (" --save",""):
                    detector.append("016/frame_mix/lookup.py "+arg.rsplit(" ",1)[0]+" D"+suffix)
        for row in m:
            if row["part"]!=phase or phase=="k2":
                continue
            arg = " ".join(row[key] for key in ("dataset","clip","part","model"))
            for step in ("run","verify"):
                joint.append(f"016/frame_mix/run_mix.py {step} "+arg)
            if phase=="rest":
                for suffix in (" --save",""):
                    joint.append("016/frame_mix/lookup.py "+arg.replace(" rest "," ")+suffix)
    full = detector+refinement+joint
    require(len(full)==len(set(full))==363,"job count")
    return dict(detector=detector,refinement=refinement,joint=joint)


if __name__=="__main__":
    for key,commands in phases().items():
        print("# frame_mix",key,len(commands))
        print(*commands,sep="\n")
