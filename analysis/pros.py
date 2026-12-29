"""Gather every pro team's Killjoy defence rounds, on every map, into out/pros/. `python analysis/pros.py` parses them all.

One small file per series, with the same casts, rounds and hits that heatmap.load() returns for FlyQuest Red.
"""
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime

from callouts import PLANS, turned
from heatmap import AIM, add_landings, every_match, open_floor
from parse_match import OUT, cast_rows, read_rounds
from pick import rows

PROS = OUT / "pros"
KEPT = ("game_id", "round", "player", "ability", "seconds", "x", "y", "z", "view_x", "view_y", "view_z", "occurred_at")


def killjoy_series():
    """Return every series in which somebody picked Killjoy."""
    return sorted({r["series_id"] for r in rows("rosters.csv") if r["character_name"] == "killjoy"})


def killjoy_rounds(games):
    """Return {(game_id, round): facts} for each round a Killjoy defended. Only one team defends, so the key is unique."""
    found = {}
    for game, rounds in games.items():
        for r in rounds:
            for p in r["players"].values() if r["live"] and not r["void"] else ():
                if (p["side"], p["agent"]) == ("defender", "killjoy"):
                    mine = {i for i, q in r["players"].items() if q["team_id"] == p["team_id"]}
                    found[game, str(r["number"])] = {
                        "map": r["map"], "player": p["player"], "player_id": p["player_id"], "team_id": p["team_id"], "team": p["team"],
                        "loadout": p["loadout"],
                        "hits": [h | {"at": h["at"].isoformat(), "live": (h["at"] - r["live"]).total_seconds()} for h in r["hits"]
                                 if h["by"] in mine and (not r["won"] or h["at"] < r["won"])]}
    return found


def gather(series, games=None, casts=None):
    games = games or read_rounds(series)
    kept = killjoy_rounds(games)
    casts = [{k: c[k] for k in KEPT} | {"round": str(c["round"])} for c in casts or cast_rows(series, games, Counter())
             if c["agent"] == "killjoy" and c["side"] == "defender" and not c["after_round"] and c["x"] is not None
             and (c["game_id"], str(c["round"])) in kept]
    PROS.mkdir(parents=True, exist_ok=True)
    (PROS / f"{series}.json").write_text(json.dumps({"rounds": [[*k, v] for k, v in kept.items()], "casts": casts}), encoding="utf-8")
    return len(kept), len(casts)


def load(name):
    """Return the Killjoy casts, {(game_id, round): facts} and gadget hits of all pro teams on one map, as heatmap.load() does."""
    casts, rounds = [], {}
    for path in sorted(PROS.glob("*.json")):
        found = json.loads(path.read_text(encoding="utf-8"))
        here = {(game, number): facts for game, number, facts in found["rounds"] if facts["map"] == name}
        rounds |= here
        casts += [turned(name, c, *AIM) for c in found["casts"] if (c["game_id"], c["round"]) in here]
    add_landings(casts, every_match(name), open_floor(name), PLANS[name].BOXES)
    hits = {k: [h | {"at": datetime.fromisoformat(h["at"]), "to": turned(name, h["to"])} for h in facts["hits"]] for k, facts in rounds.items()}
    return casts, rounds, hits


if __name__ == "__main__":
    wanted = sys.argv[1:] or killjoy_series()
    with ProcessPoolExecutor(4) as pool:
        for series, (n, casts) in zip(wanted, pool.map(gather, wanted)):
            print(series, n, "Killjoy defence rounds,", casts, "casts")
