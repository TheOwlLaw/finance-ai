"""Read-only local sizing or Linux host headroom snapshot. No network access."""
import argparse
import json
from pathlib import Path
import shutil
import stat

ROOT = Path(__file__).resolve().parents[2]
AREAS = ("data", "logs", "research_runs", "backups")
MIB = 1024**2


def size(path):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(path, "is_junction", lambda: False)():
        raise ValueError("Linked storage requires a separate capacity review")
    if stat.S_ISREG(info.st_mode):
        return info.st_size
    if not stat.S_ISDIR(info.st_mode):
        raise ValueError("Unexpected storage type")
    return sum(size(child) for child in path.iterdir())


def inspect(root, host=False, meminfo=Path("/proc/meminfo")):
    sizes = {name: size(root / name) for name in AREAS}
    # Reserve a second full data copy for a local restore rehearsal.
    reserve = sizes["data"] + 5 * 1024 * MIB
    report = dict(bytes_by_area=sizes, total_bytes=sum(sizes.values()),
                  restore_and_growth_reserve_bytes=reserve,
                  planned_storage_bytes=sum(sizes.values()) + reserve)
    if host:
        device = root.stat().st_dev
        if any((root / name).stat().st_dev != device for name in AREAS):
            raise ValueError("Expected one filesystem")
        available, = [int(line.split()[1]) * 1024 for line in meminfo.read_text().splitlines()
                      if line.startswith("MemAvailable:") and line.endswith(" kB")]
        free = shutil.disk_usage(root).free
        report.update(free_bytes=free, available_memory_bytes=available,
                      disk_headroom=free >= reserve, memory_headroom=available >= 512 * MIB)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", action="store_true", help="Check a populated Linux VM")
    args = parser.parse_args()
    result = inspect(ROOT, args.host)
    print(json.dumps(result, indent=2))
    if args.host and not (result["disk_headroom"] and result["memory_headroom"]):
        raise SystemExit(1)
