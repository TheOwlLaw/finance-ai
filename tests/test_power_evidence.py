from datetime import datetime, timedelta, timezone
from unittest import TestCase
from finance_ai.power_evidence import spans, overlap


class PowerTests(TestCase):
    def test_namespaced_pairs_only(self):
        xml = """<Events><Event xmlns="test"><EventData>
          <Data Name="SleepTime">2026-12-14T14:35:00.0000000Z</Data>
          <Data Name="WakeTime">2026-12-14T14:45:00.0000000Z</Data>
          </EventData></Event><Event><EventData>
          <Data Name="SleepTime">bad</Data></EventData></Event></Events>"""
        intervals = spans(xml)
        self.assertEqual(len(intervals), 1)
        start = datetime(2026, 12, 14, 8, 35, tzinfo=timezone(timedelta(hours=-6)))
        end = start + timedelta(minutes=10)
        self.assertEqual(overlap(intervals, start, end), "Full window")
        self.assertEqual(overlap(intervals, start, end+timedelta(minutes=1)), "Partial window")
        self.assertEqual(overlap(intervals, end, end+timedelta(minutes=1)), "No overlap found")

    def test_missing_or_reversed(self):
        self.assertEqual(overlap(None, None, None), "Unavailable")
        self.assertEqual(spans("""<Events><Event><EventData>
            <Data Name="SleepTime">2026-12-14T20:35:00Z</Data>
            <Data Name="WakeTime">2026-12-14T14:45:00Z</Data>
            </EventData></Event></Events>"""), [])
