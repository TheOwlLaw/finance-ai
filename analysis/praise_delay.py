"""Compare first regular-hours quotes after publication and receipt, without orders."""
from datetime import timedelta

from finance_ai.config import Settings
from finance_ai.executive_praise import review
from finance_ai.form4_forward import clients
from finance_ai.inventory_quotes import boundary
from finance_ai.leadership_forward import stamp
from finance_ai.timeutils import parse_timestamp, utc_now


def entry(day, known):
    return max(stamp(day, "open") + timedelta(minutes=5), known + timedelta(minutes=15))


def main():
    broker, market = clients()
    limits = dict(max_age_seconds=15, max_spread_bps=15, max_skew_seconds=5)
    for row in review(Settings.from_env().database_path):
        if row["symbol"] != "NVDA" or row["published"][:10] != "2026-12-17":
            continue
        day, = broker.calendar("2026-12-17", "2026-12-17")
        exit_time = stamp(day, "close") - timedelta(seconds=5)
        if utc_now() < exit_time + timedelta(minutes=16):
            raise ValueError("Incomplete session")
        symbols = ("NVDA", "SPY")
        last = boundary(market, exit_time, limits, symbols)
        for field in ("published", "observed"):
            when = entry(day, parse_timestamp(row[field]))
            if when >= exit_time:
                raise ValueError("Too late for intraday comparison")
            first = boundary(market, when, limits, symbols)
            moves = [100*(last[s]["bid"] / first[s]["ask"] * 9990/10010 - 1) for s in symbols]
            print(field, when.isoformat(), row["delay_minutes"], [round(x, 3) for x in moves],
                  round(moves[0]-moves[1], 3))


if __name__ == "__main__":
    main()
