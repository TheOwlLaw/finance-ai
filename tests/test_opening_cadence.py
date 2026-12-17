from contextlib import redirect_stdout
from datetime import timedelta
import io
import json
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch, Mock

from finance_ai.runtime import ContinuousRuntime, opening_delay
from finance_ai.timeutils import parse_timestamp


class CadenceTests(TestCase):
    opening = parse_timestamp('2026-12-16T09:30:00-05:00')

    def test_bounded_delay_and_window_edges(self):
        for seconds, delay in [(-301,60),(-300,16),(0,16),(900,16),(901,60)]:
            now = self.opening+timedelta(seconds=seconds)
            self.assertEqual(opening_delay(60,44,now,self.opening,15),delay)
        self.assertEqual(opening_delay(60,132,self.opening,self.opening,15),15)
        self.assertEqual(opening_delay(60,132,self.opening,None,15),60)
        self.assertEqual(opening_delay(15,132,self.opening,self.opening,15),15)

    def test_broker_calendar_on_restart_and_normal_wait_after_error(self):
        trial = SimpleNamespace(plan=dict(entry_window_end_minutes_after_open=15),_session_open=self.opening)
        runtime = ContinuousRuntime(Mock(),paper_trial=trial)
        runtime.run_once = Mock(side_effect=[
            dict(prospective_trial=dict(status='waiting_entry_window')),
            dict(prospective_trial=dict(status='error'))])
        output = io.StringIO()
        with redirect_stdout(output), patch('finance_ai.runtime.utc_now',return_value=self.opening), patch(
                'finance_ai.runtime.time.monotonic',side_effect=[1,45,61]), patch(
                'finance_ai.runtime.time.sleep',side_effect=[None,KeyboardInterrupt]) as sleep:
            with self.assertRaises(KeyboardInterrupt):
                runtime.serve(60)
        self.assertEqual([c.args[0] for c in sleep.call_args_list],[16,60])
        self.assertEqual(json.loads(output.getvalue().splitlines()[0])['cadence']['cycle_seconds'],44)
        self.assertEqual(runtime.run_once.call_count,2)

    def test_resume_and_backward_clock_jump(self):
        from finance_ai.runtime import wait_for_poll
        for offsets,expected in [([0,3600],[5]),([0,5,10,12],[5,5,2]),([0,-60,-55,-53],[5,5,2])]:
            times = [self.opening + timedelta(seconds=t) for t in offsets]
            with patch('finance_ai.runtime.utc_now',side_effect=times), patch('finance_ai.runtime.time.sleep') as sleep:
                wait_for_poll(12)
            self.assertEqual([c.args[0] for c in sleep.call_args_list],expected)
