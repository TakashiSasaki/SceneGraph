import io,json,time,hashlib,statistics
from pathlib import Path
from PIL import Image
H=Path(__file__).resolve().parent;B=H.parent/'003';groups=[json.loads(x) for x in (H/'groups.jsonl').read_text(encoding='utf8').splitlines()];times=[]
for g in groups:
 t=time.perf_counter();im=Image.open(B/g['image_path']).convert('RGB');buf=io.BytesIO();im.crop(tuple(g['crop_pixel_xyxy'])).save(buf,format='JPEG',quality=95,subsampling=0);elapsed=time.perf_counter()-t;assert hashlib.sha256(buf.getvalue()).hexdigest()==g['crop_sha256'];times.append(elapsed)
out={'method':'post-hoc single-process reread, decode, crop and JPEG encode into memory; no disk write or union calculation','n':len(times),'median_seconds':statistics.median(times),'sum_seconds':sum(times),'max_seconds':max(times)};(H/'crop-timing.json').write_text(json.dumps(out,indent=2),encoding='utf8');print(out)
