import json
from unittest import TestCase
from finance_ai.headline_timing_audit import audit
from finance_ai.timeutils import parse_timestamp


class AuditTests(TestCase):
    calendar = [dict(date='2026-12-17',open='09:30',close='13:00'),
                dict(date='2026-12-18',open='09:30',close='16:00')]
    now = parse_timestamp('2026-12-18T22:00:00Z')
    row = dict(symbol='ABC',policy='a',created='2026-12-17T13:00:00Z',
               observed='2026-12-17T14:14:00Z',recorded='2026-12-17T14:15:00Z',
               session='2026-12-17',closing='2026-12-17T18:00:00Z',excess=None,evidence=None)

    def test_buffer_and_duplicate(self):
        duplicate = dict(self.row,session='duplicate')
        self.assertEqual(audit([duplicate,self.row],self.calendar,self.now)[0]['lead_minutes'],15)
        for rows in [[duplicate],[self.row,self.row],[dict(self.row,recorded='2026-12-17T14:15:01Z')],
                     [dict(self.row,observed='2026-12-17T14:16:00Z')]]:
            with self.assertRaises(ValueError):
                audit(rows,self.calendar,self.now)

    def test_early_close_and_costs(self):
        evidence = dict(checked='2026-12-17T18:16:00Z',bars=dict(ABC=dict(o=100,c=110),SPY=dict(o=50,c=51)))
        row = dict(self.row,evidence=json.dumps(evidence),excess=1.1*999/1001-1.02)
        self.assertTrue(audit([row],self.calendar,self.now)[0]['scored'])
        for change in [dict(excess=.08),dict(evidence=None),dict(session='duplicate'),
                       dict(evidence=json.dumps(dict(evidence,checked='2026-12-17T18:15:59Z')))]:
            with self.assertRaises(ValueError):
                audit([dict(row,**change)],self.calendar,self.now)
