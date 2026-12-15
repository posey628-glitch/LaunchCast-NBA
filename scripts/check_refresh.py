"""Read-only provider checks. Never print response bodies, URLs or exceptions."""
import os
import datetime
import requests

def probe(name, url, headers, params=None):
    try:
        r = requests.get(url, headers=headers, params=params, timeout=20, allow_redirects=False)
        print(name, r.status_code, flush=True)
        if r.status_code != 200:
            return {}
        data = r.json()
        if data.get("errors"):
            error = str(data["errors"]).lower()
            print(name, "plan restriction" if "plan" in error else "provider error")
            return {}
        return data
    except Exception:
        print(name, "request failed")
        return {}

def main():
    for key in ("APINBA_KEY", "GIST_ID", "GIST_TOKEN"):
        if not os.getenv(key):
            raise SystemExit("Missing " + key)
    auth = {"Authorization": "Bearer " + os.environ["GIST_TOKEN"]}
    user = probe("GitHub authentication", "https://api.github.com/user", auth)
    gist = probe("Gist", "https://api.github.com/gists/" + os.environ["GIST_ID"], auth)
    owner = bool(user.get("id") and user["id"] == gist.get("owner", {}).get("id"))
    print("Authenticated Gist owner", owner, "cache exists", "nba_data.json" in gist.get("files", {}))
    headers = {"x-apisports-key": os.environ["APINBA_KEY"]}
    base = "https://v2.nba.api-sports.io/"
    teams = probe("Teams", base+"teams", headers, {"league":"standard"}).get("response", [])
    ids = [t["id"] for t in teams if t.get("nbaFranchise") and not t.get("allStar")]
    print("Franchises", len(ids))
    if not ids:
        raise SystemExit(1)
    now = datetime.date.today()
    year = now.year - (now.month < 10)
    rows = probe("Season", base+"players/statistics", headers, {"team":ids[0],"season":year})
    print("Season", year, "player rows", len(rows.get("response", [])))
    if not owner or not rows.get("response"):
        raise SystemExit(1)

if __name__ == "__main__":
    main()
