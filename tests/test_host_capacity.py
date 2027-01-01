from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from deploy.private import capacity


class CapacityTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for area in capacity.AREAS:
            (self.root / area).mkdir()
        (self.root / "data" / "ledger").write_bytes(b"123")

    def test_local_includes_restore(self):
        report = capacity.inspect(self.root)
        self.assertEqual(report["total_bytes"], 3)
        self.assertEqual(report["planned_storage_bytes"], 6 + 5 * 1024**3)

    @patch.object(capacity.shutil, "disk_usage")
    def test_host_thresholds(self, disk):
        mem = self.root / "meminfo"
        for delta in (-1, 0):
            mem.write_text(f"MemAvailable: {524288 + delta} kB\n")
            disk.return_value.free = 3 + 5 * 1024**3 + delta
            report = capacity.inspect(self.root, True, mem)
            self.assertEqual(report["disk_headroom"], delta == 0)
            self.assertEqual(report["memory_headroom"], delta == 0)

    def test_missing_area_fails(self):
        (self.root / "logs").rmdir()
        with self.assertRaises(FileNotFoundError):
            capacity.inspect(self.root)
