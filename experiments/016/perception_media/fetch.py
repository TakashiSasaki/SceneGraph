"""Download selected ZIP entries with strict, version-locked HTTP ranges."""
import argparse
import hashlib
import json
import os
import re
import struct
import tempfile
import time
import urllib.request
import zipfile
import zlib
from pathlib import Path

URL = 'https://storage.googleapis.com/dm-perception-test/zip_data/train_videos.zip'
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
VIDEOS = ROOT / '.local/data/perception016/videos'
IDS = HERE / 'selected_ids.txt'
RECEIPT = HERE / 'fetch_receipt.json'
CHUNK = 1024 * 1024
RANGE = re.compile(r'bytes (\d+)-(\d+)/(\d+)\Z')


class RangeError(RuntimeError):
    pass


class RangeFile:
    def __init__(self, url=URL, opener=urllib.request.urlopen):
        self.url, self.opener, self.pos = url, opener, 0
        req = urllib.request.Request(url, headers={'Range':'bytes=0-0', 'Accept-Encoding':'identity'})
        with opener(req, timeout=30) as response:
            m = RANGE.fullmatch(response.headers.get('Content-Range', ''))
            if response.status != 206 or not m or (int(m[1]), int(m[2])) != (0, 0):
                raise RangeError('invalid initial HTTP 206 or Content-Range')
            self.size = int(m[3])
            self.etag = response.headers.get('ETag')
            self.generation = response.headers.get('x-goog-generation')
            self.last_modified = response.headers.get('Last-Modified')
            if self.size < 1 or not self.etag or len(response.read(2)) != 1:
                raise RangeError('missing ETag or invalid initial body')

    def seekable(self): return True
    def readable(self): return True
    def tell(self): return self.pos
    def seek(self, offset, whence=0):
        pos = offset if whence == 0 else self.pos + offset if whence == 1 else self.size + offset if whence == 2 else -1
        if pos < 0: raise ValueError('negative or invalid seek')
        self.pos = pos
        return pos

    def read(self, n=-1):
        if self.pos >= self.size or n == 0: return b''
        n = self.size-self.pos if n is None or n < 0 else min(n, self.size-self.pos)
        start, end = self.pos, self.pos+n-1
        req = urllib.request.Request(self.url, headers={'Range':f'bytes={start}-{end}', 'If-Match':self.etag, 'Accept-Encoding':'identity'})
        with self.opener(req, timeout=30) as response:
            m = RANGE.fullmatch(response.headers.get('Content-Range', ''))
            if response.status != 206 or not m or tuple(map(int, m.groups())) != (start,end,self.size):
                raise RangeError('invalid range response')
            if response.headers.get('ETag') != self.etag or (self.generation and response.headers.get('x-goog-generation') != self.generation):
                raise RangeError('archive version changed')
            data = response.read(n+1)
            if len(data) != n: raise RangeError('short or excessive range body')
        self.pos += n
        return data


def selected(path):
    ids = path.read_text(encoding='utf-8-sig').splitlines()
    if not ids or any(not re.fullmatch(r'video_[0-9]+', s) for s in ids) or len(set(ids)) != len(ids):
        raise ValueError('IDs must be distinct video_<digits>, one per line')
    return ids


def entries(archive, ids):
    wanted, found = set(ids), {}
    for info in archive.infolist():
        stem = info.filename.replace('\\','/').rsplit('/',1)[-1]
        if not stem.endswith('.mp4') or stem[:-4] not in wanted: continue
        video_id = stem[:-4]
        if video_id in found: raise ValueError('duplicate ZIP entry: '+video_id)
        if info.is_dir() or info.flag_bits & 1 or info.compress_type != zipfile.ZIP_BZIP2:
            raise ValueError('unsupported ZIP entry: '+video_id)
        found[video_id] = info
    if wanted - found.keys(): raise ValueError('missing ZIP entries: '+', '.join(sorted(wanted-found.keys())))
    return found


