import unittest

import core_tables as tab


class TablesTest(unittest.TestCase):
    def setUp(self):
        self.data=tab.read(tab.HERE/"measurements/smoke-v1.json")

    def test_report(self):
        data=tab.matrix(self.data)
        self.assertEqual(len(data["primary"]),4)
        self.assertEqual(len(data["table"]),36)
        rows=tab.markdown(data,self.data).decode("utf8").splitlines()
        columns=None
        for r in rows:
            if not r.startswith("|"):
                columns=None
                continue
            columns=columns or r.count("|")
            self.assertEqual(columns,r.count("|"))

    def test_do_not_report_unfinished(self):
        self.data["complete"]=False
        with self.assertRaises(ValueError):
            tab.matrix(self.data)

    def test_missing_condition(self):
        del self.data["first"]["conditions"]["C-JQ"]
        with self.assertRaises(ValueError):
            tab.matrix(self.data)

    def test_changed_pair(self):
        r=next(c for c in self.data["first"]["comparisons"] if "primary_add" in c["labels"])
        r["gains"]=["unseen"]
        with self.assertRaises(ValueError):
            tab.matrix(self.data)

    def test_foreign_pool(self):
        self.data["selected"]["rows"]["A-OQ-PQ"][0]["pool"]="OG"
        with self.assertRaises(ValueError):
            tab.matrix(self.data)


if __name__=="__main__":
    unittest.main()
