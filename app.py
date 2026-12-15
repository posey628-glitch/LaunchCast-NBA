"""
LaunchCast NBA — two-sided NBA prop deep-dive.
Phase 2 skeleton: data layer + two-sided projections wired to a minimal UI.
Points is the validated anchor; other stats project too but aren't tuned yet.
"""
import streamlit as st
import pandas as pd
from data import fetcher, matchup
from data import sources

st.set_page_config(page_title="LaunchCast NBA", page_icon="🏀", layout="wide")
st.title("🏀 LaunchCast NBA")
st.caption("Two-sided (offense × defense) NBA prop analysis. "
           "Projections are principled starting points; not yet calibrated.")

# Owner mode (same pattern as MLB/NFL)
OWNER_KEY = ""
try:
    OWNER_KEY = st.secrets.get("owner_key", "")
except Exception:
    pass
owner_mode = False
try:
    if st.query_params.get("owner", "") == OWNER_KEY and OWNER_KEY:
        owner_mode = True
except Exception:
    pass

with st.expander("🔌 Data source health", expanded=False):
    st.caption("Which sources are reachable. On Streamlit Cloud these should be green; "
               "in restricted networks they may show unreachable.")
    if st.button("Check sources"):
        h = sources.source_health()
        st.json(h)

st.markdown("### Slate projections")
season = fetcher.current_season()
st.write(f"Season: **{season}**")

@st.cache_data(ttl=3600, show_spinner=False)
def _cached_essential(season_key: str):
    return fetcher.load_slate(season_key)


col1, col2 = st.columns([1, 1])
with col1:
    do_fetch = st.button("Fetch league data (fast)")
with col2:
    if st.button("Clear cache / retry"):
        _cached_essential.clear()
        do_fetch = True

if do_fetch:
    with st.spinner("Pulling player + defense data (fast, cached)…"):
        try:
            picture = _cached_essential(season)
            st.session_state["_picture"] = picture
        except Exception:
            st.error("Current data unavailable. Any previously loaded slate is retained.")
            picture = None
    if picture:
        ok = picture.get("fetched_ok", {})
        got = [k for k, v in ok.items() if v]
        missing = [k for k, v in ok.items() if not v]
        if got:
            st.success(f"Fetched: {', '.join(got)} (season {picture.get('season')})")
        if missing:
            st.warning(f"Unavailable: {', '.join(missing)}")

picture = st.session_state.get("_picture")
if picture and picture.get("season") == season and picture.get("offense") is not None:
    st.caption(f"Source: {picture['source']} · {picture.get('fetched_at', 'Live fetch')}")
    if picture.get("through"):
        st.caption(f"Games through {picture['through']}")
    if picture.get("stale"):
        st.warning("Refresh unavailable. Showing the last verified snapshot.")
    if picture.get("team_opponent") is None:
        st.warning("Opponent data unavailable. Using league averages.")
    off = picture["offense"]
    st.write(f"{len(off)} players loaded. Pick a player to see two-sided projections.")
    if "PLAYER_NAME" in off.columns:
        name = st.selectbox("Player", sorted(off["PLAYER_NAME"].dropna().unique()))
        team_opp = picture.get("team_opponent")
        opp_options = {}
        if team_opp is not None and "TEAM_ID" in team_opp.columns:
            tname = "TEAM_NAME" if "TEAM_NAME" in team_opp.columns else "TEAM_ID"
            opp_options = {str(r[tname]): r["TEAM_ID"] for _, r in team_opp.iterrows()}
        opp_label = st.selectbox("Opponent defense", list(opp_options.keys()) or ["(no team data)"])
        opp_id = opp_options.get(opp_label, 0)
        prow = off[off["PLAYER_NAME"] == name].iloc[0]
        proj = matchup.project_player(prow, opp_id, picture)
        rows = [{"Stat": s.upper(), "Projection": d["projection"],
                 "Player rate": d["player_rate"], "Matchup ×": d["matchup_mult"]}
                for s, d in proj["projections"].items()]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
else:
    st.info("Click 'Fetch league data' to load the slate.")

if owner_mode:
    st.divider()
    st.markdown("#### 🔧 Owner tools")
    st.caption("Owner-only diagnostics will go here as the app grows.")
