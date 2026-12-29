"""A slow reference for sequence flags plus checks on the discovery sample."""
import itertools
import random
import unittest

from tum_edge_cycles import cycles, observations, summarize, sections


def plain(items):
    n = len(items)
    def matches(stop,k,w):
        return items[stop-k*w:stop]==items[stop-w:stop]*k
    def earliest(k,only_one=False):
        for pos in range(1,n+1):
            for w in range(1,min(1 if only_one else n,pos//k)+1):
                if matches(pos,k,w):
                    return pos,w
        return 0,0
    first,width = earliest(8)
    size = count = 0
    for w in range(1,n//3+1):
        if matches(n,3,w):
            size = w
            count = max(k for k in range(3,n//w+1)if matches(n,k,w))
            break
    return dict(first3=earliest(3)[0],single8=earliest(8,True)[0],first8=first,width8=width,
                suffix_width=size,suffix_copies=count)


class Groups(unittest.TestCase):
    def test_minimal_width_and_prefix(self):
        self.assertEqual(cycles("x"+"ab"*8+"z")["first8"],17)
        self.assertEqual(cycles("x"+"ab"*8+"z")["suffix_width"],0)
        self.assertEqual(cycles("a"*16)["width8"],1)
        self.assertEqual(cycles("abc"*7+"ab")["first8"],0)
        s = cycles("x"+"abc"*9)
        self.assertEqual((s["first8"],s["width8"],s["single8"],s["suffix_copies"]),(25,3,0,9))

    def test_compare_with_brute_force(self):
        for size in range(10):
            for items in itertools.product("ab",repeat=size):
                self.assertEqual(cycles(items),plain(items))
        rng = random.Random(493)
        for _ in range(80):
            block = rng.choices("abc",k=rng.randint(1,9))
            seq = rng.choices("abc",k=6)+block*rng.randint(2,11)+rng.choices("abc",k=rng.randint(0,4))
            self.assertEqual(cycles(seq),plain(seq))

    def test_desks(self):
        _,data = observations("Q",3)
        self.assertEqual(len(data),571)
        self.assertEqual({x["scene"] for x in sections(data)},{"desk"})
        self.assertEqual(sum(r["calls"]for r in sections(data)),571)
        cuts = {int(a["frame"].split(":")[1]):(a["suffix_width"],a["suffix_copies"],a["first8"])
                for a in data if a["outcome"]=="truncated"}
        self.assertEqual(cuts,{493:(1,120,20),463:(8,19,73),1169:(9,15,74),1642:(1,120,20)})
        counts = {(r["condition"],r["outcome"]):r for r in summarize(data)}
        t = counts["R3-Q","truncated"]
        self.assertEqual((t["single8"],t["any8"],t["extra8"]),(2,4,2))
        ok = counts["R3-Q","ok"]
        self.assertEqual((ok["calls"],ok["any3"],ok["any8"]),(527,1,0))

    def test_direct(self):
        _,data = observations(None,None)
        self.assertEqual(len(data),2370)
        self.assertEqual({x["scene"] for x in sections(data)},{"desk","office","cabinet"})
        self.assertEqual(sum(r["calls"]for r in sections(data)),2370)
        self.assertEqual(sum(bool(x["first8"]) for x in data),791)
        self.assertTrue(all(x["outcome"]=="truncated"and x["condition"]=="R1-Q" for x in data if x["first8"]))


if __name__=="__main__":
    unittest.main()
