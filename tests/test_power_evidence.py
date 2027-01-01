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

class TransitionTests(TestCase):
    def test_adjacency_and_matching_identifiers(self):
        from finance_ai.power_evidence import transitions

        def event(code, minute, key="1"):
            return (f'<Event><System><EventID>{code}</EventID>'
                    f'<TimeCreated SystemTime="2026-12-22T14:{minute}:00Z"/></System>'
                    f'<EventData><Data Name="ScenarioInstanceIdV2">{key}</Data></EventData></Event>')

        def parse(*events):
            return transitions('<Events xmlns="urn:test">' + ''.join(reversed(events)) + '</Events>')

        enter, leave = event(506, 37), event(507, 40)
        result = parse(event(12, 36), enter, leave)
        self.assertEqual(len(result["boots"]), 1)
        self.assertEqual(len(result["standby"]), 1)
        self.assertEqual(result["standby"][0][1] - result["standby"][0][0], timedelta(minutes=3))
        for events in [(enter, event(507, 40, "2")), (enter, event(12, 38), leave),
                       (enter, event(13, 38), leave), (enter,), (leave,), (leave, enter),
                       (event(506, 37, ""), event(507, 40, ""))]:
            self.assertEqual(parse(*events)["standby"], [])

    def test_clock_changes_are_separate_from_sleep(self):
        from finance_ai.power_evidence import transitions
        for minute, count in [(34, 1), (35, 0), (36, 0)]:
            result = transitions(f"""<Events><Event><System><EventID>1</EventID>
                <TimeCreated SystemTime="2026-12-23T14:35:45Z"/></System><EventData>
                <Data Name="OldTime">2026-12-23T14:{minute}:00Z</Data>
                <Data Name="NewTime">2026-12-23T14:35:45Z</Data>
                </EventData></Event></Events>""")
            self.assertEqual(len(result["jumps"]), count)
            self.assertEqual(result["standby"], [])

class DelayTests(TestCase):
    def test_overlapping_records_and_window_edges(self):
        from finance_ai.power_evidence import sleep_minutes
        start = datetime(2026, 12, 17, tzinfo=timezone.utc)
        def at(m):
            return start + timedelta(minutes=m)
        intervals = [(at(8), at(20)), (at(-1), at(4)), (at(1), at(6)), (at(3), at(2))]
        self.assertEqual(sleep_minutes(intervals, start, at(10)), 8)
        self.assertEqual(sleep_minutes([], start, at(10)), 0)
        self.assertIsNone(sleep_minutes(None, start, at(10)))
        self.assertIsNone(sleep_minutes(intervals, at(10), start))


class MissingHours(TestCase):
    def test_distinct_overlapping_causes(self):
        from finance_ai.power_evidence import missing_hour_evidence
        t = datetime(2026,12,29,tzinfo=timezone.utc)
        h = timedelta(hours=1)
        events = {"jumps":[(t,t+h/2),(t+h/2,t+1.5*h)],"standby":[(t+h,t+2*h)]}
        rows = missing_hour_evidence([t,t+h],None,events)
        self.assertEqual([(r["Full hours"],r["Partial hours"]) for r in rows],[(1,0),(1,1)])
        self.assertEqual(missing_hour_evidence([t],None,None),[])
