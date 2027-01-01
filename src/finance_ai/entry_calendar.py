"""One-time local calendar export. No broker or calendar API access."""
from datetime import timedelta, timezone

from .timeutils import parse_timestamp


def reminder(next_open, plan, now):
    opened = parse_timestamp(next_open)
    if opened is None:
        return None
    start = opened + timedelta(minutes=plan["entry_window_start_minutes_after_open"])
    end = opened + timedelta(minutes=plan["entry_window_end_minutes_after_open"])
    if now >= start or end <= start:
        return None

    def stamp(value):
        return value.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Finance AI//Paper trial//EN",
        "BEGIN:VEVENT", f"UID:paper-{stamp(start)}@finance-ai.invalid",
        f"DTSTAMP:{stamp(now)}", f"DTSTART:{stamp(start)}", f"DTEND:{stamp(end)}",
        "SUMMARY:Finance AI paper entry window",
        "DESCRIPTION:Keep the PC awake and signed in. Check the paper dashboard.",
        "TRANSP:TRANSPARENT",
    ]
    if now < start - timedelta(minutes=15):
        lines.extend(["BEGIN:VALARM", "ACTION:DISPLAY", "TRIGGER:-PT15M",
                      "DESCRIPTION:Check the paper trader and keep the PC awake.",
                      "END:VALARM"])
    return ("\r\n".join(lines + ["END:VEVENT", "END:VCALENDAR", ""])).encode("ascii")
