import pandas as pd
import pytest

from scripts.backtest import forecasts, grade
from data.boxscores import aggregate


def sample():
    players, teams = [], []
    for day in range(1, 8):
        for side in (1, 2):
            common = dict(game_id=day, season=2027, season_type=2, game_date=f"2026-12-0{day}",
                          game_date_time=f"2026-12-0{day}T20:00:00Z", team_id=side,
                          opponent_team_id=3-side, assists=1, steals=1, blocks=1,
                          three_point_field_goals_made=1, turnovers=1)
            players.append(dict(common, athlete_id=side, athlete_display_name=str(side),
                                minutes=20, did_not_play=False, points=day, rebounds=2))
            teams.append(dict(common, team_score=100, opponent_team_display_name=str(3-side),
                              total_rebounds=40, total_turnovers=9))
    return pd.DataFrame(players), pd.DataFrame(teams)


def test_no_lookahead():
    p, t = sample()
    before = pd.DataFrame(forecasts(p, t, 2027))
    assert len(before) == 28
    p.loc[p.game_id == 6, "points"] = 65
    t.loc[t.game_id == 6, "team_score"] = 160
    after = pd.DataFrame(forecasts(p, t, 2027))
    assert before.query("game_id == 6").prediction.equals(after.query("game_id == 6").prediction)
    assert not before.query("game_id == 7").prediction.equals(after.query("game_id == 7").prediction)


def test_missing_minutes():
    p, t = sample()
    p.loc[0, "minutes"] = float("nan")
    off, _, _ = aggregate(p, t, 2027)
    assert off.set_index("PLAYER_ID").loc[1, "GP"] == 6


def test_grade_pregame_lines():
    p, t = sample()
    frame = pd.DataFrame(forecasts(p, t, 2027))
    lines = pd.DataFrame([dict(athlete_id=1, game_id=6, stat="PTS", tier="A",
                               line=5.5, recorded_at="2026-12-06T16:00:00Z")])
    report = grade(frame, lines)
    assert report.iloc[0].observed == 1 and 0 <= report.iloc[0].brier <= 1
    lines["recorded_at"] = "2026-12-06T21:00:00Z"
    with pytest.raises(ValueError, match="tipoff"):
        grade(frame, lines)


def test_regular_season_excludes_special_events(monkeypatch):
    from data import boxscores
    p, t = sample()
    calendar = pd.DataFrame({"id": [1, 2, 3, 4], "notes_headline": [
        "NBA Cup Championship", "NBA All-Star - Round Robin", "NBA Cup - Group Play", None]})
    t.loc[4, "total_turnovers"] = float("nan")
    monkeypatch.setattr(boxscores, "download",
                        lambda kind, year: {"player": p, "team": t, "schedule": calendar}[kind])
    for table in boxscores.season_inputs(2027):
        assert set(table.game_id) == {3, 4, 5, 6, 7}
    for table in boxscores.season_inputs(2027, historical=True):
        assert set(table.game_id) == {4, 5, 6, 7}
