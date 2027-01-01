from datetime import timedelta

from .timeutils import isoformat, parse_timestamp


def interruptions(connection, now):
    """Group consecutive failed checks observed within the last six hours."""
    rows = connection.execute("""
        SELECT provider, completed_at, status, error FROM ingestion_runs
        WHERE completed_at BETWEEN ? AND ? AND status != 'running'
        ORDER BY completed_at, id
    """, (isoformat(now - timedelta(hours=6)), isoformat(now)))
    pending = {}
    events = []
    for provider, stamp, status, error in rows:
        when = parse_timestamp(stamp)
        if not when:
            continue
        if status == "ok":
            event = pending.pop(provider, None)
            if event is not None:
                event["end"] = when
            continue
        if provider not in pending:
            reason = "Rate limited" if "429" in (error or "") else (
                "Not found" if "404" in (error or "") else "Check failed")
            pending[provider] = dict(provider=provider, start=when, end=None,
                                     reason=reason, failures=0)
            events.append(pending[provider])
        pending[provider]["failures"] += 1
    return events[::-1]
