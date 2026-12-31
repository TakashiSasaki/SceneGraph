"""Optional one-time action on the dedicated first Colab worker during inference."""
from pathlib import Path
import os,shutil,json
def collect_assets():
    workers=[p for p in Path('/tmp').glob('sg021-*') if (p/'input/verified-assets.json').is_file()]
    assert len(workers)==1
    src=workers[0]
    cache=Path('/content/sg021-assets')
    cache.mkdir(exist_ok=True)
    assert not cache.is_symlink()
    def copy_files(base, files):
        dest=cache/base
        for f in files:
            k=f.relative_to(src/base)
            dst=dest/k
            dst.parent.mkdir(exist_ok=True, parents=True)
            assert not f.is_symlink() and f.is_file()
            if dst.exists():
                assert dst.samefile(f) or dst.stat().st_size==f.stat().st_size
            elif f.stat().st_dev==dest.stat().st_dev:
                os.link(f,dst)
            else:
                shutil.copyfile(f,dst)
    manifest=json.loads((src/'input/verified-assets.json').read_bytes())
    index=json.loads((src/'input/verified-tum.json').read_bytes())
    copy_files('input', [src/'input'/k for k in [*manifest,*index['files']]])
    copy_files('wheels',list((src/'wheels').glob('*.whl')))
    print('cached',len(manifest),len(index['files']),len(list((cache/'wheels').glob('*.whl'))),'GiB free',round(shutil.disk_usage(cache).free/2**30,2))
collect_assets()
