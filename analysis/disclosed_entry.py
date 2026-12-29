"""Audit the opening quotes separately from the post-close research score."""
from datetime import timedelta
from analysis import disclosed_outcome as study
from analysis.purchase_quotes import normalize, point_reason


ENTRY_PIN = "b4f51ff59ba41861e996f0cc2235143ef55b9c344915dc3c48df85fa28060a4f"


def review(raw, received, later=None):
    names = study.NAMES + ["SPY"]
    if not set(raw).issubset(names):
        raise ValueError("Unexpected entry ticker")
    pair = {s: normalize(raw.get(s)) for s in names}
    rows = []
    for s in names:
        q = pair[s]
        status = point_reason(pair, s, study.ENTRY)
        row = {"Ticker": s, "Check": status, "Spread (bp)": None, "Age (s)": None}
        if "error" not in q:
            t = study.parse_timestamp(q["time"])
            if t <= received:
                raise ValueError("Quote predates local receipt")
            row["Spread (bp)"] = round(20000*(q["ask"]-q["bid"])/(q["ask"]+q["bid"]), 2)
            row["Age (s)"] = round((study.ENTRY-t).total_seconds(), 3)
        if later is not None:
            row["Changed at replay"] = normalize(later.get(s)) != q
        rows.append(row)
    return rows


def report(root):
    path = root/study.OUT.with_name("entry-review.json")
    if not path.exists():
        return []
    study.verify(root)
    saved = study.load(path)
    if study.digest(saved) != ENTRY_PIN:
        raise ValueError("Opening snapshot changed")
    checked = study.parse_timestamp(saved["checked"])
    if saved["pin"] != study.PIN or not study.ENTRY+timedelta(minutes=16) <= checked < study.END or checked > study.utc_now():
        raise ValueError("Unexpected entry capture")
    hits = study.load(root/study.BASE/"20261229T07Z.json")["hits"]
    received = max(study.parse_timestamp(r["seen"]) for r in hits)
    later = None
    if (root/study.OUT).exists():
        study.report(root)
        later = study.load(root/study.OUT)["raw"]["first"]
    return review(saved["quotes"], received, later)
