"""Run with python -m scripts.fetch_to_gist. No metered API calls."""
import json
import os
import re
import time
from datetime import date, datetime, timezone

import requests

from data import fetcher, boxscores
from data.snapshot import STATS, age_hours, complete


def fetch(season):
    year = int(season[:4]) + 1
    try:
        players, teams, through = boxscores.aggregate(
            *boxscores.season_inputs(year), year)
        source = "ESPN via SportsDataverse"
        today = date.today()
        lag = (today - date.fromisoformat(through)).days
        if lag < 0 or (today.month in (10, 11, 12, 1, 2, 3, 4) and lag > 10):
            raise ValueError("Outdated games")
        if not complete({"season": season, "offense": players.to_dict("records"),
                         "team_opponent": teams.to_dict("records")}, season):
            raise ValueError("Invalid box scores")
    except (KeyError, ValueError, RuntimeError, TypeError, AttributeError) as exc:
        print("Box scores unavailable, trying NBA Stats", type(exc).__name__)
        players = fetcher.fetch_player_offense(season)
        teams = fetcher.fetch_team_opponent(season)
        source, through = "stats.nba.com", None
        if players is None or teams is None:
            raise RuntimeError("NBA endpoint unavailable")
    print("Source", source, "through", through, flush=True)
    player_cols = ["PLAYER_ID", "PLAYER_NAME", "TEAM_ID", "GP", "MIN", *STATS]
    team_cols = ["TEAM_ID", "TEAM_NAME", "GP", *("OPP_" + k for k in STATS)]
    return {
        "schema": 3,
        "season": season,
        "season_year": int(season[:4]),
        "source": source,
        "through": through,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "offense": players[player_cols].to_dict("records"),
        "team_opponent": teams[team_cols].to_dict("records"),
    }


def gist(payload=None):
    gid = os.environ["GIST_ID"]
    if not re.fullmatch("[a-fA-F0-9]+", gid):
        raise ValueError("Invalid Gist identifier")
    url = "https://api.github.com/gists/" + gid
    for attempt in range(3):
        try:
            r = requests.request("GET" if payload is None else "PATCH", url,
                                 headers={"Authorization": "Bearer " + os.environ["GIST_TOKEN"]},
                                 json=payload, timeout=25, allow_redirects=False)
            if r.status_code == 200:
                return r.json()["files"]
            print("Gist HTTP", r.status_code)
            if r.status_code < 500 and r.status_code != 429:
                break
        except requests.RequestException:
            pass
        if payload is not None:
            break  # ambiguous write, reconcile via GET
        time.sleep(2 ** attempt)
    if payload is None:
        raise RuntimeError("Gist read failed")
    return None


def content(files):
    entry = files.get("nba_data.json", {})
    if entry.get("truncated"):
        raise ValueError("Cannot compare truncated snapshot")
    return entry.get("content", "")


def refresh():
    season = fetcher.current_season()
    previous = content(gist())
    try:
        old = json.loads(previous)
    except ValueError:
        old = {}
    if complete(old, season) and old.get("schema") == 3 and 0 <= age_hours(old) < 18:
        print("Recent verified cache", season, len(old["offense"]))
        return
    data = fetch(season)
    if not complete(data, season):
        raise ValueError("Incomplete snapshot")
    if complete(old, season) and sum(p["GP"] for p in old["team_opponent"]) > sum(
            p["GP"] for p in data["team_opponent"]):
        # Schema 2 included the 2026 Cup final. NBA Stats independently
        # confirmed these two teams have one fewer regular-season game.
        before = {t["TEAM_ID"]: t["GP"] for t in old["team_opponent"]}
        after = {t["TEAM_ID"]: t["GP"] for t in data["team_opponent"]}
        correction = (season == "2026-27" and old.get("schema") == 2
                      and sum(before.values()) == 762 and set(before) == set(after)
                      and all(before[k] - after[k] == int(k in (2, 24)) for k in before))
        if not correction:
            raise ValueError("Game count regressed")
    encoded = json.dumps(data, allow_nan=False, separators=(",", ":"))
    if content(gist()) != previous:
        raise RuntimeError("Concurrent edit")
    gist({"files": {"nba_data.json": {"content": encoded}}})
    readback = content(gist())
    if readback != encoded:
        raise RuntimeError("Readback mismatch")
    if not complete(json.loads(readback), season):
        raise RuntimeError("Invalid readback")
    print("Verified Gist update", season, len(data["offense"]), "players",
          len(data["team_opponent"]), "teams")


if __name__ == "__main__":
    try:
        refresh()
    except Exception as exc:
        # Requests exceptions can include the private Gist URL.
        reason = str(exc) if type(exc) is RuntimeError else type(exc).__name__
        raise SystemExit("Refresh failed: " + reason) from None
