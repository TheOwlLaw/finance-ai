from datetime import timedelta
from hashlib import sha256
from unittest import TestCase

from finance_ai.world_news_overlap import START, STEP, compare


def sample(slot, standard, hour):
    def hashes(names):
        return [sha256(name.encode()).hexdigest() for name in names]
    stamp = (START + slot * STEP).isoformat()
    return dict(slot=slot, anchor=stamp, end=stamp, query="q",
                hits=dict(standard=hashes(standard), hour=hashes(hour)))


class OverlapTests(TestCase):
    def test_fixed_followup_and_first_detection(self):
        records = [sample(1, ["late", "new"], []),
                   sample(0, ["old news", "same"], ["same", "late", "missing"]),
                   dict(sample(2, ["excluded"], []), error="timeout")]
        events = [(name, (START + timedelta(minutes=m)).isoformat()) for name, m in
                  [("OLD  news", 1), ("old news", -1), ("same", 0), ("missing", -1441),
                   ("late", 15), ("missing", 16), ("new", 23)]]
        early = compare(records[:2], events, START + 2*STEP)["first_detection"]
        self.assertEqual(early["standard"]["pending"], 1)
        result = compare(records, events, START + 3*STEP)
        self.assertEqual(result["valid_pairs"], 2)
        groups = result["first_detection"]
        self.assertEqual(groups["hour"], dict(already_recorded=0, later_within_15m=1,
                                               pending=0, unmatched_after_15m=1))
        self.assertEqual(groups["both"]["already_recorded"], 1)
        self.assertEqual(groups["standard"]["already_recorded"], 1)
        self.assertEqual(groups["standard"]["later_within_15m"], 1)
        self.assertEqual(sum(sum(row.values()) for row in groups.values()), 5)

    def test_unmatched_needs_polling_throughout_window(self):
        records = [sample(0, [], ["new"])]
        def poll(a, b):
            return START + timedelta(minutes=a), START + timedelta(minutes=b)
        polls = [poll(-1, 1), poll(4, 5), poll(9, 10), poll(10, 15), poll(1, 16)]
        result = compare(records, [], START + 2*STEP, polls)
        self.assertEqual(result["latest_poll_counts_5m"], [0, 1, 2])
        self.assertEqual(result["unmatched_with_full_polling"]["hour"], 0)
        polls.append(poll(1, 2))
        early = compare(records, [], START + STEP, polls)
        self.assertEqual(early["latest_poll_counts_5m"], [1, 1, 1])
        self.assertEqual(early["fully_polled_windows"], 0)
        result = compare(records, [], START + 2*STEP, polls)
        self.assertEqual(result["fully_polled_windows"], 1)
        self.assertEqual(result["unmatched_with_full_polling"]["hour"], 1)

    def test_database_filters_failed_empty_and_unrelated_polls(self):
        import sqlite3
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from contextlib import closing
        from finance_ai.afternoon_breadth import store
        from finance_ai.world_news_overlap import ROOT, audit
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ROOT).mkdir(parents=True)
            store(root / ROOT / "000.json", sample(0, [], ["new"]))
            database = root / "events.db"
            with closing(sqlite3.connect(database)) as db:
                db.execute("CREATE TABLE event_versions(title, retrieved_at)")
                db.execute("CREATE TABLE ingestion_runs(provider,status,records_seen,started_at,completed_at)")
                for minute, provider, status, count in [
                        (1, "Breaking World News", "ok", 1),
                        (6, "Breaking World News", "ok", 0),
                        (7, "Breaking World News", "failed", 5),
                        (8, "Other", "ok", 2),
                        (11, "Breaking World News", "ok", 5)]:
                    stamp = (START + timedelta(minutes=minute)).isoformat()
                    db.execute("INSERT INTO ingestion_runs VALUES (?,?,?,?,?)",
                               (provider, status, count, stamp, stamp))
                db.commit()
            result = audit(root, database, START + 2*STEP)
            self.assertEqual(result["latest_poll_counts_5m"], [1, 0, 1])
            self.assertEqual(result["fully_polled_windows"], 0)
