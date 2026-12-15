"""Offline checks of frozen candidate ordering, license parsing and selection."""
import json
import unittest
from unittest.mock import patch
import collect
import prepare
import verify

def page(license='https://creativecommons.org/licenses/by/2.0/',name='Example',photo='123'):
    data={'@context':'https://schema.org','@graph':[{'@type':'ImageObject','license':license,
          'author':{'name':name},'acquireLicensePage':'https://www.flickr.com/photos/a/'+photo}]}
    return ('<script type="application/ld+json">'+json.dumps(data)+'</script>').encode()

class Checks(unittest.TestCase):
    def test_cc_by_individual_author_and_photo(self):
        with patch.object(collect,'read_url',return_value=page()):
            proof=collect.page_license('https://www.flickr.com/photos/a/123')
            self.assertEqual(proof['author']['name'],'Example')
        for raw in (page(license='https://creativecommons.org/licenses/by-nc/2.0/'),
                    page(name=''),page(photo='999'),b'not html'):
            with patch.object(collect,'read_url',return_value=raw), self.assertRaises(ValueError):
                collect.page_license('https://www.flickr.com/photos/a/123')

    def test_frozen_order_and_excluded_ids(self):
        frozen=json.loads((prepare.H/'candidate_order.json').read_text(encoding='utf8'))
        prior=prepare.lines(prepare.BASE/'images.jsonl')+prepare.lines(prepare.BASE/'exclusions.jsonl')
        forbidden=set(frozen['excluded_ids'])
        self.assertTrue({x['id'] for x in prior}<=forbidden)
        for name in prepare.NAMES:
            for kind in ('positive','absent'):
                values=frozen['candidate_lists'][name][kind]
                self.assertEqual(len(values),len(set(values)))
                self.assertFalse(set(values)&forbidden)
                self.assertEqual(values,sorted(values,key=lambda i:prepare.digest(('objects016-v1:'+i).encode())))

    def test_original_annotations_and_provenance(self):
        verify.verify()

if __name__=='__main__':unittest.main()
