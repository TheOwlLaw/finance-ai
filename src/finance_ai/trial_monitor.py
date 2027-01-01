"""Read-only process and cycle evidence for the local paper-trial dashboard."""
from __future__ import annotations

from datetime import datetime,timedelta,timezone
import json
import os
import sys
from pathlib import Path

from .timeutils import ensure_utc,parse_timestamp,utc_now


def verify_local_process(pid: int, expected_start: datetime) -> dict:
    if sys.platform.startswith('linux'):
        return verify_linux_process(pid, expected_start)
    if os.name!='nt':
        return {'alive':None,'reason':'Process verification is unavailable on this platform.'}
    import ctypes
    from ctypes import wintypes
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
    kernel.OpenProcess.restype=wintypes.HANDLE
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    kernel.GetExitCodeProcess.argtypes=[wintypes.HANDLE,ctypes.POINTER(wintypes.DWORD)]
    kernel.GetProcessTimes.argtypes=[wintypes.HANDLE]+[ctypes.POINTER(wintypes.FILETIME)]*4
    handle=kernel.OpenProcess(0x1000,False,pid)
    if not handle:
        error=ctypes.get_last_error()
        return {'alive':False if error in (87,1168) else None,'reason':f'Process query returned Windows error {error}.'}
    try:
        code=wintypes.DWORD()
        if not kernel.GetExitCodeProcess(handle,ctypes.byref(code)):
            return {'alive':None,'reason':'Process exit status could not be verified.'}
        if code.value!=259:
            return {'alive':False,'reason':'The saved process has exited.'}
        created,exited,cpu_kernel,cpu_user=(wintypes.FILETIME() for _ in range(4))
        if not kernel.GetProcessTimes(handle,*[ctypes.byref(v) for v in (created,exited,cpu_kernel,cpu_user)]):
            return {'alive':None,'reason':'Process identity could not be verified.'}
        ticks=(created.dwHighDateTime<<32)|created.dwLowDateTime
        actual=datetime(1601,1,1,tzinfo=timezone.utc)+timedelta(microseconds=ticks//10)
        if abs((actual-ensure_utc(expected_start)).total_seconds())>3:
            return {'alive':False,'reason':'The saved process ID belongs to a different process.'}
        return {'alive':True,'reason':'Process identity and exit status verified.'}
    finally:
        kernel.CloseHandle(handle)


def verify_linux_process(pid: int, expected_start: datetime, proc: Path = Path('/proc'), ticks: int | None = None) -> dict:
    """Check PID reuse and zombies using kernel start time, without signalling it."""
    if pid <= 0:
        return {'alive': False, 'reason': 'Invalid process ID.'}
    try:
        stat = (proc / str(pid) / 'stat').read_text()
        # comm is parenthesized and may itself contain spaces or parentheses.
        fields = stat[stat.rindex(')') + 2:].split()
        if fields[0] in ('Z', 'X'):
            return {'alive': False, 'reason': 'The saved process has exited.'}
        boot = next(int(line.split()[1]) for line in (proc / 'stat').read_text().splitlines() if line.startswith('btime '))
        hz = ticks if ticks is not None else os.sysconf('SC_CLK_TCK')
        actual = datetime.fromtimestamp(boot + int(fields[19]) / hz, timezone.utc)
        if abs((actual - ensure_utc(expected_start)).total_seconds()) > 3:
            return {'alive': False, 'reason': 'The saved process ID belongs to a different process.'}
        return {'alive': True, 'reason': 'Linux process identity and state verified.'}
    except FileNotFoundError:
        return {'alive': False, 'reason': 'The saved process no longer exists.'}
    except (OSError, ValueError, IndexError, StopIteration):
        return {'alive': None, 'reason': 'Linux process identity could not be verified.'}


def stage_times(path, started, current):
    """Read only worker progress events belonging to this process lifetime."""
    latest = {}
    checks = []
    with path.open("rb") as stream:
        stream.seek(0,2)
        stream.seek(max(0,stream.tell()-65536))
        lines = stream.read().splitlines()
    for line in reversed(lines):
        try:
            item = json.loads(line)
            stage = item.get("runtime_stage")
            if stage not in ("cycle_complete","prospective_trial"):
                continue
            stamp = parse_timestamp(item["observed_at"])
        except (TypeError, ValueError, KeyError, AttributeError):
            continue
        if not stamp or stamp < started-timedelta(seconds=3):
            continue
        if stamp > current+timedelta(seconds=3):
            raise ValueError("Worker progress timestamp is in the future.")
        latest.setdefault(stage, stamp)
        if stage == "prospective_trial" and len(checks) < 21 and (not checks or stamp != checks[-1]):
            if checks and stamp > checks[-1]:
                raise ValueError("Trial check clock moved backwards.")
            checks.append(stamp)
        if len(checks) >= 21 and "cycle_complete" in latest:
            break
    gaps = [(a-b).total_seconds() for a,b in zip(checks, checks[1:])]
    latest["check_intervals"] = len(gaps)
    latest["longest_interval_seconds"] = max(gaps, default=None)
    return latest


def runtime_snapshot(session_path: Path, project_root: Path, now: datetime | None=None, probe=verify_local_process) -> dict:
    current=ensure_utc(now or utc_now())
    result={'status':'unknown','alive':None,'cycle':None,'cycle_age_seconds':None,'reason':'No runtime session record is available.'}
    if not session_path.exists(): return result
    try:
        metadata=json.loads(session_path.read_text(encoding='utf-8-sig'))
        started=parse_timestamp(metadata['started_at_utc'])
        pid=int(metadata['process_id'])
        root=project_root.resolve()
        output=Path(metadata['stdout']).resolve()
        if started is None or pid<=0 or Path(metadata['project']).resolve()!=root or not output.is_relative_to(root/'logs'):
            raise ValueError('Runtime session metadata is inconsistent with this project.')
        identity=probe(pid,started)
        result.update(identity)
        if identity['alive'] is False:
            result['status']='stopped'
            return result
        if not output.exists():
            result.update(status='waiting_first_cycle',reason='The process has not written a completed cycle yet.')
            return result
        with output.open('rb') as source:
            source.seek(0,2); size=source.tell(); source.seek(max(0,size-65536))
            tail=source.read().decode('utf-8',errors='replace').splitlines()
        if not tail:
            result.update(status='waiting_first_cycle',reason='The process has not written a completed cycle yet.')
            return result
        cycle=json.loads(tail[-1])
        if not isinstance(cycle,dict) or not any(key in cycle for key in ('paper','prospective_trial')):
            raise ValueError('The latest runtime line is not a completed paper cycle.')
        completed=datetime.fromtimestamp(output.stat().st_mtime,timezone.utc)
        if completed > current+timedelta(seconds=3):
            raise ValueError("The cycle log timestamp is in the future.")
        if metadata.get("stderr"):
            progress = Path(metadata["stderr"]).resolve()
            if not progress.is_relative_to(root/"logs"):
                raise ValueError("Unexpected progress log path.")
            times = stage_times(progress,started,current)
            if "prospective_trial" in times:
                result["trial_attempt_age_seconds"] = max(0, (current-times["prospective_trial"]).total_seconds())
                result["check_intervals"] = times["check_intervals"]
                result["longest_interval_seconds"] = times["longest_interval_seconds"]
            if "cycle_complete" not in times:
                result.update(status="unverified",reason="No completed cycle timestamp for this worker.")
                return result
            completed = min(completed,times["cycle_complete"])
        age=(current-completed).total_seconds()
        result.update(cycle=cycle,cycle_age_seconds=age)
        if identity['alive'] is not True:
            result.update(status='unverified',reason='A cycle was logged, but the process identity could not be verified.')
        elif age>300:
            result.update(status='cycle_delayed',reason='The process is alive; its last completed cycle is more than five minutes old.')
        elif completed<started-timedelta(seconds=3):
            result.update(status="unverified",reason="This cycle predates the current worker.")
        else:
            result.update(status='running',reason='A matching process is alive and a recent cycle completed.')
        return result
    except (OSError,ValueError,KeyError,TypeError) as exc:
        result.update(status='unknown',reason=str(exc))
        return result



def provider_hold_detail(database_path):
    """Use the same latest completed checks as the automation gate."""
    import sqlite3
    from contextlib import closing

    uri = Path(database_path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        rows = db.execute("""SELECT p.provider, r.status FROM provider_state p
            LEFT JOIN ingestion_runs r ON r.id=(SELECT MAX(i.id) FROM ingestion_runs i
                WHERE i.provider=p.provider AND i.status!='running')
            WHERE p.active=1 ORDER BY p.provider""").fetchall()
    if not rows:
        return "No active data sources are recorded."
    failed = [name + " (" + (status or "no completed check") + ")"
              for name, status in rows if status != "ok"]
    if not failed:
        return "Source checks have recovered. Execution remains paused until the worker clears the hold."
    return "Latest unsuccessful source checks include " + ", ".join(failed) + "."
