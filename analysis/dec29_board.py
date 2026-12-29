"""Local-only December 29 research board. No market or broker requests."""
from datetime import timedelta
from importlib import import_module
from math import isfinite
from finance_ai.timeutils import parse_timestamp

STUDIES = (
    ("named_purchases","Apple and Alphabet","21:06","Equal weights, net of costs"),
    ("ulcc_forward","ULCC","21:06","Individual stock, net of costs"),
    ("afternoon_context","Equal-weight S&P 500","21:06","RSP and SPY cross spreads"),
    ("news_exits","COST and LMT","21:06","Holding time comparison"),
    ("dbc_midday","DBC midday","21:11","Direction check only"),
    ("disclosed_outcome","Disclosure basket","21:16","Rejected allocations stay in cash"),
)


def describe(key,result,now,due):
    if key=="afternoon_context":
        result = result[0]
    status = result.get("status",result.get("Status","")).lower()
    if key=="dbc_midday" and result["pick"]=="Abstain":
        return "Abstained",None
    if key=="news_exits" and any(r["Quote check"]!="pass" for r in result["checks"]):
        return "Unpaired",None
    if status in ("pending","awaiting quotes","awaiting collector"):
        boundary = parse_timestamp(result["due"]) if result.get("due") else due
        if boundary is None or boundary>due:
            raise ValueError("Unexpected deadline")
        if now<boundary:
            return "Waiting for prices",None
        return ("Prices overdue" if now>=boundary+timedelta(minutes=5) else "Prices due"),None
    if status in ("unpaired","unmeasured","unscored","incomplete") or status.startswith("unavailable"):
        return "Unpaired",None
    if now<due or status not in ("observed","measured"):
        raise ValueError("Unexpected result")
    if key=="afternoon_context":
        gap = result["Model"]-result["SPY"]
    elif key=="ulcc_forward":
        gap = result["net"]
    elif key in ("dbc_midday","news_exits"):
        return "Observed",None
    else:
        gap = result["gap_pp"]
    if not isfinite(gap):
        raise ValueError("Invalid difference")
    return "Scored",gap


def board(root,now):
    rows = []
    for key,label,clock,note in STUDIES:
        due = parse_timestamp("2026-12-29T"+clock+"Z")
        try:
            source = import_module("analysis."+key)
            result = source.report(root,now) if key=="afternoon_context" else source.report(root)
            status,gap = describe(key,result,now,due)
        except FileNotFoundError:
            status,gap = "Missing archive",None
        except (OSError,ValueError,TypeError,KeyError,IndexError,ArithmeticError,ImportError,AttributeError):
            status,gap = "Verification failed",None
        rows.append({"Study":label,"Due (Central)":(due-timedelta(hours=6)).strftime("%I:%M %p"),
                     "Status":status,"Vs SPY (pp)":None if gap is None else round(gap,4),"Method":note})
    return rows
