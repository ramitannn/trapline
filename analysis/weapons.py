"""Gather every pro team's defence rounds, and kills and round starts with the guns that hold an angle, into out/weapons/, one file per series.

`python analysis/weapons.py` parses them all. Both players' positions at a kill are recorded, so the way the shot went is too.
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor

from parse_match import OUT, read_rounds
from pick import rows

FOLDER = OUT / "weapons"


def track(r, p):
    """Where an Operator player was recorded from the barrier drop until they died or the round was won: {"until", "track": [[second, x, y], ...]},
    at most two a second. Between two points they were not recorded."""
    ends = [k["at"] for k in r["kills"] if k["victim"] == p["player_id"]] + [r["won"]] * bool(r["won"])
    seen = [(0, p["position"]["x"], p["position"]["y"])] + [(round((at - r["live"]).total_seconds(), 1), x, y) for at, x, y in r["tracks"].get(p["player_id"], []) if not ends or at < min(ends)]
    kept = seen[:1]
    for point in seen[1:]:
        if point[0] - kept[-1][0] >= .5:
            kept.append(point)
    return {"until": round((min(ends) - r["live"]).total_seconds(), 1) if ends else kept[-1][0], "track": kept}


def gather(series):
    """Write {"rounds": [...], "starts": [...], "kills": [...]}. Kills after the round was won, and spots the feed left out, are dropped."""
    defended, starts, kills = [], [], []
    for game, rounds in read_rounds(series).items():
        for r in rounds:
            if r["void"] or not r["live"]:
                continue
            of = lambda p: {"game_id": game, "map": r["map"], "round": r["number"],
                            **{k: p[k] for k in ("side", "team_id", "team", "player_id", "player", "agent")}}
            defended += [dict(t) for t in {(("game_id", game), ("map", r["map"]), ("round", r["number"]), ("team_id", p["team_id"]), ("loadout", p["loadout"]))
                                           for p in r["players"].values() if p["side"] == "defender"}]
            starts += [of(p) | {"weapon": w, "saved": w in p["saved"], "at": [p["position"]["x"], p["position"]["y"]]} | (track(r, p) if w == "operator" else {})
                       for p in r["players"].values() for w in p["weapons"] if p["position"]]
            for k in r["kills"]:
                if k["weapon"] and k["from"] and k["to"] and not (r["won"] and k["at"] > r["won"]):
                    kills.append(of(r["players"][k["killer"]]) | {
                        "weapon": k["weapon"], "seconds": round((k["at"] - r["live"]).total_seconds(), 1),
                        "at": [k["from"]["x"], k["from"]["y"]], "to": [k["to"]["x"], k["to"]["y"]],
                        "after_plant": bool(r["planted"] and k["at"] > r["planted"])})
    FOLDER.mkdir(parents=True, exist_ok=True)
    (FOLDER / f"{series}.json").write_text(json.dumps({"rounds": defended, "starts": starts, "kills": kills}), encoding="utf-8")
    return len(starts), len(kills)


if __name__ == "__main__":
    wanted = sys.argv[1:] or sorted({g["series_id"] for g in rows("games.csv")})
    with ProcessPoolExecutor(5) as pool:
        for series, (starts, kills) in zip(wanted, pool.map(gather, wanted)):
            print(series, starts, "round starts,", kills, "kills", flush=True)
