import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"sim"/"scheduling"))
from multi_scenario import run
class SchedulingTests(unittest.TestCase):
    def test_constraints(self):
        for name in ("S01","S02","S03","S04","S05"):
            for policy in ("nearest","lookahead","reserved"):
                r=run(name,policy)
                seg=r["segments"]
                self.assertEqual(len({s["job"] for s in seg}),len(seg))
                for s in seg:
                    self.assertLessEqual(s["finish"],s["deadline"])
                    self.assertLessEqual(s["spent"]+s["return_time"]+12,s["budget"])
                for u in ("U1","U2"):
                    seq=[s for s in seg if s["uav"]==u]
                    for a,b in zip(seq,seq[1:]):
                        self.assertLessEqual(a["finish"],b["start"])
                for e in r["events"]:
                    if e["event"]=="feedback":
                        self.assertTrue(any(s["job"]==e["job"] and s["start"]>=e["time"] for s in seg) or
                                        any(x["event"]=="unserved" and x["job"]==e["job"] for x in r["events"]))
    def test_anchor_coverage(self):
        self.assertEqual(run("S02","reserved")["metrics"]["patrol_pass"],3)
        self.assertEqual(run("S02","reserved")["metrics"]["inspection_pass"],4)
    def test_handoff(self):
        r=run("S03","lookahead")
        self.assertGreaterEqual(r["metrics"]["handoffs"],1)
        self.assertEqual(r["metrics"]["reshoot_done"],1)
if __name__=="__main__": unittest.main()
