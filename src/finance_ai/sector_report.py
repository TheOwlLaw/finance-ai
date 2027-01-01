"""Offline readout for the one-session semiconductor forecast."""
from datetime import timedelta
from math import isfinite

from .afternoon_breadth import load
from .insider_experiment import daily_prices
from .leadership_forward import stamp
from .strategy_experiment import digest
from .timeutils import parse_timestamp, utc_now

PIN = "3940a383602766a0ef86a4d9fa2b21e83f8dbb0229514f21ad2b8f1a57fc294d"


def snapshot(root, now):
    call = load(root/"analysis/sector_event_dec24.json")
    if digest(call) != PIN:
        raise ValueError("Forecast changed")
    day = call["day"]
    due = stamp(day, "close") + timedelta(minutes=16)
    result = dict(threshold=call["median_pp"], due=due, gap=None)
    path = root/"research_runs/chip-sector-v1/outcome.json"
    if now < due or not path.exists():
        return result
    outcome = load(path)
    if outcome["registration"] != PIN or not due <= parse_timestamp(outcome["checked"]) <= now:
        raise ValueError("Invalid measurement")
    def move(symbol):
        prices = daily_prices(outcome["raw"][symbol])
        if list(prices) != [day["date"]]:
            raise ValueError("Wrong session")
        bar = prices[day["date"]]
        return bar["c"]/bar["o"]-1
    gap = 100*abs(move("SOXX")-move("SPY"))
    if not isfinite(gap):
        raise ValueError("Invalid gap")
    return dict(result, gap=gap, passed=gap > result["threshold"])


def render_sector(root):
    import streamlit as st
    with st.expander("Chip export headlines vs comparison days"):
        from analysis import chip_daily
        st.caption("December 30 to January 28 · Did the absolute SOXX vs SPY return gap exceed its previous 20-session median? The first search between 8:45 and 9:15 am Eastern determines the group.")
        try:
            stats = chip_daily.cycle(root,load(root/chip_daily.ROOT/"calendar.json"))
            for col,key,label in zip(st.columns(2),("headline","no hit"),("Fresh headlines","No fresh match")):
                hits,n = stats[key]
                col.metric(label,f"{hits} of {n}" if n else "Awaiting results")
            st.caption(f"{stats['pending']} pending · {stats['missed']} missed · {stats['unusable']} unusable. A search can miss real news. This test does not predict direction or submit trades.")
        except (OSError,ValueError,KeyError,TypeError,AttributeError):
            st.caption("No verified daily comparison available.")
    with st.expander("Overnight rotation vs holding SPY"):
        from analysis.chip_overnight import report as overnight
        st.caption("December 30 to January 28 · The same premarket choices are held overnight. Trade only on changes. Adjusted opening prices and a modeled final sale at the latest close include 10 basis points per fill. Spreads are excluded.")
        try:
            result = overnight(root)
            if result is None:
                st.caption("Waiting for verified closing prices.")
            else:
                st.dataframe(result["rows"],hide_index=True,width="stretch")
                if result["cases"]:
                    st.caption(f"News rule minus trend alone was {result['gross']:+.3f} percentage points before costs and {result['net']:+.3f} after costs. Modeled trading costs changed the gap by {result['cost_effect']:+.3f} points.")
                    st.markdown("**Does the result depend on a single decision?**")
                    st.caption("Each row follows trend instead of news on just that date, then replays the remaining decisions and trading costs. Positive gaps mean the revised rule led.")
                    st.dataframe(result["cases"],hide_index=True,width="stretch")
                else:
                    st.caption("No decisions differed yet, so the effect of news cannot be measured.")
                st.caption(f"Through {result['end']} · {result['sessions']} sessions · {result['switches']} days with different picks · {result['missing']} missing or unusable searches. Missing days carry the prior holding or initial cash.")
            st.caption("Research simulation only. No orders submitted.")
        except (OSError,ValueError,KeyError,TypeError,AttributeError):
            st.warning("Could not verify the overnight return comparison.")
    with st.expander("Does switching to SPY on chip news help?"):
        st.caption("Intraday SPY pays two modeled costs each day. In 124 historical 20-session periods, trading SPY from open to close each day trailed holding SPY by a median 4.65 percentage points at 10 basis points per fill. The historical test used daily prices without spreads.")
        from analysis.chip_rotation import report as rotation
        st.caption("Simulated intraday returns from 9:35 am Eastern to five seconds before close. The stronger fund over 20 sessions is the baseline. The news rule holds SPY on fresh headline days. Both pay the spread and 10 basis points per fill.")
        try:
            data = rotation(root)
            results = data["results"]
            if results:
                for col,k,label in zip(st.columns(3),("strategy","trend","spy"),("News rule","Trend alone","Intraday SPY")):
                    col.metric(label,f"{results[k]:+.3f}%")
                st.caption(f"Compounded across {results['measured']} measured sessions. News changed the selection on {results['changed']} days.")
            else:
                st.caption("No measured returns yet.")
            st.caption(f"{data['pending']} pending · {data['missing']} failed quote checks. Excludes overnight returns. No orders submitted.")
        except (OSError,ValueError,KeyError,TypeError,AttributeError):
            st.warning("Could not verify the sector rotation comparison.")
    with st.expander("Chip export news · December 29"):
        from analysis.chip_attention_dec29 import CALL, ROOT, PIN as pin29, outcome
        try:
            call = load(root/CALL)
            if digest(call)!=pin29:
                raise ValueError("Changed registration")
            st.write(f"Forecast · Absolute SOXX versus SPY open-to-close difference above {call['median_pp']:.4f} percentage points.")
            st.caption("Threshold uses the previous 20 sessions. A single headline prompted this test. It predicts move size only and submits no orders.")
            st.caption("Historical context · In 2016 through December 17, 2026, this gap exceeded its rolling median on 1,358 of 2,714 full sessions (50.0%). One success would provide little evidence that the headline improved the prediction.")
            path = root/ROOT/"outcome.json"
            if path.exists():
                result = outcome(load(path),call,utc_now())
                st.metric("Absolute gap (pp)",f"{result['gap_pp']:.4f}")
                st.write("Forecast correct" if result["above"] else "Forecast missed")
            else:
                st.caption("Awaiting verified closing prices · Eligible December 29 after 4:16 pm Eastern.")
        except (OSError,ValueError,TypeError,KeyError,AttributeError):
            st.warning("Could not verify the December 29 forecast.")
    with st.expander("Chip export news · December 24"):
        now = utc_now()
        try:
            data = snapshot(root, now)
        except (OSError, ValueError, TypeError, KeyError, ArithmeticError, AttributeError):
            st.warning("Unable to verify the semiconductor forecast.")
            return
        st.write(f"Forecast  ·  SOXX and SPY open-to-close returns will differ by more than "
                 f"{data['threshold']:.4f} percentage points in either direction.")
        st.caption("Only 2 of 22 shortened sessions from 2016 through December 17, 2026 "
                   "exceeded this gap. Those sessions include five December 24 dates, all below "
                   "the threshold. This small sample includes days without policy news.")
        if data["gap"] is None:
            st.caption("Waiting for closing prices." if now >= data["due"] else
                       data["due"].strftime("Measurement due %b %d at %H:%M %Z"))
        else:
            st.metric("Absolute difference in percentage points", f"{data['gap']:.4f}")
            st.write("Forecast correct" if data["passed"] else "Forecast missed")
        st.caption("This test measures the size of the move. It generates no orders.")
