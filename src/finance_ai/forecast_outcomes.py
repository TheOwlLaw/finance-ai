"""Local forward research only. Read archived outcomes without calling the broker."""
from .afternoon_breadth import load
from .timeutils import parse_timestamp

FORECASTS = {
    "fxi": ("FXI ahead of SPY after a 0.10 pp hurdle", "2026-12-24T18:16:00Z", "net_excess_pp", "beat"),
    "targets": ("COST, DIS and WMT equally weighted vs SPY after costs", "2026-12-24T18:16:00Z", "net_excess_pp", "beat"),
    "lag": ("SPY ahead of DBC over 21 sessions", "2027-01-26T21:16:00Z", "spy_minus_dbc_pp", "correct"),
}


def archive(root, key):
    return root/"research_runs"/"forecast-outcomes"/(key+".json")


def validate(key, record, now):
    _, due, gap, hit = FORECASTS[key]
    if (record["key"] != key or record["status"] != "scored" or
            not parse_timestamp(due) <= parse_timestamp(record["checked"]) <= now):
        raise ValueError("Invalid forecast identity or measurement time")
    if key == "fxi":
        from analysis.truce_forecast import score
        result = score(record["raw"])
    elif key == "targets":
        from analysis.late_targets import PIN, score
        if record["source"] != PIN:
            raise ValueError("Wrong analyst basket registration")
        result = score(record["raw"])
    else:
        from analysis.leader_lag_forward import score
        result = score(record["raw"], record["sessions"])
    if any(record[k] != v for k,v in result.items()):
        raise ValueError("Stored score does not reproduce")
    return result[gap], result[hit]


def outcome(root, key, now):
    path = archive(root, key)
    if not path.exists():
        return None
    return validate(key, load(path), now)
