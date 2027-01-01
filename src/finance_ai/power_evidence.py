"""Local power evidence for the paper dashboard. Never writes event details."""
from datetime import datetime, timedelta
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


def transitions(xml):
    """Pair adjacent Modern Standby events in Windows newest-first output."""
    result = {"standby": [], "boots": [], "jumps": []}
    pending = None
    for event in reversed(list(ElementTree.fromstring(xml))):
        system = event.find("./{*}System")
        try:
            code = system.findtext("{*}EventID")
            stamp = datetime.fromisoformat(system.find("{*}TimeCreated").attrib["SystemTime"].replace("Z", "+00:00"))
            if not stamp.tzinfo:
                raise ValueError("Missing timezone")
        except (KeyError, AttributeError, ValueError):
            pending = None
            continue
        key = event.findtext("./{*}EventData/{*}Data[@Name='ScenarioInstanceIdV2']")
        if code == "1":
            fields = {d.get("Name"): d.text for d in event.findall("./{*}EventData/{*}Data")}
            try:
                old, new = (datetime.fromisoformat(fields[name].replace("Z", "+00:00"))
                            for name in ("OldTime", "NewTime"))
                if old.tzinfo and new.tzinfo and (new - old).total_seconds() >= 60:
                    result["jumps"].append((old, new))
                    pending = None
            except (KeyError, AttributeError, ValueError):
                pending = None
            continue
        if code == "12":
            result["boots"].append(stamp)
        if code == "507" and pending and key == pending[0] and pending[1] < stamp:
            result["standby"].append((pending[1], stamp))
        pending = (key, stamp) if code == "506" and key else None
    return result


def local_transitions():
    query = ("*[System[(Provider[@Name='Microsoft-Windows-Kernel-Power'] and (EventID=506 or EventID=507))"
             " or (Provider[@Name='Microsoft-Windows-Kernel-General'] and (EventID=12 or EventID=13 or EventID=1))]]")
    return _read(query, transitions)


def local_sleep():
    return _read("*[System[Provider[@Name='Microsoft-Windows-Power-Troubleshooter'] and EventID=1]]", spans)


def _read(query, parse):
    if os.name != "nt":
        return None
    try:
        command = Path(os.environ["SystemRoot"]) / "System32" / "wevtutil.exe"
        xml = subprocess.check_output(
            [str(command), "qe", "System", "/q:" + query, "/c:256", "/rd:true", "/f:xml", "/e:Events"],
            timeout=8, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        return parse(xml)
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

def sleep_minutes(intervals, start, end):
    """Union of recorded sleep intervals clipped to the observation delay."""
    if intervals is None or start is None or end is None or end < start:
        return None
    cursor = start
    seconds = 0
    for a, b in sorted(intervals):
        left, right = max(a, cursor), min(b, end)
        if left < right:
            seconds += (right - left).total_seconds()
            cursor = right
    return round(seconds / 60, 1)

def missing_hour_evidence(hours, sleep, events):
    """Keep clock corrections separate from power events, allowing overlap."""
    from .sleep_coverage import coverage
    from collections import Counter
    result = []
    for label, spans in (("Sleep", sleep), ("Standby", events.get("standby") if events else None),
                         ("Forward clock adjustment", events.get("jumps") if events else None)):
        if spans is None:
            continue
        counts = Counter(coverage(t, t+timedelta(hours=1), spans) for t in hours)
        result.append({"Local evidence": label, "Full hours": counts["fully_asleep"],
                       "Partial hours": counts["partial_sleep"]})
    return result
