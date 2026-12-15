import requests
url = "https://cdn.nba.com/static/json/staticData/scheduleLeagueV2_1.json"
r = requests.get(url, timeout=20)
print("Schedule", r.status_code, flush=True)
league = r.json()["leagueSchedule"]
games = [g for d in league["gameDates"] for g in d["games"]
         if g["gameId"].startswith("002") and g["gameStatus"] == 3]
print("Season", league["seasonYear"], "finals", len(games), flush=True)
for g in games[:1]:
    url = "https://cdn.nba.com/static/json/liveData/boxscore/boxscore_" + g["gameId"] + ".json"
    r = requests.get(url, timeout=15)
    print("Box", r.status_code, flush=True)
    t = r.json()["game"]["homeTeam"]
    print("Players", len(t["players"]), "fields", sorted(t["players"][0]["statistics"]))
