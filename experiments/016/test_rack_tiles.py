from unittest import TestCase,main
import rack_tile_score as fit
import rack_tiles as tiles


def box(k,x,label="box",score=.8):
    return dict(id=k,label=label,bbox=x,score=score)


class TestWindows(TestCase):
    def test_full_extent(self):
        for size in [(1920,1080),(1001,951)]:
            for n in tiles.SCALES:
                rects=list(tiles.rects(size,n))
                self.assertEqual(len(rects),n*n)
                self.assertEqual(rects[0][:2],[0,0])
                self.assertEqual(rects[-1][2:],list(size))
                self.assertTrue(all(rects[k][2]>rects[k+1][0] for k in range(n-1)))
                self.assertTrue(all(rects[n*k][3]>rects[n*(k+1)][1] for k in range(n-1)))

    def test_projection(self):
        source=dict(id="part",rect=[400,400,1000,1000],extent=[1000,1000],factor=2)
        obj=fit.restore(box("a",[.25,.25,1,1]),source)
        self.assertEqual(obj["bbox"],[.55,.55,1,1])
        self.assertFalse(obj["internal_border"])
        self.assertEqual(obj["source_id"],"a")
        self.assertEqual(obj["record"],"part")
        cut=fit.restore(box("b",[.001,0,.5,.5]),source)
        self.assertTrue(cut["internal_border"])
        self.assertEqual(len(fit.combine([obj,cut],"alias_inner")[0]),1)
        self.assertEqual(len(fit.combine([obj,cut],"alias")[0]),2)

    def test_alternative_names(self):
        source=dict(id="full")
        x=fit.restore(box("a",[.3,.3,.6,.6]),source)
        y=fit.restore(box("b",[.3,.3,.6,.6],"plastic crate",.9),source)
        z=fit.restore(box("c",[.3,.3,.6,.6],"pallet"),source)
        self.assertEqual(len(fit.combine([x,y,z],"name")[0]),3)
        kept,trace=fit.combine([x,y,z],"alias")
        self.assertEqual([k["label"] for k in kept],["plastic crate","pallet"])
        self.assertEqual(trace[1],["full","a","duplicate","n1"])

    def test_do_not_count_twice(self):
        full=fit.restore(box("a",[.55,.55,.7,.7],"bin",.7),dict(id="full"))
        obj=fit.restore(box("n2",[.25,.25,.5,.5],"bin",.9),dict(id="part",factor=2,
                        rect=[400,400,1000,1000],extent=[1000,1000]))
        kept,trace=fit.combine([full,obj],"name")
        self.assertEqual(len(kept),1)
        self.assertEqual(kept[0]["record"],"part")

    def test_fewer_candidates(self):
        self.assertEqual(fit.combine([],"alias_inner"),([],[]))


if __name__=="__main__":
    main()
