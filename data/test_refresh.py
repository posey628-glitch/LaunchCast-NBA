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
