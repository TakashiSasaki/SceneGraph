"""CPU-only in-memory controls; no test images are written."""
import io
import unittest
import numpy as np
from PIL import Image,ImageDraw
import audit

def record(group,ident,im,author='',title=''):
    rgb=im.convert('RGB');gray=rgb.convert('L')
    return dict(group=group,id=ident,width=rgb.width,height=rgb.height,
        jpeg_sha256=audit.digest(ident.encode()),rgb_sha256=audit.digest(rgb.tobytes()),
        phash=f'{audit.phash(gray):016x}',dhash=f'{audit.dhash(gray):016x}',
        author_key=author,author=author,title_key=title,title=title,
        _thumb=np.asarray(rgb.resize((32,32),Image.Resampling.LANCZOS),dtype=np.int16))
def scene():
    im=Image.new('RGB',(240,160),(210,190,160));d=ImageDraw.Draw(im)
    d.rectangle((5,8,80,70),fill=(215,38,10));d.ellipse((95,20,158,100),fill=(8,25,190))
    d.polygon([(30,120),(104,85),(175,150)],fill=(15,160,65))
    d.rectangle((185,35,225,138),fill=(100,50,135))
    return im

class Checks(unittest.TestCase):
    def test_rgb_exact_and_cross_neighbours(self):
        im=scene();a=record('old56','a',im);b=record('new60','b',im.copy())
        pairs,near=audit.compute([a,b])
        self.assertEqual(len(pairs),1)
        self.assertTrue(pairs[0]['exact_rgb'])
        self.assertFalse(pairs[0]['exact_jpeg'])
        self.assertTrue(pairs[0]['near_candidate'])
        self.assertEqual(len(near),2)
    def test_compression_and_resolution(self):
        im=scene();out=io.BytesIO();im.resize((120,80),Image.Resampling.LANCZOS).save(out,format='JPEG',quality=55)
        with Image.open(io.BytesIO(out.getvalue())) as other:
            a=record('old56','a',im);b=record('new60','b',other.copy())
        pairs,_=audit.compute([a,b])
        self.assertTrue(pairs[0]['near_candidate'])
        self.assertFalse(pairs[0]['exact_rgb'])
    def test_metadata_evidence_is_separate_from_visual(self):
        a=record('old56','a',scene(),'same','title')
        b=record('new60','b',Image.new('RGB',(240,160),'black'),'same','title')
        pairs,_=audit.compute([a,b])
        self.assertEqual(len(pairs),1)
        self.assertTrue(pairs[0]['same_author_profile'] and pairs[0]['same_title'])
        self.assertFalse(pairs[0]['exact_rgb'] or pairs[0]['near_candidate'])
    def test_normalization_and_url(self):
        self.assertEqual(audit.normal('  Test   Ａ  '),'test a')
        self.assertEqual(audit.author_key('https://www.flickr.com/people/Abc/'),'abc')
        self.assertEqual(audit.author_key('https://unknown.example/people/Abc/'),'')
        self.assertEqual(audit.author_key(''),'')

if __name__=='__main__':unittest.main()
