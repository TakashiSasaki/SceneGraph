"""Load the original local models in turn. No prompts, datasets or requests for generation."""
from pathlib import Path
from datetime import datetime,timezone
import sys, subprocess as sp, hashlib, json, socket, time, urllib.request
here=Path(__file__).resolve().parent
root=here.parents[2]
sys.path.insert(0,str(root/'experiments/015'))
from sg_log import lock
run=root/"experiments/016/runs/tum-k2-v1"
def read(path):
    return json.loads(path.read_bytes())
assets=read(run/'manifest.json')['config']['assets']
binary=root/'.local/runtime/b13056/llama-server.exe'
def verify(path,key):
    with path.open("rb") as f:h=hashlib.file_digest(f,'sha256').hexdigest()
    assert h==assets[key],key
    return h
gpu=['nvidia-smi','--query-gpu=name,memory.total,memory.used,memory.free','--format=csv,noheader,nounits']
quiet=sp.CREATE_NO_WINDOW
def state():
    return sp.check_output(gpu,creationflags=quiet,text=True).strip()
def load(name):
    model=name[0]
    orig=read(run/'servers'/name/'start.json')['cmd']
    m=Path(orig[2]); proj=Path(orig[4])
    assert Path(orig[0])==binary and orig[1]=='-m' and orig[3]=='--mmproj'
    assert orig[5:16]==['-ngl','99','--reasoning','off','-c','8192','-np','1','--host','127.0.0.1','--port']
    assert orig[17:]==['--no-webui']
    files={p:verify(p,p.parent.name+'/'+p.name) for p in (m,proj)}
    for p in [binary,*[binary.parent/k for k in ('llama-server-impl.dll','llama.dll','ggml-cuda.dll','mtmd.dll')]]:
        files[p]=verify(p,p.name)
    with socket.socket() as s:
        s.bind(('127.0.0.1',0)); port=s.getsockname()[1]
    cmd=[str(binary),'-m',str(m),'--mmproj',str(proj),*orig[5:16],str(port),'--no-webui','-lv','5']
    log=here/(model+'-load.log')
    report=dict(utc=datetime.now(timezone.utc).isoformat(),source=name,cmd=cmd,sha256={p.name:h for p,h in files.items()},before=state())
    with log.open('wb') as out:
        proc=sp.Popen(cmd,cwd=root,stdin=sp.DEVNULL,stdout=out,stderr=sp.STDOUT,creationflags=quiet)
        try:
            start=time.monotonic()
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            while time.monotonic()-start<60 and proc.poll() is None:
                try:
                    with opener.open(f"http://127.0.0.1:{port}/health",timeout=.8) as response:
                        if json.load(response).get('status')=='ok':break
                except OSError:pass
                time.sleep(.2)
            else:raise RuntimeError(str(log))
            report.update(loaded=state(),load_s=time.monotonic()-start,pid=proc.pid)
            ps="Get-CimInstance -ClassName Win32_PerfFormattedData_GPUPerformanceCounters_GPUProcessMemory | Where-Object { $_.Name -like 'pid_"+str(proc.pid)+"_*' } | Select-Object Name,DedicatedUsage,SharedUsage | ConvertTo-Json -Compress"
            report['process_counters']=json.loads(sp.check_output(['pwsh','-NoProfile','-NonInteractive','-Command',ps],creationflags=quiet,text=True).strip() or 'null')
        finally:
            if proc.poll() is None:proc.terminate()
            proc.wait(timeout=15)
    report['after']=state()
    (here/(model+'-load.json')).write_text(json.dumps(report,indent=2),encoding="utf8")
    print(name,report['loaded'],report['process_counters'],flush=True)
if __name__=='__main__':
    assert (root/'.local/scenegraph-jobs/development-01/pause').exists()
    with lock(root/'.local/scenegraph.gpu.lock'):
        for name in ('Q-82fcb7646628','G-a193c348a9ef'):load(name)
