import importlib.util
import io
import re
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('fetch',HERE/'fetch.py')
fetch=importlib.util.module_from_spec(spec);spec.loader.exec_module(fetch)


def sample(duplicate=False):
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_BZIP2) as z:
        with z.open('videos/video_12.mp4','w',force_zip64=True) as f: f.write(b'first video'*1000)
        z.writestr('videos/video_34.mp4',b'second video'*1000)
        if duplicate: z.writestr('another/video_12.mp4',b'duplicate')
    return stream.getvalue()


class Response(io.BytesIO):
    def __init__(self,data,status,headers):
        super().__init__(data);self.status=status;self.headers=headers


class Server:
    def __init__(self,data):
        self.data=data;self.mode='ok';self.calls=[]
    def __call__(self,request,timeout):
        header=request.get_header('Range');self.calls.append(header)
        m=re.fullmatch(r'bytes=(\d+)-(\d+)',header)
        assert m
        a,b=map(int,m.groups()); body=self.data[a:b+1]
        status=200 if self.mode=='200' else 206
        content=f'bytes {a}-{b}/{len(self.data)}'
        if self.mode=='range' and a!=0: content=f'bytes {a+1}-{b}/{len(self.data)}'
        if self.mode=='short' and a!=0: body=body[:-1]
        etag='"changed"' if self.mode=='etag' and a!=0 else '"v1"'
        return Response(body,status,{'Content-Range':content,'ETag':etag,'x-goog-generation':'7'})


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name)
        self.ids=self.p/'ids';self.ids.write_text('video_12\nvideo_34\n')
        self.videos=self.p/'videos';self.receipt=self.p/'receipt.json'
        self.server=Server(sample())
    def tearDown(self): self.tmp.cleanup()
    def runfetch(self,**kw):
        return fetch.fetch(self.ids,self.videos,self.receipt,url='https://example.test/x.zip',opener=self.server,**kw)
    def test_zip64_bzip_and_resume_check(self):
        rows=self.runfetch();self.assertEqual(len(rows),2)
        self.assertEqual((self.videos/'video_12.mp4').read_bytes(),b'first video'*1000)
        before=len(self.server.calls)
        self.runfetch(check=True)
        self.assertLess(len(self.server.calls)-before,15)
        self.runfetch()
        self.assertFalse(list(self.videos.glob('*.part')))
    def test_bad_range_responses_rejected(self):
        for mode in ('200','range','short','etag'):
            with self.subTest(mode=mode):
                self.server.mode=mode
                with self.assertRaises(fetch.RangeError): self.runfetch()
    def test_existing_corruption_and_missing(self):
        self.runfetch()
        (self.videos/'video_12.mp4').write_bytes(b'broken')
        with self.assertRaises(ValueError): self.runfetch(check=True)
        (self.videos/'video_12.mp4').unlink()
        with self.assertRaises(FileNotFoundError): self.runfetch(check=True)
    def test_corrupted_compressed_entry_rejected(self):
        data=bytearray(sample())
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            inf=z.getinfo('videos/video_12.mp4');start=inf.header_offset
        name_len,extra_len=__import__('struct').unpack_from('<HH',data,start+26)
        data[start+30+name_len+extra_len+8]^=0x7f
        self.server=Server(bytes(data))
        with self.assertRaises((ValueError,zipfile.BadZipFile,OSError,EOFError)): self.runfetch()
        self.assertFalse((self.videos/'video_12.mp4').exists())
    def test_duplicates_and_invalid_ids(self):
        self.server=Server(sample(duplicate=True))
        with self.assertRaises(ValueError): self.runfetch()
        self.ids.write_text('video_12\nvideo_12\n')
        with self.assertRaises(ValueError): self.runfetch()
        self.ids.write_text('../video_12\n')
        with self.assertRaises(ValueError): self.runfetch()
    def test_temporary_receipt_lock_is_retried(self):
        original=fetch.os.replace
        blocked=[False]
        def replace(src,dst):
            if str(dst).endswith('receipt.json') and not blocked[0]:
                blocked[0]=True
                raise PermissionError('temporarily locked')
            return original(src,dst)
        with mock.patch.object(fetch.os,'replace',side_effect=replace), mock.patch.object(fetch.time,'sleep'):
            self.runfetch()
        self.assertTrue(blocked[0])
        self.runfetch(check=True)


if __name__=='__main__':unittest.main()
