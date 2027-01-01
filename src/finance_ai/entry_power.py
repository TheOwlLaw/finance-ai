"""Read-only Windows power and local paper wake helper observations."""
import ctypes
import os
from pathlib import Path
from datetime import timedelta
from .timeutils import parse_timestamp


def plugged_in():
    # SYSTEM_POWER_STATUS starts with ACLineStatus, followed by 11 bytes.
    status = (ctypes.c_uint32 * 3)()
    if not ctypes.WinDLL("kernel32").GetSystemPowerStatus(ctypes.byref(status)):
        return None
    return {0:False,1:True}.get(status[0] & 255)


def describe(opening,now,ac,lines):
    start = opening-timedelta(minutes=10)
    end = opening+timedelta(minutes=20)
    if now>=end:
        return None
    if ac is False:
        return True,"This PC is on battery. Windows skips or stops the scheduled paper wake on battery. Connect AC power and stay signed in."
    if ac is None:
        return True,"AC power could not be verified. Keep this PC plugged in and signed in."
    if now<start:
        return False,"AC power connected. The one-time wake helper requires AC power and a signed-in session. Wake has not been confirmed."
    latest = None
    for line in lines:
        time,_,message = line.partition(" ")
        try:
            at = parse_timestamp(time)
            if at and start<=at<=now and (latest is None or at>=latest[0]):
                latest = at,message.strip()
        except (ValueError,TypeError):
            continue
    if latest and latest[1]=="System awake request active":
        return False,"AC power connected. Windows accepted the stay-awake request. Keep this PC signed in through entry."
    return True,"Stay-awake request unconfirmed. Keep this PC awake and signed in through entry."


def observation(next_open,now):
    if os.name!="nt" or not os.environ.get("LOCALAPPDATA"):
        return None
    opening = parse_timestamp(next_open)
    if opening!=parse_timestamp("2026-12-29T14:30Z"):
        return None
    helper = Path(os.environ["LOCALAPPDATA"])/"FinanceAI/services/paper-wake-20261229.py"
    if not helper.is_file():
        return None
    try:
        lines = helper.with_suffix(".log").read_text(encoding="utf8").splitlines()
    except (OSError,UnicodeError):
        lines = []
    return describe(opening,now,plugged_in(),lines)
