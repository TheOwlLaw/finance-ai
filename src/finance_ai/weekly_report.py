"""Offline scorecard for the three December 21 filing studies."""
from math import isclose, isfinite

from . import cluster_report, dal_report
from .timeutils import utc_now

NAME = "revision-pair-20261218"
FUNDS = ("DRI", "WGO", "SPY", "XLY")
PIN = "df132fe3ca14e7f83caa83964a013bee4459895206b385d43840a75169480a9e"


def score(days, prices, bps):
    def net(s, fee):
        return prices[s][days[-1]]["c"]/prices[s][days[0]]["o"]*(10000-fee)/(10000+fee)-1
    returns = {s:net(s,bps) for s in FUNDS}
    gaps = {s:returns["DRI"]-returns[s] for s in FUNDS[1:]}
    stress = {s:net("DRI",50)-returns[s] for s in FUNDS[1:]}
    return dict(returns=returns, excess=gaps, stress_excess=stress,
                passed=len(days)==5 and min(stress.values())>0)


def revision(root, now):
    return dal_report.comparison_snapshot(root, now, "analysis/revision_pair_registration.json",
                                          NAME, PIN, FUNDS, score)


def table(root, now):
    rows = []
    observed = {}
    for label, reader in (("DRI", revision), ("DAL", dal_report.snapshot),
                          ("CLNE + FMAO", cluster_report.snapshot)):
        row = {"Selection": label, "Through": "-", "Return": "-", "vs SPY": "-",
               "Worst stressed gap": "-", "Status": "Pending"}
        try:
            data = reader(root, now)
            n = data["completed"]
            if n < data["ready"]:
                row["Status"] = "Missing prices"
            elif n:
                value = data["basket"] if "basket" in data else data["returns"][label]
                spy = data["returns"]["SPY"]
                worst = min(data["stress_excess"], key=data["stress_excess"].get)
                gap = data["stress_excess"][worst]
                if not all(map(isfinite, [value, spy, *data["stress_excess"].values()])):
                    raise ValueError("Invalid return")
                if "session_parts" in data:
                    parts = data["session_parts"]
                    names = label.split(" + ")
                    gaps = [sum(parts[s][i] for s in names)/len(names)-parts["SPY"][i]
                            for i in (0,1)]
                    if not isclose(sum(gaps), value-spy, abs_tol=1e-10):
                        raise ValueError("Session changes disagree with price gap")
                    row["Market hours"] = f"{100*gaps[0]:+.3f} pp"
                    row["Overnight"] = f"{100*gaps[1]:+.3f} pp"
                peer = {"DRI": "XLY", "DAL": "JETS", "CLNE + FMAO": "IWM"}[label]
                if peer in data["returns"]:
                    benchmark = data["returns"][peer]
                    if not isfinite(benchmark):
                        raise ValueError("Invalid peer return")
                    row["Peer ETF"] = peer
                    row["Pick vs peer"] = f"{100*(value-benchmark):+.3f} pp"
                    row["Peer vs SPY"] = f"{100*(benchmark-spy):+.3f} pp"
                observed[label] = (data["through"], spy)
                if "delay_minutes" in data:
                    row["Check delay (min)"] = data["delay_minutes"]
                status = "In progress" if n < data["total"] else (
                    "Beat all under stress" if gap > 0 else "Did not beat all under stress")
                row.update({"Through": data["through"], "Return": f"{value:+.2%}",
                            "vs SPY": f"{100*(value-spy):+.2f} pp",
                            "Worst stressed gap": f"{100*gap:+.2f} pp vs {worst}", "Status": status})
        except (OSError, ValueError, KeyError, TypeError, AttributeError, ArithmeticError):
            row["Status"] = "Unverified"
        rows.append(row)
    if observed:
        day, spy = next(iter(observed.values()))
        if any(d != day or not isclose(v, spy, abs_tol=1e-9) for d,v in observed.values()):
            raise ValueError("Inconsistent benchmark")
    return rows


def quote_summary(root):
    from .afternoon_breadth import load
    from .strategy_experiment import digest
    registration = load(root/"analysis/revision_pair_registration.json")
    if digest(registration) != PIN:
        raise ValueError("Registration mismatch")
    for stage in ("complete", "entered"):
        path = root/"research_runs/filing-quotes-v2"/(stage+".json")
        if not path.exists():
            continue
        record = load(path)
        if (record["status"] != stage or record["feed"] != "sip" or
                record["calendar"] != digest(registration["calendar"])):
            raise ValueError("Invalid quote comparison")
        rows = []
        for key, name in (("XLY","DRI"), ("JETS","DAL"), ("IWM","CLNE + FMAO")):
            result = record["comparison"][key]
            failed = ", ".join(f"{ticker} {side}" for side,ticker,_ in result["failed"])
            gap = "-"
            if stage == "complete" and not failed:
                gap = f"{result['excess_bp']['SPY']:+.2f} bp"
            rows.append({"Selection": name, "Quote screen": failed or "Passed",
                         "Ask to bid vs SPY": gap})
        return stage, rows
    return "waiting", []


def render_week(root):
    import streamlit as st
    with st.expander("Filing studies | December 21 to 28, 2026"):
        st.caption("Five sessions from adjusted open to close. Simulated returns include 0.10% per trade. No orders.")
        try:
            st.dataframe(table(root, utc_now()), hide_index=True)
            st.caption("Pick vs peer and peer vs SPY add up to the SPY gap before rounding. "
                       "XLY tracks consumer discretionary stocks, JETS tracks airlines and IWM tracks small caps. "
                       "These comparisons use the same dates and costs as the picks.")
            st.caption("Market hours and overnight show contributions to the gap against SPY. "
                       "They use the original share quantities and equal cost rates. Overnight includes weekends and holidays. "
                       "Rounding can affect the sum.")
            st.caption("Delay measures time from 16 minutes after the latest session close "
                       "until the recorded check started. It can include PC downtime.")
        except ValueError:
            st.warning("Comparison withheld because session dates or SPY returns disagree.")
        st.caption("Worst stressed gap compares each selection with its strongest benchmark. "
                   "Costs rise to 0.50% for DRI and DAL and 1% for CLNE and FMAO. "
                   "Benchmarks remain at 0.10%. The two small stocks failed prior liquidity checks.")
        st.write("Darden raised the low end of its earnings outlook while Winnebago cut its range. "
                 "DRI must beat WGO, XLY and SPY. DAL is compared with JETS and SPY. "
                 "The equal-weight insider basket is compared with IWM and SPY.")

        st.caption("Separate bid and ask check at 9:35 a.m. Eastern on entry and five minutes before closing on exit. "
                   "DRI and WGO exceeded the 0.15% spread limit on all five prior opening samples.")
        try:
            stage, checks = quote_summary(root)
            if checks:
                st.write("Entry quotes only" if stage == "entered" else "Entry and exit quotes")
                st.dataframe(checks, hide_index=True)
                st.caption("Named legs failed the quote screen. Raw price differences omit distributions and additional costs.")
            else:
                st.caption("Waiting for entry quotes.")
        except (OSError, ValueError, KeyError, TypeError, AttributeError, ArithmeticError):
            st.warning("Unable to verify the quote comparison.")
