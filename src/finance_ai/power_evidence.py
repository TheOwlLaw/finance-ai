"""Local power evidence for the paper dashboard. Never writes event details."""
from datetime import datetime
import os
from pathlib import Path
import subprocess
from xml.etree import ElementTree


def spans(xml):
    result = []
    for event in ElementTree.fromstring(xml):
        fields = {d.get("Name"): d.text for d in event.findall("./{*}EventData/{*}Data")}
        try:
            start, end = (datetime.fromisoformat(fields[key].replace("Z", "+00:00"))
                          for key in ("SleepTime", "WakeTime"))
        except (KeyError, AttributeError, ValueError):
            continue
        if start.tzinfo and end.tzinfo and start < end:
            result.append((start, end))
    return result


def local_sleep():
    if os.name != "nt":
        return None
    query = "*[System[Provider[@Name='Microsoft-Windows-Power-Troubleshooter'] and EventID=1]]"
    try:
        command = Path(os.environ["SystemRoot"]) / "System32" / "wevtutil.exe"
        xml = subprocess.check_output(
            [str(command), "qe", "System", "/q:" + query, "/c:256", "/rd:true", "/f:xml", "/e:Events"],
            timeout=8, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        return spans(xml)
    except (KeyError, OSError, subprocess.SubprocessError, ElementTree.ParseError):
        return None


def overlap(intervals, start, end):
    if intervals is None:
        return "Unavailable"
    if any(a <= start and b >= end for a, b in intervals):
        return "Full window"
    if any(a < end and b > start for a, b in intervals):
        return "Partial window"
    return "No overlap found"
