"""Download the official validation annotations, recording their identity."""
import hashlib
import json
import os
from pathlib import Path
import urllib.request
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
DATA = ROOT / '.local/data/perception_valid016'
URL = 'https://storage.googleapis.com/dm-perception-test/zip_data/valid_annotations.zip'

def run():
    DATA.mkdir(parents=True, exist_ok=True)
    path = DATA / 'valid_annotations.zip'
    receipt = DATA / 'annotations_receipt.json'
    if not path.exists():
        temp = DATA / 'valid_annotations.zip.part'
        h = hashlib.sha256()
        with urllib.request.urlopen(urllib.request.Request(URL, headers={'Accept-Encoding': 'identity'}), timeout=120) as response, temp.open('wb') as dest:
            if response.status != 200:
                raise ValueError('unexpected annotation response')
            meta = {'url': URL, 'etag': response.headers.get('ETag'),
                    'last_modified': response.headers.get('Last-Modified'),
                    'generation': response.headers.get('x-goog-generation'),
                    'content_length': int(response.headers['Content-Length'])}
            for chunk in iter(lambda: response.read(1024 * 1024), b''):
                h.update(chunk)
                dest.write(chunk)
        if temp.stat().st_size != meta['content_length']:
            raise ValueError('truncated annotation archive')
        with zipfile.ZipFile(temp) as z:
            bad = z.testzip()
            if bad is not None:
                raise ValueError('annotation archive CRC mismatch')
        meta['sha256'] = h.hexdigest()
        os.replace(temp, path)
        receipt.write_text(json.dumps(meta, indent=2) + '\n', encoding='utf-8')
    meta = json.loads(receipt.read_text(encoding='utf-8'))
    h = hashlib.file_digest(path.open('rb'), 'sha256').hexdigest()
    if meta['url'] != URL or h != meta['sha256'] or path.stat().st_size != meta['content_length']:
        raise ValueError('annotation receipt mismatch')
    with zipfile.ZipFile(path) as z:
        print('archive entries:', z.namelist())
    print('annotation archive verified:', meta['content_length'], h)

if __name__ == '__main__':
    run()
