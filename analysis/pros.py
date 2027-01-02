"""Gather every pro team's Killjoy defence rounds, on every map, into out/pros/. `python analysis/pros.py` parses them all.
`python analysis/pros.py cypher` does the same for Cypher, into out/pros/cypher/, `chamber` for Chamber, `vyse` for Vyse and `viper` for Viper. Add series ids to parse only those.

One small file per series, with the same casts, rounds and hits that heatmap.load() returns for FlyQuest Red.
"""
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from functools import partial

from callouts import PLANS, turned
from heatmap import AIM, add_landings, every_match, open_floor
from parse_match import OUT, cast_rows, read_rounds
from pick import current, rows
from wire import add_wires

PROS = OUT / "pros"
FOLDERS = {"killjoy": PROS, "cypher": PROS / "cypher", "chamber": PROS / "chamber", "vyse": PROS / "vyse", "viper": PROS / "viper"}
HURTS = {"killjoy": {"turret", "nanoswarm"}, "cypher": {"trapwire"}, "chamber": set(), "vyse": {"razorvine"}, "viper": {"snake-bite"}}  # each agent's gadgets that do damage
KEPT = ("game_id", "round", "player", "ability", "seconds", "x", "y", "z", "view_x", "view_y", "view_z", "occurred_at")
TELEPORT = ("to_x", "to_y")  # kept for Chamber


def agent_series(agent):
    """Return every series in which somebody picked the agent."""
    return sorted({r["series_id"] for r in rows("rosters.csv") if r["character_name"] == agent})


def agent_rounds(games, agent):
    """Return {(game_id, round): facts} for each round the agent defended. Only one team defends, so the key is unique."""
    found = {}
    for game, rounds in games.items():
        for r in rounds:
            for p in r["players"].values() if r["live"] and not r["void"] else ():
                if (p["side"], p["agent"]) == ("defender", agent):
                    mine = {i for i, q in r["players"].items() if q["team_id"] == p["team_id"]}
                    found[game, str(r["number"])] = {
                        "map": r["map"], "player": p["player"], "player_id": p["player_id"], "team_id": p["team_id"], "team": p["team"],
                        "loadout": p["loadout"],
                        "hits": [h | {"at": h["at"].isoformat(), "live": (h["at"] - r["live"]).total_seconds()} for h in r["hits"]
                                 if h["by"] in mine and h["gadget"] in HURTS[agent] and (not r["won"] or h["at"] < r["won"])]}
                    if agent == "chamber":
                        at = p["position"]  # as the barriers dropped
                        found[game, str(r["number"])]["ult_start"] = {"x": at.get("x"), "y": at.get("y")} if p["player_id"] in r["ult_used"] else None
                        found[game, str(r["number"])]["ults"] = [
                            {"seconds": round((k["at"] - r["live"]).total_seconds(), 1), "x": k["from"].get("x"), "y": k["from"].get("y"),
                             "victim_x": k["to"].get("x"), "victim_y": k["to"].get("y")}
                            for k in r["kills"] if k["ult"] and k["killer"] == p["player_id"] and not (r["won"] and k["at"] > r["won"])]
    return found


def gather(agent, series):
    games = read_rounds(series)
    kept = agent_rounds(games, agent)
    casts = [{k: c[k] for k in KEPT + (TELEPORT if agent == "chamber" else ())} | {"round": str(c["round"])} for c in cast_rows(series, games, Counter())
             if c["agent"] == agent and c["side"] == "defender" and not c["after_round"] and c["x"] is not None
             and (c["game_id"], str(c["round"])) in kept]
    FOLDERS[agent].mkdir(parents=True, exist_ok=True)
    (FOLDERS[agent] / f"{series}.json").write_text(json.dumps({"rounds": [[*k, v] for k, v in kept.items()], "casts": casts}), encoding="utf-8")
    return len(kept), len(casts)


def read(name, agent):
    """Return an agent's casts, {(game_id, round): facts} and gadget hits of all pro teams on one map, as recorded."""
    casts, rounds = [], {}
    for path in sorted(FOLDERS[agent].glob("*.json")):
        found = json.loads(path.read_text(encoding="utf-8"))
        here = {(game, number): facts for game, number, facts in found["rounds"] if facts["map"] == name and game in current()}
        rounds |= here
        casts += [turned(name, c, *AIM) for c in found["casts"] if (c["game_id"], c["round"]) in here]
    return casts, rounds, {k: [h | {"at": datetime.fromisoformat(h["at"]), "to": turned(name, h["to"])} for h in facts["hits"]] for k, facts in rounds.items()}


def load(name, agent="killjoy"):
    """Return what read() does, with estimated spots, as heatmap.load() does.
    Killjoy's and Vyse's gadgets, Cypher's trapwires, Chamber's Trademark and Viper's Toxic Screen get one.
    Chamber's gadgets do no damage, so instead of gadget hits there are the ult's: {"start": where the player was as the barriers dropped, if the ult was used, "kills"}."""
    casts, rounds, hits = read(name, agent)
    if agent not in ("cypher", "viper"):
        add_landings(casts, every_match(name), open_floor(name), PLANS[name].BOXES)
    add_wires(name, casts)
    if agent == "chamber":
        return casts, rounds, {k: {"start": facts["ult_start"] and turned(name, facts["ult_start"]),
                                   "kills": [turned(name, u, ("x", "y"), ("victim_x", "victim_y")) for u in facts["ults"]]} for k, facts in rounds.items()}
    return casts, rounds, hits


if __name__ == "__main__":
    agent, *wanted = sys.argv[1:] if sys.argv[1:2] and sys.argv[1] in FOLDERS else ["killjoy", *sys.argv[1:]]
    wanted = wanted or agent_series(agent)
    with ProcessPoolExecutor(6) as pool:
        for series, (n, casts) in zip(wanted, pool.map(partial(gather, agent), wanted)):
            print(series, n, f"{agent.title()} defence rounds,", casts, "casts")
