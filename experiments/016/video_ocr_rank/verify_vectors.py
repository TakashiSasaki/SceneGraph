"""Additional CPU check against the original probe-v1 encoder on one chunk per clip."""
from pathlib import Path
from tempfile import TemporaryDirectory

from order import STORE,HERE,DOCS,INDEX,OCR,np,p,images,digest,packed,require,confirm_or_write,collect
from encode_docs import chunks,read_part,source


def check():
    frames,_ = images(INDEX)
    collect(frames)
    p.check_weights()
    import torch
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    torch.manual_seed(p.SEED)
    require(torch.get_num_threads()==2 and torch.get_num_interop_threads()==1,"unexpected CPU settings")
    sets,expected = {},{}
    for name,batch in chunks(frames):
        if not name.endswith("-0"):
            continue
        records,sha = source(name,batch)
        vec,meta = read_part(name,records,sha)
        sets[name] = ["passage: "+r["passage"] for r in records if r["passage"]]
        expected[name] = (vec,meta["counts"])
    require(len(sets)==11,"missing first chunk")
    with TemporaryDirectory(dir=STORE) as work:
        vectors,counts = p.encode(Path(work),p.E5,sets,{},dict())
        result = {}
        for name,(vec,info) in expected.items():
            delta = float(np.max(np.abs(vec-vectors[name]))) if len(vec) else 0.
            require(counts[name]==info and delta<=1e-6,"encoder or tokenizer mismatch")
            result[name] = dict(nonempty=len(vec),max_abs_delta=delta,byte_equal=vec.tobytes()==vectors[name].tobytes())
    output = dict(chunks=result,source=digest(DOCS/"complete.json"),original=digest(p.HERE/"rank.py"),
                  check=digest(Path(__file__)),device="cpu",threads=torch.get_num_threads(),
                  count=sum(v["nonempty"] for v in result.values()),max_error=max(v["max_abs_delta"] for v in result.values()))
    dest = HERE/"reports"/"v1"
    require(dest.resolve()==dest,"unexpected verification directory")
    dest.mkdir(parents=True,exist_ok=True)
    confirm_or_write(dest/"encoder_check.json",packed(output),False)
    print("Original encoder check",output["count"],output["max_error"])


if __name__=="__main__":
    check()
