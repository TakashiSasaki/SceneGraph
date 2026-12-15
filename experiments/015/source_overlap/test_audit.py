"""In-memory tests: no image, title, category or source content is written."""
import io
import unittest
from types import SimpleNamespace
from PIL import Image,ImageDraw
import audit

def jpeg(image,quality=90):
    out=io.BytesIO();image.save(out,format='JPEG',quality=quality)
    return out.getvalue()
def frame(record_id,data,profile='',author=''):
    record=dict(group='fixture',id=record_id,path=SimpleNamespace(read_bytes=lambda:data),
                sha256=audit.digest(data),profile=profile,author=author)
    return audit.fingerprint(record)
def scene():
    im=Image.new('RGB',(240,160),(210,190,160));draw=ImageDraw.Draw(im)
    draw.rectangle((5,8,80,70),fill=(215,38,10));draw.ellipse((95,20,158,100),fill=(8,25,190))
    draw.polygon([(30,120),(104,85),(175,150)],fill=(15,160,65))
    return im

class Checks(unittest.TestCase):
    def test_exact_data_and_anonymous_author(self):
        data=jpeg(scene());a,ta=frame('a',data,'https://flickr.com/people/test','Test')
        b,tb=frame('b',data,'https://www.flickr.com/photos/test','test')
        result=audit.compare(a,b,ta,tb)
        self.assertTrue(result['same_jpeg'] and result['same_rgb'] and result['same_author_profile'])
        self.assertFalse(result['same_image_id'])
        self.assertNotIn('test',str(a))
        self.assertFalse({'path','title','image','category','author','profile'}&set(a))
    def test_resized_compressed_candidate(self):
        im=scene();a,ta=frame('a',jpeg(im))
        b,tb=frame('b',jpeg(im.resize((120,80),Image.Resampling.LANCZOS),55))
        result=audit.compare(a,b,ta,tb)
        self.assertFalse(result['same_jpeg'] or result['same_rgb'])
        self.assertTrue(result['near_candidate'])
    def test_missing_author_does_not_match(self):
        data=jpeg(scene());a,ta=frame('a',data);b,tb=frame('b',data)
        result=audit.compare(a,b,ta,tb)
        self.assertFalse(result['same_author_profile'] or result['same_author_display'])
    def test_changed_image_hash_is_rejected(self):
        with self.assertRaises(ValueError):
            audit.fingerprint(dict(group='fixture',id='a',path=SimpleNamespace(read_bytes=lambda:b'bad'),
                              sha256='not-the-hash',profile='',author=''))

if __name__=='__main__':unittest.main()
