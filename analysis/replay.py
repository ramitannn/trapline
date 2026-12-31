"""Write FlyQuest Red's defence rounds for the replay on the map, one file per match: web/public/data/replays/<series>-<map>.json.

Every event in the feed carries where all ten players were, so a player is followed from event to event. Between events
nothing is known: see walked() for when two points may be joined. `python analysis/replay.py` takes under a minute.
Needs `python analysis/parse_match.py all` first.
"""
import csv
import json
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime

from callouts import PLANS, turn
from export_web import PATH, match_list, walked
from facing import clear_shot
from parse_match import DATA, FLYQUEST_RED, OUT, envelopes, read_rounds

FOLDER = PATH.parent / "replays"


def positions(series, rounds):
    """Return {round: {player id: {second: (x, y)}}} between the barrier drop and the win, and {round: (second, x, y) of the plant}.
    A round is (game id, round id), as every map of a series uses the same round ids."""
    live, tracks, plants = defaultdict(list), defaultdict(lambda: defaultdict(dict)), {}
    for game, found in rounds.items():
        live[game] = [r for r in found if not r["void"] and r["live"] and r["won"]]
    for env in envelopes(DATA / "val" / f"events_{series}_grid.jsonl.zst"):
        at = datetime.fromisoformat(env["occurredAt"])
        for event in env["events"]:
            for g in (event.get("seriesState") or {}).get("games") or []:  # a finished map stays in the state, but is out of its rounds' time
                r = next((r for r in live[g["id"]] if r["live"] <= at <= r["won"]), None)
                if not r:
                    continue
                key, second = (g["id"], r["id"]), round((at - r["live"]).total_seconds(), 1)
                for p in (p for t in g.get("teams", []) for p in t.get("players", []) if p.get("position")):
                    tracks[key][p["id"]][second] = p["position"]["x"], p["position"]["y"]
                if event["type"] == "player-completed-plantBomb" and event["actor"]["id"] in tracks[key]:
                    plants[key] = second, *tracks[key][event["actor"]["id"]][second]
    return tracks, plants


def replay(series):
    """Write the files of one series and return [(file name, rounds in it)]."""
    games, casts, wrote = read_rounds(series), defaultdict(list), []
    tracks, plants = positions(series, games)
    with open(OUT / f"casts_{series}.csv", newline="", encoding="utf-8") as f:
        for c in csv.DictReader(f):
            if c["after_round"] == "False" and float(c["seconds"]) >= 0:
                casts[c["game_id"], int(c["round"])].append(c)
    for name in PLANS:
        for m in (m for m in match_list(name) if m["series"] == series):
            grid = lambda x, y: [round(v / 50) * 50 for v in turn(name, x, y)]  # to 50 cm, so the page holds no exact positions
            out = {}
            for r in games[m["game"]]:
                who, key = {i: p for i, p in r["players"].items() if p["agent"]}, (m["game"], r["id"])  # a stand-in on the bench has no agent
                if r["void"] or not r["won"] or key not in tracks or not any(p["team_id"] == FLYQUEST_RED and p["side"] == "defender" for p in who.values()):
                    continue
                since = lambda at: round((at - r["live"]).total_seconds(), 1)
                end = since(r["won"])
                kills = [k for k in r["kills"] if 0 <= since(k["at"]) <= end]
                died = {k["victim"]: since(k["at"]) for k in kills}
                order = list(who)
                shots = []
                for k in kills:
                    if k["from"] and k["to"]:
                        start, stop, _ = clear_shot(name, turn(name, k["from"]["x"], k["from"]["y"]), turn(name, k["to"]["x"], k["to"]["y"]))
                        shots.append([since(k["at"]), *(round(v / 50) * 50 for v in (*start, *stop)), order.index(k["victim"])])
                out[r["number"]] = {
                    "end": end, "plant": [plants[key][0], *grid(*plants[key][1:])] if key in plants else None,
                    # [FlyQuest Red or not, agent, name, last second, walked()], the shape playback.js reads
                    "players": [[int(p["team_id"] == FLYQUEST_RED), p["agent"], p["player"], died.get(i, end),
                                 walked(name, [(t, *at) for t, at in sorted(tracks[key][i].items()) if t <= died.get(i, end)])] for i, p in who.items()],
                    "kills": shots,  # [second, from x, y, to x, y, who died]
                    "casts": sorted([round(float(c["seconds"]), 1), order.index(c["player_id"]), c["ability"]] for c in casts[m["game"], r["number"]] if c["player_id"] in who)}
            file = FOLDER / f"{series}-{name}.json"
            assert file.name not in dict(wrote), file  # the page finds a match by its series and map
            for number, r in out.items():
                assert len(r["players"]) == 10 and sum(p[0] for p in r["players"]) == 5, (file.name, number)
                assert not r["plant"] or r["plant"][0] <= r["end"], (file.name, number)
                assert all(p[4] and p[4][0][0] <= 1 for p in r["players"]), (file.name, number)  # everyone is seen as the barriers drop
            file.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
            wrote.append((file.name, len(out)))
    return wrote


if __name__ == "__main__":
    FOLDER.mkdir(parents=True, exist_ok=True)
    for old in FOLDER.glob("*.json"):
        old.unlink()
    series = sorted({m["series"] for name in PLANS for m in match_list(name)})
    with ProcessPoolExecutor(2) as pool:
        found = [f for files in pool.map(replay, series) for f in files]
    print(len(found), "matches,", sum(n for _, n in found), "defence rounds,", sum(f.stat().st_size for f in FOLDER.glob("*.json")) // 1000, "kB")
