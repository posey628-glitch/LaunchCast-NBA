"""Walk-forward evaluation of existing projections using only prior game dates."""
import argparse

import pandas as pd

from core.scoring import prob_over, project_stat
from data import boxscores, fetcher
from data.snapshot import STATS

PLAYER_FIELDS = ["points", "rebounds", "assists", "three_point_field_goals_made",
                 "steals", "blocks", "turnovers"]
TEAM_FIELDS = ["team_score", "total_rebounds", *PLAYER_FIELDS[2:-1], "total_turnovers"]


def forecasts(players, teams, year):
    """Require five prior appearances and five prior games for that opponent."""
    boxscores.aggregate(players, teams, year)
    p = players.query("season == @year and season_type == 2 and did_not_play == False").dropna(subset=["minutes"])
    t = teams.query("season == @year and season_type == 2")
    p = p.sort_values("game_date").rename(columns=dict(zip(PLAYER_FIELDS, STATS)))
    t = t.sort_values("game_date").rename(columns=dict(zip(TEAM_FIELDS, STATS)))
    if p.duplicated(["athlete_id", "game_date"]).any() or t.duplicated(["team_id", "game_date"]).any():
        raise ValueError("Ambiguous same-day game sequence")
    past = p.groupby("athlete_id")
    p["gp"] = past.cumcount()
    allowed = t.groupby("opponent_team_id")
    t["gp"] = allowed.cumcount()
    stats = list(STATS)
    p[["avg_" + s for s in stats]] = (past[stats].cumsum() - p[stats]).div(p.gp, axis=0)
    t[["def_" + s for s in stats]] = (allowed[stats].cumsum() - t[stats]).div(t.gp, axis=0)
    # Track the same unweighted mean of team rates used by the application.
    rates = (allowed[stats].cumsum()).div(t.gp + 1, axis=0)
    rates["date"], rates["team"] = t.game_date, t.opponent_team_id
    league = rates.pivot(index="date", columns="team", values=stats).ffill().shift()
    league = league.T.groupby(level=0).mean().T.add_prefix("league_")
    games = p[p.gp >= 5].merge(t[t.gp >= 5][["game_id", "opponent_team_id"] +
                      ["def_" + s for s in stats]], on=["game_id", "opponent_team_id"],
                      validate="many_to_one").join(league, on="game_date")
    for row in games.to_dict("records"):
        for s in stats:
            baseline = row["avg_" + s]
            prediction = project_stat(baseline, row["gp"], s.lower(),
                                      row["def_" + s], row["league_" + s])
            yield dict(game_id=row["game_id"], athlete_id=row["athlete_id"],
                       tipoff=row["game_date_time"], stat=s, prediction=prediction,
                       actual=row[s], baseline=baseline, error=abs(prediction - row[s]),
                       baseline_error=abs(baseline - row[s]))


def grade(frame, lines):
    keys = ["game_id", "athlete_id", "stat"]
    merged = frame.merge(lines[keys + ["line", "recorded_at", "tier"]], on=keys,
                         validate="one_to_one")
    if merged.empty or len(merged) != len(lines):
        raise ValueError("Every line must match an eligible forecast")
    if not (pd.to_datetime(merged.recorded_at, utc=True) <
            pd.to_datetime(merged.tipoff, utc=True)).all():
        raise ValueError("Lines must precede tipoff")
    if (merged.tier.isna().any() or merged.tier.astype(str).str.strip().eq("").any()
            or not merged.line.between(0, 150).all()):
        raise ValueError("Invalid line or missing tier")
    if not (merged.line.mod(1) == .5).all() or (merged.line < 0).any():
        raise ValueError("Only nonnegative half-point lines are supported")
    merged["probability"] = [prob_over(r.prediction, r.line, r.stat.lower())
                             for r in merged.itertuples()]
    merged["over"] = merged.actual > merged.line
    merged["brier"] = (merged.probability - merged.over.astype(int)) ** 2
    return merged.groupby(["stat", "tier"]).agg(
        count=("over", "size"), observed=("over", "mean"),
        predicted=("probability", "mean"), brier=("brier", "mean"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, default=int(fetcher.current_season()[:4]) + 1)
    parser.add_argument("--lines", help="Historical pregame lines CSV")
    args = parser.parse_args()
    frame = pd.DataFrame(forecasts(boxscores.download("player", args.year),
                                   boxscores.download("team", args.year), args.year))
    if frame.empty:
        raise SystemExit("No eligible games")
    print(frame.groupby("stat").agg(count=("error", "size"), mae=("error", "mean"),
                                    baseline_mae=("baseline_error", "mean")).round(3))
    if args.lines:
        print(grade(frame, pd.read_csv(args.lines)).round(3))
