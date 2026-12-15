# LaunchCast NBA 🏀

A two-sided (offense × defense) NBA player-prop deep-dive, applying everything
learned from the LaunchCast MLB and NFL apps.

## What it does
For each player facing a specific opponent, it projects all major prop stats —
points, rebounds, assists, threes, steals, blocks, turnovers — by combining:
- the player's own rate (with **Bayesian shrinkage** so small samples don't lie),
- **how the specific defense they face performs** against that stat (the two-sided
  matchup core — the hitter-vs-pitcher insight, translated to NBA),
- **pace** (more possessions = more counting stats), and
- **projected minutes** (the biggest NBA-specific lever — a great matchup is
  worthless if the player sits).

## Architecture
Clean, modular (mirrors the NFL app):
- `core/scoring.py` — the two-sided projection math + Bayesian shrinkage
- `data/sources.py` — multi-source adapters (nba_api primary, balldontlie fallback)
- `data/fetcher.py` — comprehensive fetch: offense, defense, defense-vs-position,
  matchups, hustle — all stats, both sides
- `data/matchup.py` — assembles per-player-per-opponent projections
- `app.py` — the Streamlit UI

## Data and verification

Use Python 3.11. Install with `python -m pip install -r requirements.txt pytest`,
run `python -m pytest -q`, then `python -m streamlit run app.py`.
Click Fetch league data, change opponents and confirm all seven rows render.
Model probabilities remain uncalibrated.

At 18:31 UTC daily, the main branch refresh reads regular-season ESPN player
and team box scores from [SportsDataverse](https://github.com/sportsdataverse/sportsdataverse-data/releases).
It falls back to NBA Stats. Neither source uses the API-NBA daily allowance.
The job uses GIST_ID and GIST_TOKEN only for the snapshot step. Use the same
identifier as Streamlit's nba_gist_id. The app reads the Gist, then tries NBA
Stats directly and can retain stale verified results with a warning.

The job skips complete snapshots younger than 18 hours. Check the Actions
summary and log for the season, through date and verified counts. A failed
fetch leaves the last snapshot intact. Gist revisions retain prior content.
Do not paste tokens, owner links or Gist identifiers into issues.

## Release checks

Review the regression checks before merging. After a main change the recovery
workflow repeats failing tests and compares the prior application against
the same tests. Only a passing prior application and unchanged main allow a
forward recovery commit. The workflow does not roll back external services,
credentials, repository history or Gist revisions. Check the deployed app
separately after a release. A green build alone cannot verify its connection.

## Walk-forward evaluation

Run `python -m scripts.backtest --year 2027` for the 2026–27 season.
The year is the season's ending year. Each forecast uses only earlier game
dates, after five prior player appearances and five prior opponent games.
The comparison is the player's running per-game mean. These reconstructed
forecasts use final box scores, which can include later stat corrections.

Optional `--lines path/to/lines.csv` grades historical half-point lines.
Supply one row per ESPN game ID, ESPN athlete ID and uppercase stat.
Columns are `game_id,athlete_id,stat,line,recorded_at,tier`. Use ISO 8601
pregame timestamps with UTC offsets and tiers assigned before tipoff.
The report compares observed overs to model probabilities and gives Brier
scores by tier. It does not measure profit or adjust the production model.
Keep the input CSV private.
