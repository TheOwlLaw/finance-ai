from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from analysis import world_news_pairs as study


class WorldNewsTests(TestCase):
    def test_real_receipt_time_and_duplicate_headlines(self):
        def item(title, age, delay=0):
            return SimpleNamespace(title=title, published_at=study.START-timedelta(seconds=age),
                                   retrieved_at=study.START+timedelta(seconds=delay))
        rows = [item("New action",900),item("New  ACTION",300),item("too old",900,1),
                item("after anchor",-1,2),item("before receipt",60,-1)]
        self.assertEqual(study.fresh(rows,study.START), study.fresh(rows[:1],study.START))
        self.assertEqual(len(study.fresh(rows,study.START)),1)

    def test_counts_and_exclusions(self):
        def record(i, a, b, seconds=5):
            now = study.START+i*study.STEP
            return dict(slot=i,anchor=now.isoformat(),end=(now+timedelta(seconds=seconds)).isoformat(),
                        query="q",hits=dict(standard=a,hour=b))
        rows = [record(0,["a","b"],["c"]),record(1,["a"],["b","c"]),
                record(2,["x"],[],61),dict(record(3,[],["z"]),error="timeout")]
        self.assertEqual(study.summary(rows,5),dict(paired=2,excluded=2,missed=1,
                         standard_only=1,hour_only=1,both=1,by_order=[
                             dict(pairs=1,standard=2,tied=0,hour=1),
                             dict(pairs=1,standard=0,tied=0,hour=0)]))
        rows[1] = record(1,["a","d","d"],["b","c","d","e"])
        rows.append(record(4,["e"],[]))
        stats = study.summary(reversed(rows),5)
        self.assertEqual(stats["by_order"], [
            dict(pairs=2,standard=2,tied=0,hour=1),
            dict(pairs=1,standard=0,tied=1,hour=1)])
        self.assertEqual(stats["both"],3)
        with self.assertRaises(ValueError):
            study.summary(rows+rows,5)

    def test_alternating_order_and_no_backfill(self):
        calls = []
        adapter = SimpleNamespace(name="Breaking World News",query="q")
        adapter._fetch_rss_fallback = lambda error: calls.append(adapter.query) or []
        with TemporaryDirectory() as tmp, patch.object(study,"ROOT",Path(tmp)), patch.object(
                study,"news_sources",return_value=[adapter]), patch.object(study,"utc_now") as clock:
            for i in (0,1):
                clock.return_value = study.START+i*study.STEP
                adapter.query="q"
                study.capture(i)
                study.capture(i)
            study.capture(2)
            self.assertEqual(calls,["q","q when:1h","q when:1h","q"])

    def test_only_closed_intervals_can_be_missed(self):
        from finance_ai.world_news_report import closed_slots
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for offset, missed in ((-1,0),(0,0),(599,0),(600,1),(86401,144)):
                n, stats = closed_slots(root, study.START+timedelta(seconds=offset))
                self.assertEqual((n,stats["missed"]), (missed,missed))
