from datetime import datetime,timedelta,timezone
from unittest import TestCase
from analysis.entry_availability import availability


class Timing(TestCase):
    def setUp(self):
        t = datetime(2026,12,29,tzinfo=timezone.utc)
        self.times = [t+timedelta(seconds=i*100) for i in range(14)]

    def test_half_open_and_freezes(self):
        self.assertEqual(availability(self.times,[True]*14)["minimum"],6)
        result = availability(self.times,[True]*3+[False]*6+[True]*5)
        self.assertEqual(result["minimum"],0)
        self.assertEqual(result["max_gap_s"],700)

    def test_edges_and_alignment(self):
        self.assertEqual(availability(self.times,[False]*14)["minimum"],0)
        self.assertEqual(availability(self.times,[True]+[False]*13)["max_gap_s"],1300)
        for times in (self.times[:4],self.times[::-1],self.times*2):
            with self.assertRaises(ValueError):
                availability(times,[True]*len(times))
        with self.assertRaises(ValueError):
            availability(self.times,[True])

    def test_paused_windows_keep_the_original_anchor(self):
        from analysis.entry_availability import healthy_windows
        windows = list(healthy_windows(self.times,[False]*7+[True]*7,600))
        self.assertEqual(windows[:3],[(),(),(580,)])
        self.assertEqual(windows[-1],(40,140,240,340,440,540))
        self.assertEqual(len(windows),12)

    def test_later_open_cycle_does_not_change_premarket_sample(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        import json
        from analysis.entry_availability import aligned
        with TemporaryDirectory() as tmp:
            err,out = Path(tmp)/"err",Path(tmp)/"out"
            err.write_text("".join(json.dumps(dict(runtime_stage=s,observed_at=t.isoformat()))+"\n"
                           for t in self.times[:2] for s in ("ingestion","prospective_trial","cycle_complete")))
            out.write_text("".join(json.dumps(dict(paper=dict(status="ok"),
                           health=dict(providers_ok=True,execution_frozen=False),
                           prospective_trial=dict(status=s)))+"\n" for s in ("waiting_market_open","entered")))
            session = dict(stderr=err,stdout=out)
            self.assertEqual(aligned(session,self.times[0]),(self.times[:1],[True]))
            with self.assertRaises(ValueError):
                aligned(session)
