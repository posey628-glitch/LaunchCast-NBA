"""Current regular-season ESPN box scores published by SportsDataverse/hoopR."""
from io import BytesIO
import time

import pandas as pd
import requests

from .snapshot import STATS


def download(kind, year):
    url = ("https://github.com/sportsdataverse/sportsdataverse-data/releases/download/"
           f"espn_nba_{kind}_boxscores/{kind}_box_{year}.csv")
    if kind == "schedule":
        url = ("https://github.com/sportsdataverse/sportsdataverse-data/releases/download/"
               f"espn_nba_schedules/nba_schedule_{year}.csv")
    for attempt in range(3):
        try:
            response = requests.get(url, timeout=25)
            if response.status_code == 404:
                break
            response.raise_for_status()
            return pd.read_csv(BytesIO(response.content))
        except requests.RequestException:
            time.sleep(2 ** attempt)
    raise RuntimeError("Box scores unavailable")


def aggregate(players, teams, year):
    p = players.query("season == @year and season_type == 2 and did_not_play == False").dropna(subset=["minutes"])
    t = teams.query("season == @year and season_type == 2")
    if (t.empty or set(p.game_id) != set(t.game_id)
            or not t.groupby("game_id").size().eq(2).all()
            or p.duplicated(["game_id", "athlete_id"]).any()
            or t.duplicated(["game_id", "team_id"]).any()):
        raise ValueError("Incomplete or duplicated games")
    fields = {"points": "PTS", "rebounds": "REB", "assists": "AST",
              "three_point_field_goals_made": "FG3M", "steals": "STL",
              "blocks": "BLK", "turnovers": "TOV", "minutes": "MIN"}
    p = p.sort_values("game_date").rename(columns=fields)
    t = t.rename(columns={**fields, "team_score": "SCORE", "total_rebounds": "BOARD",
                          "total_turnovers": "LOSSES"})
    t["PTS"], t["REB"], t["TOV"] = t.SCORE, t.BOARD, t.LOSSES
    if p[list(STATS)].isna().any().any() or t[list(STATS)].isna().any().any():
        raise ValueError("Missing statistics")
    grouped = p.groupby("athlete_id")
    offense = grouped[[*STATS, "MIN"]].mean().round(2)
    offense["PLAYER_NAME"] = grouped.athlete_display_name.last()
    offense["TEAM_ID"] = grouped.team_id.last()
    offense["GP"] = grouped.size()
    offense.index.name = "PLAYER_ID"
    allowed = t.groupby("opponent_team_id")
    defense = allowed[list(STATS)].mean().round(2).add_prefix("OPP_")
    defense["TEAM_NAME"] = allowed.opponent_team_display_name.last()
    defense["GP"] = allowed.size()
    defense.index.name = "TEAM_ID"
    return offense.reset_index(), defense.reset_index(), str(t.game_date.max())


def season_inputs(year, *, historical=False):
    players = download("player", year)
    teams = download("team", year)
    schedule = download("schedule", year)
    # ESPN classifies exhibitions and the Cup final as season type 2.
    special = schedule.notes_headline.str.contains(
        "NBA Cup Championship|All-Star|In-Season Tournament Championship", case=False, na=False)
    excluded = set(schedule.loc[special, "id"])
    if historical:
        missing = teams.loc[(teams.season_type == 2) & teams.total_turnovers.isna(), "game_id"]
        if len(missing):
            print("Historical games excluded for incomplete turnovers:", missing.nunique())
            excluded.update(missing)
    return (players[~players.game_id.isin(excluded)], teams[~teams.game_id.isin(excluded)])
