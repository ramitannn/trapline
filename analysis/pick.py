import csv, os, pathlib
from collections import Counter
from functools import cache

DATA = pathlib.Path(os.environ.get("STL_DATA_DIR", "../stl-hackathon-2026-grid-starter"))

# Matches on a map before its layout changed are left out everywhere: the floor plan and the habits are of another map
# Patch 11.08 of 14 October 2025 changed B Site on both, and a hallway in Mid on Abyss: https://playvalorant.com/en-us/news/game-updates/valorant-patch-notes-11-08/
# Three Abyss games up to 2 November were still played on the old map: players stood where there is no floor now.
REWORKED = {"abyss": "2025-11-03", "pearl": "2025-10-14"}

def rows(name):
    with open(DATA / "meta" / name, newline="", encoding="utf-8") as f:
        found = [r for r in csv.DictReader(f) if r["title"] == "val"]
    return [g for g in found if g["started_at"] >= REWORKED.get(g["map"], "")] if name == "games.csv" else found

@cache
def current():
    """The ids of the games that count, for files gathered from every match."""
    return {g["game_id"] for g in rows("games.csv")}

team_ids = {t["team_id"] for t in rows("teams.csv") if t["name"] == "FlyQuest Red"}
maps = [g for g in rows("games.csv")
        if g["started_at"] >= "2026" and team_ids & {g["team1_id"], g["team2_id"]}]

if __name__ == "__main__":
    print("team ids:", team_ids)
    print("maps:", len(maps), "| series:", len({g["series_id"] for g in maps}))
    print("rounds:", sum(int(g["team1_score"]) + int(g["team2_score"]) for g in maps))
    print("session_valid:", Counter(g["session_valid"] for g in maps))
    print("by map:", Counter(g["map"] for g in maps).most_common())
