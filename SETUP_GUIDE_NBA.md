# LaunchCast NBA — Setup Guide (step by step)

Phase 2 is done: the data layer (all stats, both sides, multi-source with
fallback) + two-sided projections + a minimal working app. Here's exactly what
to do with these files.

════════════════════════════════════════════════════════════
## STEP 1 — Create the GitHub repo
════════════════════════════════════════════════════════════
1. Go to https://github.com/new
2. Repository name: `LaunchCast-NBA`
3. Set it to Private (or Public — no personal info either way)
4. Click "Create repository"

════════════════════════════════════════════════════════════
## STEP 2 — Add the files (KEEP THE FOLDER STRUCTURE)
════════════════════════════════════════════════════════════
This app uses FOLDERS (like the NFL app), so structure matters. Upload so the
repo looks EXACTLY like this:

    LaunchCast-NBA/
    ├── app.py
    ├── requirements.txt
    ├── runtime.txt
    ├── .streamlit/
    │   └── config.toml
    ├── core/
    │   ├── __init__.py
    │   ├── scoring.py
    │   └── test_scoring.py
    ├── data/
    │   ├── __init__.py
    │   ├── sources.py
    │   ├── fetcher.py
    │   ├── matchup.py
    │   └── test_data.py
    └── ui/
        └── __init__.py

★ The `__init__.py` files (even though empty) are REQUIRED — they make Python
treat core/, data/, ui/ as importable packages. Don't skip them.

Easiest upload method: on the repo page click "Add file" → "Upload files", then
drag the whole folder structure in. GitHub preserves folders when you drag a
folder. If uploading one at a time, type the path in the filename box (e.g.
`core/scoring.py`) and GitHub creates the folder.

════════════════════════════════════════════════════════════
## STEP 3 — Deploy on Streamlit Cloud
════════════════════════════════════════════════════════════
1. Go to https://share.streamlit.io → "New app"
2. Repo: LaunchCast-NBA, branch: main, main file: app.py
3. ★ Click "Advanced settings" → set Python version to 3.11
   (REQUIRED — the dashboard overrides runtime.txt; this prevents the MLB crash.)
4. Click Deploy.

════════════════════════════════════════════════════════════
## STEP 4 — Configure Streamlit secrets

Set `nba_gist_id` to the same Gist identifier used by the refresh job.
Use a unique private `owner_key` for optional diagnostics. Rotate any value
previously copied from this guide. Keep API keys and write tokens out of the app.

## STEP 5 — Check the release

Follow the verification steps in README.md. Check the season, source, date,
player count, and opponent list. Avoid sharing login URLs or secret values.
