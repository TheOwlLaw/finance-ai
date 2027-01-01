from datetime import timedelta
from types import SimpleNamespace
from unittest import TestCase
from analysis.statement_increment import coverage,search,WINDOW


class IncrementTests(TestCase):
    def pair(self,slot=0):
        at = search.START+slot*search.STEP
        row = SimpleNamespace(title="NVIDIA chip export update",published_at=at,retrieved_at=at,
                              canonical_url="https://example.org/test")
        items = search.identify([row],at)
        return dict(slot=slot,evidence_version=1,anchor=at.isoformat(),end=at.isoformat(),query="test",
                    hits=dict(standard=[],hour=list(items)),details=dict(standard={},hour=items))

    def test_deadline_and_order(self):
        sample = self.pair()
        key, = sample["hits"]["hour"]
        deadline = search.START+WINDOW
        self.assertEqual(coverage([sample],{},search.START)["pending"],1)
        for at,kind in [(search.START,"already_seen"),(deadline,"earlier"),
                        (deadline+timedelta(seconds=1),"extra")]:
            self.assertEqual(coverage([sample],{key:at},deadline+WINDOW)[kind],1)
        result = coverage([sample],{},deadline)
        self.assertEqual((result["tracked_extra"],result["chip_extra"]),(1,1))

    def test_conflicting_publication_and_errors(self):
        a,b = self.pair(),self.pair(1)
        now = search.START+2*WINDOW
        self.assertEqual(coverage([a,b],{},now)["conflict"],1)
        self.assertEqual(coverage([a,dict(b,error="timeout")],{},now)["extra"],1)
