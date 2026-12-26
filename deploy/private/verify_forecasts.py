"""Reproduce the December 26 scoring checkpoint from a verified restore, offline."""
import json
from pathlib import Path
import sys

from analysis import late_target_sector, late_target_study, late_targets, leader_lag_forward
from deploy.private.forward_snapshot import verify, safe, NEWS, MARKET, readonly
from finance_ai.afternoon_breadth import load
from finance_ai.forecast_outcomes import outcome
from finance_ai.strategy_experiment import digest
from finance_ai.timeutils import utc_now


def audit(root):
    verify(root)
    project = Path(__file__).resolve().parents[2]
    plan = json.loads((project/"config/issuer_headline_v2.json").read_bytes())
    now = utc_now()
    if digest(load(safe(root, MARKET+"/2026-12-23.json"))) != leader_lag_forward.PIN:
        raise ValueError("Missing original momentum input")
    with readonly(safe(root, NEWS)) as db:
        rows = list(db.execute("SELECT article,version,symbols,title,created,observed FROM stories ORDER BY rowid"))
    if digest(late_targets.select(rows, plan)) != late_targets.PIN:
        raise ValueError("Analyst basket cannot be reconstructed")
    results = {k:outcome(root,k,now) for k in ("fxi","targets","lag")}
    if results["fxi"] is None or results["targets"] is None:
        raise ValueError("Missing first outcomes")
    folder = root/"research_runs/late-targets-v1"
    expected = set()
    scored = {late_targets.DAY: (load(root/"research_runs/forecast-outcomes/targets.json"), late_targets.BASKET)}
    for day, cutoff in late_target_study.schedule(project):
        date = day["date"]
        status, _ = late_target_study.session(folder, day, cutoff, now)
        if status in ("pending","no_match","due","scored"):
            path = folder/(date+".call.json")
            expected.add(path)
            records = load(path)["records"]
            if records != late_targets.select(rows, plan, cutoff):
                raise ValueError("Registration does not match captured stories")
            if status == "scored":
                result = folder/(date+".score.json")
                expected.add(result)
                scored[date] = load(result), sorted(records)
    if folder/"2026-12-28.call.json" not in expected or set(folder.glob("*.json")) != expected:
        raise ValueError("Missing or unpaired registrations")
    sectors = {d:late_target_sector.measure(root,r,b,d) for d,(r,b) in scored.items()}
    saved = {p.stem for p in (root/"research_runs/late-target-sector").glob("*.json")}
    if sectors[late_targets.DAY] is None or saved != {d for d,v in sectors.items() if v}:
        raise ValueError("Missing or unpaired sector scores")
    from analysis.trio_forward import registration, validate
    trio = registration()
    for path in (root/"research_runs/trio-forward").glob("*.json"):
        validate(load(path),trio,now,path.stem)
    return dict(outcomes=results, study_files=len(expected), sectors=len(saved))


if __name__ == "__main__":
    print(audit(Path(sys.argv[1])))
