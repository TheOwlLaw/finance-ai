from datetime import timedelta
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from finance_ai.trial_monitor import runtime_snapshot, utc_now


class WorkerProgress(TestCase):
    def snapshot(self,events,output_age=0):
        now=utc_now()
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            logs=root/"logs"
            logs.mkdir()
            output=logs/"paper.log"
            output.write_text(json.dumps({"paper":{"status":"ok"}}))
            stamp=now.timestamp()-output_age
            os.utime(output,(stamp,stamp))
            progress=logs/"paper.err.log"
            progress.write_text(chr(10).join(json.dumps(dict(runtime_stage=k,
                observed_at=(now-timedelta(seconds=age)).isoformat())) for k,age in events))
            session=logs/"session.json"
            session.write_text(json.dumps(dict(project=tmp,process_id=9,stdout=str(output),
                stderr=str(progress),started_at_utc=(now-timedelta(hours=1)).isoformat())))
            return runtime_snapshot(session,root,now,probe=lambda *_:dict(alive=True))

    def test_synced_log_does_not_refresh_cycle(self):
        r=self.snapshot([("cycle_complete",500),("prospective_trial",10)])
        self.assertEqual(r["status"],"cycle_delayed")
        self.assertEqual(r["trial_attempt_age_seconds"],10)

    def test_stale_output_is_not_refreshed_by_stage(self):
        self.assertEqual(self.snapshot([("cycle_complete",10)],500)["status"],"cycle_delayed")

    def test_previous_process_and_future(self):
        self.assertEqual(self.snapshot([("cycle_complete",4000)])["status"],"unverified")
        self.assertEqual(self.snapshot([("cycle_complete",-60)])["status"],"unknown")

    def test_latest_paper_attempt(self):
        r=self.snapshot([("prospective_trial",180),("prospective_trial",40),("cycle_complete",30)])
        self.assertEqual(r["status"],"running")
        self.assertEqual(r["trial_attempt_age_seconds"],40)
