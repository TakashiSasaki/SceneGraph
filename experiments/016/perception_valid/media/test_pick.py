import unittest
import pick

def item(pairs, *, cup=False, duplicates=1):
    tracks, actions = [], []
    for n, pair in enumerate(pairs):
        ids = [2*n, 2*n+1]
        tracks += [{'id':ids[0], 'label':pair[0]}, {'id':ids[1], 'label':pair[1]}]
        actions += [{'label_id':46, 'label':pick.NAMES[46], 'parent_objects':ids} for _ in range(duplicates)]
    return {'metadata':{'is_cup_game':cup}, 'object_tracking':tracks, 'action_localisation':actions}

class SelectionTests(unittest.TestCase):
    def test_unique_assignment_rarest_and_counts_do_not_rank(self):
        rare, common = ('pen','box'), ('book','box')
        db = {'video_1':item([rare,common],duplicates=9), 'video_2':item([common]),
              'video_3':item([common]), 'video_4':item([common],cup=True)}
        candidates, assigned, order, selected = pick.choose(db,limit=2)
        self.assertEqual(candidates[rare], {'video_1'})
        self.assertEqual(candidates[common], {'video_1','video_2','video_3'})
        self.assertEqual(assigned[rare], ['video_1'])
        self.assertEqual(len(assigned[common]), 2)
        self.assertEqual([p for v,p in selected], [rare,common])
        self.assertEqual(selected[1][0], min(['video_2','video_3'],
            key=lambda v:pick.digest(('perception-valid016-v1:'+v).encode())))

    def test_tie_and_reversed_order_and_same_track(self):
        db = {'video_1':item([('book','bag'),('bag','box')]),
              'video_2':item([('box','book')]),
              'video_3':item([('bag','bag')])}
        db['video_3']['action_localisation'][0]['parent_objects'] = [0,0]
        _, assigned, _, selected = pick.choose(db)
        self.assertEqual(assigned[('bag','box')], ['video_1'])
        self.assertEqual(assigned[('book','bag')], [])
        self.assertEqual(len(selected),1)

    def test_mismatched_official_label_rejected(self):
        db={'video_1':item([('book','bag')])}
        db['video_1']['action_localisation'][0]['label']='different'
        with self.assertRaises(ValueError):
            pick.choose(db)

if __name__ == '__main__':
    unittest.main()
