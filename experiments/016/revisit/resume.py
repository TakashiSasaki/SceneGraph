"""Restart the frozen CPU render in batches with the host's normal Blender environment."""
import subprocess
from pathlib import Path
from render import (verify_plan, FOLDER, DESIGN, ROOT, SOURCE, BLENDER, one, run, save, read,
                    digest, packed, utc, sha, lock, require)


def remaining(todo):
    save(FOLDER/"plan.json", read(DESIGN))
    pending = []
    for meta, spec in todo:
        key = meta["id"]
        if meta["visit"] == "baseline" or (FOLDER/(key+".receipt.json")).exists():
            one(meta, spec, False)
            continue
        path = FOLDER/(key+".json")
        save(path, spec)
        require(digest(read(path)) == digest(spec), "wrong input "+key)
        if any(path.with_suffix(ext).exists() for ext in (".png", ".exr", ".mask.png")):
            # Validate a finished pair from an interrupted batch. Never clobber partial files.
            require(all(path.with_suffix(ext).exists() for ext in (".png", ".exr")),
                    "incomplete render, inspect before rerunning "+key)
            one(meta, spec, True)
        else:
            pending.append((meta, spec))
    return pending


def resume(todo):
    pending = remaining(todo)
    n = len(todo) - len(pending)
    print("verified", n, "to render", len(pending), utc(), flush=True)
    with (FOLDER/"render.log").open("ab") as log:
        for j in range(0, len(pending), 12):
            batch = pending[j:j+12]
            keys = [m["id"] for m,s in batch]
            command = [str(BLENDER), "--background", "--factory-startup", "--disable-autoexec",
                       "--python-exit-code", "2", "--python", str(SOURCE/"draw.py"), "--"]
            command.extend(str(FOLDER/(key+".json")) for key in keys)
            log.write(packed(dict(utc=utc(), ids=keys, resume=sha(Path(__file__)),
                                  environment="inherited", design=sha(DESIGN)))+b"\n")
            log.flush()
            process = subprocess.Popen(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                                       creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            status = process.wait()
            log.write(packed(dict(utc=utc(), pid=process.pid, status=status, ids=keys))+b"\n")
            log.flush()
            require(status == 0, "Blender exited "+str(status)+" on "+keys[0])
            for m,s in batch:
                one(m,s,True)
                n += 1
            print(n, "/160", keys[-1], utc(), flush=True)
    require(not remaining(todo), "unfinished images")
    run(todo, True)


if __name__ == "__main__":
    FOLDER.mkdir(parents=True, exist_ok=True)
    with lock(FOLDER/"writer.lock"):
        resume(verify_plan())
