"""Exercise the public read path and UI without sharing the Gist token."""
import os

from streamlit.testing.v1 import AppTest

from data import fetcher


def verify():
    fetcher._gist_id = lambda: os.environ["GIST_ID"]
    picture = fetcher.fetch_from_gist()
    if not picture.get("fetched_ok", {}).get("team_opponent"):
        raise RuntimeError("Snapshot unavailable to public reader")
    app = AppTest.from_file("app.py", default_timeout=60).run()
    app.button[1].click().run()
    if app.exception or app.error or len(app.selectbox[1].options) != 30:
        raise RuntimeError("Slate did not load")
    app.selectbox[1].select_index(1).run()
    if app.exception or len(app.dataframe[0].value) != 7:
        raise RuntimeError("Projections did not render")
    print("Streamlit verified", picture["season"], len(picture["offense"]),
          "players, 30 opponents, 7 projections")


if __name__ == "__main__":
    verify()
