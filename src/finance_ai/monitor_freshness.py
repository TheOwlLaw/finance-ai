"""Detect old local service reports without changing worker state."""
import json
from datetime import timedelta
from pathlib import Path
from .timeutils import parse_timestamp


def warning(root, now):
    path = Path(root)/"logs"/"local-watchdog-status.json"
    try:
        report = json.loads(path.read_text(encoding="utf-8-sig"))
        checked = parse_timestamp(report["checked_at"])
        if not checked or checked > now+timedelta(seconds=30):
            raise ValueError("Invalid clock")
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return "Cannot verify the local service monitor timestamp."
    if now-checked >= timedelta(minutes=10):
        return ("The local service monitor last reported at "+checked.strftime("%Y-%m-%d %H:%M UTC")+
                ". Automatic recovery may be unavailable. Individual collectors may still be running.")
    return None
