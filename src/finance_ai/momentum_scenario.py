"""Read-only scenarios for the next 21-session momentum ranking."""
from math import isfinite
from .overnight_rank import leader


def project(hurdles, moves):
    if (not hurdles or not moves.keys() <= hurdles.keys()
            or any(not isfinite(x) or x <= -1 for x in (*hurdles.values(), *moves.values()))):
        raise ValueError("Invalid scenario")
    scores = {s: (1+moves.get(s, 0))/(1+h) for s,h in hurdles.items()}
    thresholds = {}
    for s,h in hurdles.items():
        rival = max([1.0] + [v for name,v in scores.items() if name != s])
        thresholds[s] = rival*(1+h)-1
    return leader(scores), scores, thresholds


def render_scenario(hurdles, current, day):
    import streamlit as st

    @st.fragment
    def controls():
        st.markdown("**What could change the next pick?**")
        st.caption(f"Starting from {day}, set hypothetical returns for the next 21 sessions. "
                   "Other funds stay flat. This preview cannot change paper orders.")
        first = current or "SPY"
        others = sorted(s for s in hurdles if s != first)
        default = "SPY" if "SPY" in others else others[0]
        second = st.selectbox("Comparison fund", others, index=others.index(default))
        left, right = st.columns(2)
        moves = {s: col.slider(f"{s} return (%)", -30.0, 30.0, 0.0, 0.1,
                               key=f"scenario-{day}-{s}")/100
                 for col,s in ((left,first),(right,second))}
        pick, scores, thresholds = project(hurdles, moves)
        st.write(f"**Scenario pick: {pick or 'Cash'}**")
        st.dataframe([{"Fund": s, "Assumed return": f"{moves.get(s,0):+.1%}",
                       "Projected 126-session return": f"{scores[s]-1:+.2%}",
                       "Return to break even": f"{hurdles[s]:+.3%}",
                       "Return to beat rivals": f"{thresholds[s]:+.3%}"}
                      for s in sorted(scores, key=lambda s: (-scores[s],s))], hide_index=True)
        st.caption("The last column gives the total 21-session return to exceed, holding "
                   "the other assumptions fixed. Thresholds are rounded. Positive ties go "
                   "to the first ticker alphabetically. Cash wins if no fund is positive.")
    controls()
