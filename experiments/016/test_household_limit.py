from unittest import TestCase, main
from unittest.mock import patch
import household_limit as h


class Controls(TestCase):
    def test_strata(self):
        wire={}
        for arm in ["Q","G"]:
            for v in ["whole","crop"]:
                for i in range(21):
                    wire[f"{arm}-{v}/x{i}"]=dict(status="ok" if i%3 else "truncated",auxiliary=i%3==1)
        keys=h.sample(wire)
        self.assertEqual(keys,h.sample(dict(reversed(list(wire.items())))))
        self.assertEqual(len(keys),24)
        self.assertTrue(all(k.startswith("G-") for k in keys))
        self.assertEqual(set(x["population"] for x in keys.values()),{7})
        with self.assertRaises(ValueError):
            h.sample({k:v for k,v in wire.items() if v["status"]=="ok"})

    def test_settings(self):
        template={"settings":{"max_tokens":512,"seed":101},"model":"G"}
        self.assertEqual(h.condition(template,"repeat"),template)
        self.assertEqual(h.condition(template,"zero"),template)
        self.assertEqual(h.condition(template,"extend")["settings"],dict(max_tokens=1536,seed=101))
        self.assertEqual(template["settings"]["max_tokens"],512)

    def test_child(self):
        for zero in (True, False):
            with patch.object(h.subprocess,"Popen") as start:
                server=h.ServerProcess(zero)
                cmd=[str(h.v.BINARY),"--port","2100"]
                server.Popen(cmd)
                tail=["--reasoning-budget","0"] if zero else []
                start.assert_called_once_with([str(h.v.BINARY),"--port","2100",*tail])
                self.assertEqual(h.control(cmd),[str(h.v.BINARY),"--port","LOCAL_PORT",*tail])


if __name__=="__main__":
    main()
