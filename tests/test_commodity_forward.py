from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from analysis import commodity_forward as study


class ForwardTests(TestCase):
    def test_sip_request_ends_at_early_close(self):
        day = dict(date="2026-12-24", close="13:00")
        market = Mock(feed="sip")
        names = ["SPY", "HYG", "IEI"]
        bars = {s: {day["date"]: {}} for s in names}
        with patch.object(study, "normalize_bars", return_value=([day["date"]], bars)):
            study.prices(market, [day], dict(symbols=["SPY"]))
        market.daily_bars_batch.assert_called_once_with(
            names, day["date"], "2026-12-24T13:00:00-05:00")

    def test_fixed_hold_and_daily_eligibility(self):
        days = list(range(45))
        calls = [dict(rotation="SPY", confirmed="DBC" if d in (0, 1, 23) else "SPY")
                 for d in days]
        rotation, switch = study.schedules(days, calls)
        self.assertEqual(list(rotation), [0, 21, 42])
        self.assertEqual(list(switch), [0, 21, 22, 23, 44])
        self.assertEqual(switch[21], ("SPY", False))

    def test_first_rebalance_and_costs(self):
        days = list(range(22))
        bars = {s: {d: {"o":1, "c":1} for d in days} for s in ("SPY","DBC")}
        bars["DBC"][21] = {"o":1.1, "c":.7}
        calls = [dict(rotation="DBC", confirmed="DBC" if i == 0 else "SPY") for i in days]
        result = study.score(days,bars,calls)
        self.assertAlmostEqual(result["10"]["challenger"], 1.1*(.999/1.001)**2-1)
        self.assertAlmostEqual(result["10"]["rotation"], .7*.999/1.001-1)
        self.assertLess(result["30"]["challenger"],result["10"]["challenger"])

    def test_recovery_cannot_pass_and_reuses_archive(self):
        reg = study.load(study.FILE)
        calendar = reg["calendar"]
        now = study.stamp(calendar[-1],"close")+study.timedelta(hours=1)
        broker = Mock()
        broker.calendar.return_value = calendar
        broker.clock.return_value = {"timestamp":now.isoformat()}
        def panel(market, cal, strategy):
            days = [d["date"] for d in cal]
            return days, {s:{d:dict(o=1,c=1) for d in days} for s in strategy["symbols"]+["HYG","IEI"]}
        with TemporaryDirectory() as folder, patch.object(study,"ROOT",study.Path(folder)), \
                patch.object(study,"utc_now",return_value=now), patch.object(study,"prices",side_effect=panel), \
                patch.object(study,"clients",return_value=(broker,Mock())) as clients:
            result = study.refresh()
            self.assertEqual(result["status"],"complete")
            self.assertEqual(len(result["late_inputs"]),62)
            self.assertEqual(result["late_reviews"]["rotation"],
                             [calendar[127+i]["date"] for i in (21, 42)])
            self.assertFalse(result["passed"])
            self.assertEqual(study.refresh(),result)
            clients.assert_called_once()
            self.assertEqual(result["through"],"2027-03-23")

    def test_dashboard_does_not_fetch_missing_sessions(self):
        day = study.load(study.FILE)["calendar"][127]
        now = study.stamp(day,"close")+study.timedelta(hours=1)
        with TemporaryDirectory() as folder, patch.object(study,"utc_now",return_value=now), \
                patch.object(study,"clients") as clients:
            result = study.refresh(read_only_root=folder)
            clients.assert_not_called()
            self.assertFalse((study.Path(folder)/study.ROOT).exists())
            self.assertEqual(result["missing_since"], day["date"])
            self.assertEqual(result["completed"], 0)

    def test_missing_at_open_is_already_late(self):
        trial = study.load(study.FILE)["calendar"][127:]
        with TemporaryDirectory() as folder, patch.object(study, "clients") as clients:
            for seconds, overdue in [(-1, False), (0, True)]:
                now = study.stamp(trial[1], "open") + study.timedelta(seconds=seconds)
                with patch.object(study, "utc_now", return_value=now):
                    result = study.refresh(read_only_root=folder)
                self.assertEqual(result["collection"], dict(
                    ready="2026-12-21 16:30", before="2026-12-22 09:30", overdue=overdue))
            clients.assert_not_called()

    def test_interrupted_save_and_duplicate_writer(self):
        with TemporaryDirectory() as folder:
            path = study.Path(folder)/"day.json"
            def crash(temp, record):
                temp.write_text("{")
                raise OSError("interrupted")
            with patch.object(study, "store", side_effect=crash):
                with self.assertRaises(OSError):
                    study.publish(path, {"sequence": 1})
            self.assertFalse(path.exists())
            study.publish(path, {"sequence": 2})
            study.publish(path, {"sequence": 3})
            self.assertEqual(study.load(path), {"sequence": 2})
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_missing_prior_record_is_not_regenerated(self):
        trial = study.load(study.FILE)["calendar"][127:]
        now = study.stamp(trial[1], "close")+study.timedelta(hours=1)
        with TemporaryDirectory() as folder, patch.object(study, "ROOT", study.Path(folder)), \
                patch.object(study, "utc_now", return_value=now), patch.object(study, "clients") as clients:
            study.publish(study.ROOT/(trial[1]["date"]+".json"), {"existing": True})
            with self.assertRaisesRegex(ValueError, "Gap"):
                study.refresh()
            clients.assert_not_called()
