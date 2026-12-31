"""Add Colab preflight and obtain public, pinned files without a user token."""
import os
import shutil
import subprocess
import urllib.error

def resources(report, dev):
    info = report["resources"] = dict(host_bytes=os.sysconf('SC_PAGE_SIZE')*os.sysconf('SC_PHYS_PAGES'),
                                      cpus=os.cpu_count(), free_bytes=shutil.disk_usage('/content').free)
    stats = dev.memory_stats() or {}
    info['device_limit'] = stats.get('bytes_limit')
    if dev.platform == 'gpu':
        info['nvidia_smi'] = subprocess.check_output(
            ['nvidia-smi','--query-gpu=name,memory.total,driver_version','--format=csv,noheader'],
            text=True).strip().splitlines()
    event('resources', **info)
    assert info['free_bytes'] > 19_000_000_000
    if not report['packages']['tokenizers']:
        subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '--disable-pip-version-check',
                        'tokenizers==0.23.3'], timeout=90, check=True)
        report['packages']['tokenizers'] = im.version('tokenizers')
    assert report['packages']['tokenizers']


def download(report, name, size):
    target = Path('/content/sg020-input') / name
    target.parent.mkdir(exist_ok=True)
    url = 'https://huggingface.co/' + SPEC['model'] + '/resolve/' + SPEC['model_rev'] + '/' + name
    start = time.perf_counter()
    info = dict(name=name,size=size,attempts=0,failures=[])
    report.setdefault('downloads',[]).append(info)
    for i in range(3):
        if target.exists() and target.stat().st_size == size:
            info["reused"] = True
            break
        offset = target.stat().st_size if target.exists() else 0
        assert 0 <= offset < size
        req = urllib.request.Request(url, headers={'Accept-Encoding':'identity',
                    'User-Agent':'SceneGraph-020', **({'Range':f'bytes={offset}-'} if offset else {})})
        info['attempts'] += 1
        try:
            with urllib.request.urlopen(req, timeout=75) as r:
                assert r.url.startswith('https://')
                if offset and r.status == 200:
                    offset = 0
                assert (not offset and r.status == 200) or (r.status == 206 and
                        r.headers.get('Content-Range') == f'bytes {offset}-{size-1}/{size}')
                with target.open('ab' if offset else 'wb') as f:
                    while chunk := r.read(8*1024*1024):
                        assert f.tell()+len(chunk) <= size
                        f.write(chunk)
                        if f.tell()//(2**30) != (f.tell()-len(chunk))//(2**30):
                            event('download', name=name, bytes=f.tell())
            if target.stat().st_size == size:
                break
            raise EOFError('incomplete file')
        except Exception as err:
            code = getattr(err,'code',None)
            info['failures'].append([type(err).__name__,code])
            event('download_error', name=name, kind=type(err).__name__, status=code)
            if code in (401,403,404) or i==2 or isinstance(err,AssertionError):
                raise RuntimeError('asset download failed') from None
            time.sleep(3*(i+1))
    assert target.stat().st_size == size
    info['seconds'] = time.perf_counter()-start
    event('downloaded', name=name, seconds=round(info['seconds'],3))
    return target


def weights_for_colab(report, dev):
    resources(report, dev)
    download(report,'config.json',5145)
    download(report,'tokenizer.json',32169626)
    return download(report,'model.safetensors',15992595884)
