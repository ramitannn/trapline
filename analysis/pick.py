import csv, os, pathlib
from collections import Counter

DATA = pathlib.Path(os.environ.get("STL_DATA_DIR", "../stl-hackathon-2026-grid-starter"))

def rows(name):
    with open(DATA / "meta" / name, newline="", encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["title"] == "val"]

team_ids = {t["team_id"] for t in rows("teams.csv") if t["name"] == "FlyQuest Red"}
maps = [g for g in rows("games.csv")
        if g["started_at"] >= "2026" and team_ids & {g["team1_id"], g["team2_id"]}]

if __name__ == "__main__":
    print("team ids:", team_ids)
    print("maps:", len(maps), "| series:", len({g["series_id"] for g in maps}))
    print("rounds:", sum(int(g["team1_score"]) + int(g["team2_score"]) for g in maps))
    print("session_valid:", Counter(g["session_valid"] for g in maps))
    print("by map:", Counter(g["map"] for g in maps).most_common())
