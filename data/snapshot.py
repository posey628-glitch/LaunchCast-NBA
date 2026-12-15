"""Shared checks for the scheduled writer and the Streamlit reader."""
import math
from datetime import datetime, timezone

STATS = ("PTS", "REB", "AST", "FG3M", "STL", "BLK", "TOV")


def valid(data, season):
    try:
        if data["season"] != season:
            return False
        players = data["offense"]
        if len({p["PLAYER_ID"] for p in players}) != len(players):
            return False
        teams = {p["TEAM_ID"] for p in players}
        if len(teams) != 30 or len(players) < 240:
            return False
        for p in players:
            if not p["PLAYER_NAME"].strip() or not 1 <= p["GP"] <= 110:
                return False
            if not 0 < p["MIN"] <= 75 or not p["PLAYER_ID"]:
                return False
            if any(not 0 <= p[k] <= 110 or not math.isfinite(p[k]) for k in STATS):
                return False
        return sum(p["PTS"] for p in players) > 0
    except (KeyError, TypeError, AttributeError, ValueError):
        return False


def age_hours(data):
    try:
        stamp = datetime.fromisoformat(data["fetched_at"])
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - stamp).total_seconds() / 3600
    except (ValueError, TypeError, KeyError):
        return math.inf


def complete(data, season):
    if not valid(data, season):
        return False
    try:
        opponents = data["team_opponent"]
        ids = {t["TEAM_ID"] for t in opponents}
        return (len(ids) == len(opponents) == 30
                and ids == {p["TEAM_ID"] for p in data["offense"]}
                and all(1 <= t["GP"] <= 90 and t["TEAM_NAME"].strip() and 0 < t["OPP_PTS"] <= 200
                        and all(0 <= t["OPP_" + k] <= 200 for k in STATS)
                        for t in opponents))
    except (KeyError, TypeError, AttributeError):
        return False
