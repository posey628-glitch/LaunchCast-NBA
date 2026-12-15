import json
from datetime import datetime, timezone
from unittest.mock import Mock

import pandas as pd
import pytest

from data import fetcher, snapshot
from scripts import fetch_to_gist as job


@pytest.fixture
def slate():
    return {
        "schema": 3,
        "season": fetcher.current_season(),
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "offense": [
            dict(PLAYER_ID=i+1, PLAYER_NAME=f"Player {i}", TEAM_ID=i % 30, GP=8,
                 MIN=24, **dict.fromkeys(snapshot.STATS, 2)) for i in range(300)
        ],
        "team_opponent": [
            dict(TEAM_ID=i, TEAM_NAME=f"Team {i}", GP=8,
                 **{"OPP_" + k: 100 for k in snapshot.STATS}) for i in range(30)
        ],
    }


@pytest.mark.parametrize("defect", ["season", "duplicate", "invalid", "partial", "defense"])
def test_bad_feed_never_writes(monkeypatch, slate, defect):
    if defect == "season":
        slate["season"] = "2001-02"
    elif defect == "duplicate":
        slate["offense"][0]["PLAYER_ID"] = 2
    elif defect == "invalid":
        slate["offense"][0]["AST"] = float("nan")
    elif defect == "partial":
        slate["offense"] = []
    else:
        slate["team_opponent"].pop()
    read = Mock(return_value={})
    monkeypatch.setattr(job, "gist", read)
    monkeypatch.setattr(job, "fetch", lambda season: slate)
    with pytest.raises(ValueError):
        job.refresh()
    read.assert_called_once_with()


def test_publish_readback_and_cache(monkeypatch, slate):
    files = {"history": {"content": "preserved"}}

    def gist(payload=None):
        if payload:
            files.update(payload["files"])
        return files

    fetch = Mock(return_value=slate)
    monkeypatch.setattr(job, "gist", gist)
    monkeypatch.setattr(job, "fetch", fetch)
    job.refresh()
    assert json.loads(files["nba_data.json"]["content"]) == slate
    assert files["history"]["content"] == "preserved"
    job.refresh()
    fetch.assert_called_once()


def test_failed_readback(monkeypatch, slate):
    monkeypatch.setattr(job, "gist", lambda payload=None: {})
    monkeypatch.setattr(job, "fetch", lambda season: slate)
    with pytest.raises(RuntimeError, match="Readback"):
        job.refresh()


def test_stale_fallback(monkeypatch, slate):
    slate["fetched_at"] = "2000-01-01T00:00:00"
    monkeypatch.setattr(fetcher, "fetch_from_gist", lambda: slate)
    monkeypatch.setattr(fetcher, "fetch_player_offense", lambda season: None)
    assert fetcher.load_slate(slate["season"])["stale"]


def test_live_ui(monkeypatch, slate):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setattr(fetcher, "fetch_from_gist", lambda: {})
    monkeypatch.setattr(fetcher, "fetch_player_offense", lambda season: pd.DataFrame(slate["offense"]))
    monkeypatch.setattr(fetcher, "fetch_team_opponent", lambda season: pd.DataFrame(slate["team_opponent"]))
    app = AppTest.from_file("app.py").run()
    app.button[2].click().run()
    assert not app.exception
    assert len(app.selectbox[1].options) == 30
    assert len(app.dataframe[0].value) == 7


def test_game_aggregation():
    from data.boxscores import aggregate
    common = dict(game_id=10, season=2027, season_type=2, game_date="2026-12-10",
                  rebounds=1, assists=2, blocks=1, steals=1, turnovers=1,
                  three_point_field_goals_made=0)
    players = pd.DataFrame([dict(common, athlete_id=i, team_id=i, minutes=24,
                                 athlete_display_name=str(i), did_not_play=i == 3,
                                 points=10) for i in (1, 2, 3)])
    teams = pd.DataFrame([dict(common, team_id=i, opponent_team_id=3-i,
                               opponent_team_display_name=str(3-i), team_score=100+i,
                               total_rebounds=40, total_turnovers=12) for i in (1, 2)])
    offense, defense, through = aggregate(players, teams, 2027)
    assert len(offense) == 2 and through == "2026-12-10"
    assert defense.set_index("TEAM_ID").loc[1, "OPP_PTS"] == 102
    with pytest.raises(ValueError):
        aggregate(pd.concat([players, players]), teams, 2027)
    with pytest.raises(ValueError):
        aggregate(players, teams.iloc[:1], 2027)
    players.loc[0, "assists"] = float("nan")
    with pytest.raises(ValueError):
        aggregate(players, teams, 2027)


def test_concurrent_change(monkeypatch, slate):
    read = Mock(side_effect=[{}, {"nba_data.json": {"content": "other"}}])
    monkeypatch.setattr(job, "gist", read)
    monkeypatch.setattr(job, "fetch", lambda season: slate)
    with pytest.raises(RuntimeError, match="Concurrent"):
        job.refresh()
    assert read.call_count == 2


def test_reject_regression(monkeypatch, slate):
    old = json.loads(json.dumps(slate))
    old["fetched_at"] = "2000-01-01"
    old["team_opponent"][0]["GP"] += 1
    monkeypatch.setattr(job, "gist", lambda: {"nba_data.json": {"content": json.dumps(old)}})
    monkeypatch.setattr(job, "fetch", lambda season: slate)
    with pytest.raises(ValueError, match="regressed"):
        job.refresh()


def test_only_verified_cup_correction(monkeypatch, slate):
    monkeypatch.setattr(fetcher, "current_season", lambda: "2026-27")
    slate["season"] = "2026-27"
    for t in slate["team_opponent"]:
        t["GP"] = 25 + int(t["TEAM_ID"] < 10)
    old = json.loads(json.dumps(slate))
    old["schema"] = 2
    for i in [2, 24]:
        old["team_opponent"][i]["GP"] += 1
    files = {"nba_data.json": {"content": json.dumps(old)}}

    def gist(payload=None):
        if payload:
            files.update(payload["files"])
        return files

    monkeypatch.setattr(job, "gist", gist)
    monkeypatch.setattr(job, "fetch", lambda season: slate)
    job.refresh()
    assert json.loads(files["nba_data.json"]["content"]) == slate
