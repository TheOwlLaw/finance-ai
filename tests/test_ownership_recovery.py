from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from analysis import ownership_recovery as recovery, xrn_quotes, glng_pair, fairfax
from finance_ai.timeutils import parse_timestamp


class RecoveryTests(TestCase):
    def test_grace_period_and_latest_cumulative_file(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/"last.json"
            end = xrn_quotes.EXIT
            points = [(xrn_quotes.ENTRY,Path(folder)/"first.json"),(end,path)]
            self.assertFalse(recovery.due(points,end+timedelta(minutes=31)))
            self.assertTrue(recovery.due(points,end+timedelta(minutes=32)))
            path.touch()
            self.assertFalse(recovery.due(points,end+timedelta(days=1)))

    def test_archived_entry_does_not_hide_missing_exit(self):
        with TemporaryDirectory() as folder, patch.object(xrn_quotes,"ROOT",Path(folder)), patch.object(
                xrn_quotes,"refresh",return_value={"status":"complete"}) as check:
            (Path(folder)/xrn_quotes.ENTRY.strftime("%Y%m%d-%H%M.json")).touch()
            self.assertEqual(recovery.quotes(xrn_quotes,xrn_quotes.EXIT),"no action")
            check.assert_not_called()
            self.assertEqual(recovery.quotes(xrn_quotes,xrn_quotes.EXIT+timedelta(hours=1)),"complete")
            check.assert_called_once()

    def test_recover_after_outage_and_stop_at_expiry(self):
        with TemporaryDirectory() as folder, patch.object(glng_pair,"NAME",folder), patch.object(
                fairfax,"NAME",folder), patch.object(xrn_quotes,"ROOT",Path(folder)), patch.object(
                glng_pair,"refresh",side_effect=ValueError), patch.object(
                fairfax,"refresh",return_value={"status":"complete"}), patch.object(
                xrn_quotes,"refresh",return_value={"status":"missing"}) as check:
            self.assertEqual(recovery.recover(parse_timestamp("2027-01-06T20:00:00Z")),
                             {"analysis.glng_pair":"ValueError","analysis.fairfax":"complete",
                              "analysis.xrn_quotes":"missing"})
            self.assertEqual(recovery.recover(parse_timestamp("2027-01-13T00:00:00Z")), {})
            check.assert_called_once()
