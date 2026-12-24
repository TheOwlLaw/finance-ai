import unittest
from finance_ai.target_screen import signals, summarize


class TargetScreenTests(unittest.TestCase):
    def test_available_before_open_only_and_first_per_issuer(self):
        plan = dict(issuers=['PFE'],names={'PFE':['Pfizer']})
        sessions = [dict(date=d,open='09:30') for d in ['2026-12-01','2026-12-02']]
        def story(i,t,verb):
            stamp = '2026-12-01T'+t+'Z'
            return dict(id=i, symbols=['PFE'], headline=f'Bank {verb} Pfizer Price Target',
                        created_at=stamp, updated_at=stamp)
        a = story(1,'08:15:00','Raises')
        b = story(2,'08:15:01','Cuts')
        c = story(3,'09:00:00','Raises')
        late = dict(a,updated_at='2026-12-01T14:15:01Z')
        self.assertFalse(signals([late],plan,sessions))
        calls = signals([c,b,a],plan,sessions)
        self.assertEqual(calls['2026-12-01','PFE'][2],'up')
        self.assertEqual(calls['2026-12-02','PFE'][2],'down')

    def test_shared_sessions_and_missing_bars(self):
        calls = {('1','A'):(None,'1','up'),('1','B'):(None,'2','down'),
                 ('2','A'):(None,'3','up')}
        flat = dict(o=100,c=100)
        prices = {'SPY':{'1':flat,'2':flat},'A':{'1':dict(o=100,c=101),'2':flat},'B':{'1':flat}}
        report = summarize(calls, prices)
        self.assertEqual(report['matched']['sessions'],1)
        self.assertAlmostEqual(report['matched']['gap_bp'],100*.999/1.001)
        self.assertLess(report['down']['mean_bp'],0)
        del prices['B']['1']
        with self.assertRaises(KeyError):
            summarize(calls, prices)

    def test_earlier_window_separates_publication_from_execution(self):
        plan = dict(issuers=["PFE"], names={"PFE": ["Pfizer"]})
        sessions = [dict(date=d, open="09:30") for d in ("2026-09-01", "2026-10-30", "2026-11-02")]
        def story(i, stamp):
            return dict(id=i, symbols=["PFE"], headline="Bank Cuts Pfizer Price Target",
                        created_at=stamp, updated_at=stamp)
        rows = [story(1, "2026-08-31T23:59:59Z"), story(2, "2026-09-01T00:00:00Z"),
                story(3, "2026-10-30T20:00:00Z"), story(4, "2026-11-01T00:00:00Z")]
        calls = signals(rows, plan, sessions, start="2026-09-01", end="2026-11-01")
        self.assertEqual(calls["2026-09-01", "PFE"][1], "2")
        self.assertEqual(calls["2026-11-02", "PFE"][1], "3")
        self.assertFalse(signals(rows[-1:], plan, sessions, start="2026-09-01", end="2026-11-01"))
