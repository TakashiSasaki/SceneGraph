"""Publisher tests. Work entirely in memory, without GitHub access or private data."""
import copy
import unittest
from unittest.mock import patch

from extend_evidence import extend, packages
from restore import resolve


def fixture():
    return dict(files={"a":dict(release="initial",bytes=13,files=5,unique=2,
                                expanded=27,sha256="a"*64)},
                groups={"grid-G":["a"],"grid-all":["a"],"logs":[],"all":["a"]})


class IncrementalRelease(unittest.TestCase):
    def test_frozen_history(self):
        source = fixture()
        saved = copy.deepcopy(source)
        result = extend(source,"next",[("b",dict(bytes=10),["grid-G","grid-all"]),
                                        ("cpu-demo",dict(bytes=19),["cpu"])])
        self.assertEqual(source,saved)
        self.assertEqual(result["files"]["a"],saved["files"]["a"])
        self.assertEqual(result["files"]["b"]["release"],"next")
        self.assertEqual(resolve(result,["grid-G","cpu","grid-all"]),["a","b","cpu-demo"])
        self.assertEqual(set(resolve(result,["all"])),set(result["files"]))

    def test_field_order_requires_finished_grid(self):
        with patch("extend_evidence.grid", return_value=[]):
            data = fixture()
            with self.assertRaisesRegex(ValueError, "final grid"):
                list(packages(data, [], [], field_order=True))
            data["files"]["dispatch-359-361"] = dict(release="previous")
            items = [(n, g) for n, _, g in packages(data, [], [], field_order=True)]
            self.assertEqual(items, [("field-order-v1", ["field-order"]),
                                     ("field-order-v1-logs", ["logs"]), ("dispatch-362-366", ["logs"])])

    def test_first_retry_after_field_order(self):
        with patch("extend_evidence.grid", return_value=[]):
            data = fixture()
            with self.assertRaisesRegex(ValueError, "field order"):
                list(packages(data, [], [], first_retry=True))
            data["files"]["dispatch-362-366"] = dict(release="previous")
            items = [(n, g) for n, _, g in packages(data, [], [], first_retry=True)]
            self.assertEqual(items, [("first-retry-source", ["first-retry"]),
                                     ("first-retry-v1", ["first-retry"]),
                                     ("first-retry-v1-logs", ["logs"]), ("dispatch-367-370", ["logs"])])

    def test_no_overwrite(self):
        for tag,name,group in [("initial","b","sample"),("../bad","b","logs"),
                               ("next","a","logs"),("next","logs","sample"),("new","b","a")]:
            with self.subTest(tag=tag,name=name,group=group), self.assertRaises(ValueError):
                extend(fixture(),tag,[(name,dict(bytes=10),[group])])
        with self.assertRaises(ValueError):
            extend(fixture(),"new",[])

    def test_p7_name_and_scope(self):
        with patch("extend_evidence.grid",return_value=[]):
            records = list(packages(fixture(),[],[],p7=["cpu-p7-first"]))
            self.assertEqual([(name,groups) for name,_,groups in records],[("cpu-p7-first",["box-cpu"])])
            for invalid in ("cpu-fixed36","cpu-p7-../x","cpu-p7-","cpu-p7-"+"a"*33):
                with self.assertRaises(ValueError):
                    list(packages(fixture(),[],[],p7=[invalid]))

    def test_location_name(self):
        with patch("extend_evidence.grid", return_value=[]):
            records = list(packages(fixture(), [], [], locate=["cpu-locate-first"]))
            self.assertEqual([(n, group) for n, _, group in records], [("cpu-locate-first", ["location-cpu"])])
            for n in ("cpu-p7-first", "cpu-locate-", "cpu-locate-../trial", "cpu-locate-"+"x"*22):
                with self.assertRaises(ValueError):
                    list(packages(fixture(), [], [], locate=[n]))

    def test_linked_name(self):
        with patch("extend_evidence.grid", return_value=[]):
            records = list(packages(fixture(), [], [], linked=["cpu-linked-first"]))
            self.assertEqual([(n, group) for n, _, group in records], [("cpu-linked-first", ["linked-cpu"])])
            for n in ("cpu-locate-first", "cpu-linked-", "cpu-linked-../trial", "cpu-linked-"+"x"*22):
                with self.assertRaises(ValueError):
                    list(packages(fixture(), [], [], linked=[n]))

    def test_ordered_name(self):
        with patch("extend_evidence.grid", return_value=[]):
            records = list(packages(fixture(), [], [], ordered=["cpu-order-first"]))
            self.assertEqual([(n, group) for n, _, group in records], [("cpu-order-first", ["box-order"])])
            for n in ("cpu-p7-first", "cpu-order-", "cpu-order-../t", "cpu-order-"+"x"*25):
                with self.assertRaises(ValueError):
                    list(packages(fixture(), [], [], ordered=[n]))

    def test_panel(self):
        with patch("extend_evidence.grid",return_value=[]):
            items = list(packages(fixture(), [], [], panel=True, detector=["cpu-detector-first"]))
            self.assertEqual([(n, g) for n, _, g in items],
                             [("panel-images", ["panel-source"]), ("panel-dino", ["panel-source"]),
                              ("cpu-detector-first", ["panel-cpu"])])
            for name in ("cpu-detector-", "cpu-detector-../a", "cpu-locate-first", "cpu-detector-"+"z"*22):
                with self.assertRaises(ValueError):
                    list(packages(fixture(), [], [], detector=[name]))

    def test_inventory(self):
        with patch("extend_evidence.grid", return_value=[]):
            records = list(packages(fixture(), [], [], inventory=["cpu-inventory-first"]))
            self.assertEqual([(n, g) for n, _, g in records], [("cpu-inventory-first", ["inventory-cpu"])])
            for name in ("cpu-locate-first", "cpu-inventory-../../a", "cpu-inventory-"+"z"*19):
                with self.assertRaises(ValueError):
                    list(packages(fixture(), [], [], inventory=[name]))

    def test_pools(self):
        with patch("extend_evidence.grid", return_value=[]):
            records = list(packages(fixture(), [], [], pools=["cpu-pool-first"]))
            self.assertEqual([(n, g) for n, _, g in records], [("cpu-pool-first", ["pool-cpu"])])
            for name in ("cpu-inventory-first", "cpu-pool-", "cpu-pool-../a", "cpu-pool-"+"z"*22):
                with self.assertRaises(ValueError):
                    list(packages(fixture(), [], [], pools=[name]))

    def test_rounding(self):
        with patch("extend_evidence.grid", return_value=[]):
            records = list(packages(fixture(), [], [], rounding=["cpu-round-first"]))
            self.assertEqual([(n, g) for n, _, g in records], [("cpu-round-first", ["round-cpu"])])
            for name in ("cpu-pool-first", "cpu-round-", "cpu-round-../t", "cpu-round-"+"z"*22):
                with self.assertRaises(ValueError):
                    list(packages(fixture(), [], [], rounding=[name]))

    def test_penalty(self):
        with patch("extend_evidence.grid", return_value=[]):
            records = list(packages(fixture(), [], [], penalty=["cpu-penalty-first"]))
            self.assertEqual([(n, g) for n, _, g in records], [("cpu-penalty-first", ["penalty-cpu"])])
            for name in ("cpu-brief-first", "cpu-penalty-", "cpu-penalty-../t", "cpu-penalty-"+"x"*22):
                with self.assertRaises(ValueError):
                    list(packages(fixture(), [], [], penalty=[name]))

    def test_brief(self):
        with patch("extend_evidence.grid", return_value=[]):
            records = list(packages(fixture(), [], [], brief=["cpu-brief-first"]))
            self.assertEqual([(n, g) for n, _, g in records], [("cpu-brief-first", ["brief-cpu"])])
            for name in ("cpu-round-first", "cpu-brief-", "cpu-brief-../t", "cpu-brief-"+"x"*22):
                with self.assertRaises(ValueError):
                    list(packages(fixture(), [], [], brief=[name]))

    def test_finder(self):
        with patch("extend_evidence.grid", return_value=[]):
            records = list(packages(fixture(), [], [], finder=True))
            self.assertEqual([(n, group) for n, _, group in records], [("finder-evidence", ["finder"])])

    def test_grid_order(self):
        first="scope-grid-G-t1-d1-b20-v1"
        second=first.replace("b20","b30")
        with patch("extend_evidence.grid",return_value=["a",first,second]):
            with self.assertRaises(ValueError):
                list(packages(fixture(),[],[second]))
            with self.assertRaises(ValueError):
                list(packages(fixture(),["../outside"],[]))
            with self.assertRaises(ValueError):
                list(packages(fixture(),[],[],["cpu-../outside"]))
            fixed = [(k,groups) for k,_,groups in packages(fixture(),[],[],["cpu-original"])]
            self.assertEqual(fixed,[("cpu-original",["fixed-calls"])])
            pairs = [(key,groups) for key,_,groups in packages(fixture(),[],[first,second])]
            self.assertEqual([x[0] for x in pairs],
                             [first,first+"-logs","dispatch-350-351",second,second+"-logs","dispatch-352-354"])


if __name__=="__main__":
    unittest.main()
