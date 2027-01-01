"""Does five-session credit strength transfer to DBC leads with positive SPY?"""
from statistics import mean
from analysis.weekly_credit import older, recent, signal, read
from analysis.leader_lag import calls
from analysis.dbc_start_bounds import matches, bounds


def episodes(days,bars,strategy,start):
    picks = dict(calls(days,bars,strategy))
    step = strategy["rebalance_sessions"]
    for i,date in enumerate(days):
        if date<start or i+step>len(days) or picks.get(date,(None,))[0]!="DBC":
            continue
        equity,credit = signal(days,bars,i-1)
        if equity<=0:
            continue
        end = days[i+step-1]
        def move(s):
            return bars[s][end]["c"]/bars[s][date]["o"]
        yield dict(entry=date,end=end,credit=credit>=0,
                   setup=matches(days,bars,i,"DBC",step),
                   gap=100*(move("DBC")-move("SPY"))*.999/1.001)


def summary(rows):
    # Fix the entry sequence before splitting by credit sign.
    chosen = []
    for r in rows:
        if not chosen or r["entry"]>chosen[-1]["end"]:
            chosen.append(r)
    for up in (True,False):
        candidates = [r for r in rows if r["credit"]==up]
        gaps = [r["gap"] for r in chosen if r["credit"]==up]
        print(up,len(gaps),round(mean(gaps),3) if gaps else None,sum(v>0 for v in gaps),
              "within group",bounds(candidates,lambda r:r["gap"]))


if __name__=="__main__":
    strategy = read("config/paper_trial_v1.json")["strategy"]
    for loader,start in ((older,"2008"),(recent,"2017")):
        days,bars = loader(strategy["symbols"])
        rows = list(episodes(days,bars,strategy,start))
        print(start,"positive SPY")
        summary(rows)
        print(start,"also falling DBC and rising SPY over 21 sessions")
        summary([r for r in rows if r["setup"]])