def entry_ranges(remote, info):
    start = info.header_offset
    remote.seek(start)
    raw = remote.read(30)
    if len(raw) != 30: raise ValueError('truncated local header')
    header = struct.unpack('<IHHHHHIIIHH', raw)
    if header[0] != 0x04034b50 or header[2] != info.flag_bits or header[3] != info.compress_type:
        raise ValueError('local and central header mismatch')
    name_len, extra_len = header[-2:]
    name = remote.read(name_len).decode('utf8' if info.flag_bits & 0x800 else 'cp437')
    if name != info.orig_filename: raise ValueError('local and central names differ')
    data_start = start+30+name_len+extra_len
    data_end = data_start+info.compress_size-1
    if data_start > remote.size or data_end >= remote.size: raise ValueError('entry outside archive')
    return {'local_header':[start,data_start-1], 'compressed_data':[data_start,data_end]}


def checksum(path):
    sha, crc, size = hashlib.sha256(), 0, 0
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(CHUNK),b''):
            sha.update(chunk); crc=zlib.crc32(chunk,crc); size+=len(chunk)
    return sha.hexdigest(), crc & 0xffffffff, size


def fetch(ids_path=IDS, videos=VIDEOS, receipt=RECEIPT, *, check=False, url=URL, opener=urllib.request.urlopen):
    ids = selected(ids_path)
    remote = RangeFile(url, opener)
    previous = json.loads(receipt.read_text(encoding='utf8')) if receipt.exists() else None
    if previous and (previous['url'] != url or previous['etag'] != remote.etag or previous['size'] != remote.size or previous.get('generation') != remote.generation):
        raise ValueError('archive identity differs from receipt')
    prior = {r['id']:r for r in previous['videos']} if previous else {}
    records = []
    with zipfile.ZipFile(remote) as archive:
        found = entries(archive, ids)
        for video_id in ids:
            info = found[video_id]
            spans = entry_ranges(remote, info)
            path = videos/(video_id+'.mp4')
            if not path.exists():
                if check: raise FileNotFoundError(path)
                videos.mkdir(parents=True,exist_ok=True)
                fd, temp_name = tempfile.mkstemp(prefix=video_id+'.',suffix='.part',dir=videos)
                try:
                    with os.fdopen(fd,'wb') as dest, archive.open(info) as source:
                        while True:
                            chunk = source.read(CHUNK)
                            if not chunk: break
                            dest.write(chunk)
                    sha, crc, size = checksum(Path(temp_name))
                    if size != info.file_size or crc != info.CRC: raise ValueError('CRC or size mismatch: '+video_id)
                    os.replace(temp_name,path)
                finally:
                    if os.path.exists(temp_name): os.unlink(temp_name)
            sha, crc, size = checksum(path)
            if size != info.file_size or crc != info.CRC: raise ValueError('existing file CRC or size mismatch: '+video_id)
            if video_id in prior and prior[video_id]['sha256'] != sha: raise ValueError('existing file SHA mismatch: '+video_id)
            try:
                portable_path = path.resolve().relative_to(ROOT.resolve()).as_posix()
            except ValueError:
                portable_path = path.name
            record={'id':video_id,'path':portable_path,'zip_entry':info.filename,'compressed_size':info.compress_size,
                    'uncompressed_size':size,'crc32':f'{crc:08x}','sha256':sha,**spans}
            records.append(record)
            if not check:
                result={'url':url,'etag':remote.etag,'generation':remote.generation,'last_modified':remote.last_modified,'size':remote.size,'videos':records}
                receipt.parent.mkdir(parents=True,exist_ok=True)
                temp=receipt.with_name(receipt.name+'.tmp')
                temp.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
                for attempt in range(20):
                    try:
                        os.replace(temp,receipt)
                        break
                    except PermissionError:
                        if attempt == 19: raise
                        time.sleep(0.25)
            print(('verified ' if check else 'saved/verified ')+video_id,flush=True)
    if check:
        if not previous: raise ValueError('receipt missing')
        if records != previous['videos']: raise ValueError('receipt does not match selected entries')
    return records


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true',help='verify local videos against the remote ZIP index and receipt')
    fetch(check=parser.parse_args().check)
