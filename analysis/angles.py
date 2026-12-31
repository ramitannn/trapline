"""Where a defending Operator likely looks as the round starts, learned from where pros shot from the same spot.

The feed records no view direction, but it records both players at a kill. So from the kills in out/weapons/ (run weapons.py
first) the way most early shots went is taken as the angle held. `python analysis/angles.py` prints how well that does on
kills from series the rule has not seen, beside the older idea of facing the nearest barrier.
"""
import json
import math
import statistics
from functools import cache

from callouts import PLANS, area, turn
from facing import bearing, blocked, facing
from parse_match import FLYQUEST_RED, OUT
from pick import current

NEAR = 500  # cm. Shots count from this close to the spot, or by players who started this close to it and to where they shot
EARLY = 40  # seconds
LEAST = 5  # shots needed to say anything
WIDE = 25  # degrees to each side that count as the same angle
FOLDER = OUT / "weapons"


def off(a, b):
    return abs((a - b + 180) % 360 - 180)


@cache
def shots(map_name):
    """Return [{"from": [spot, ...], "to", "seconds", "series", "start", "bearing"}, ...], one per defence Operator kill before the plant."""
    found = []
    for path in sorted(FOLDER.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        starts = {(s["game_id"], s["round"], s["player_id"]): turn(map_name, *s["at"]) for s in data["starts"]
                  if (s["map"], s["side"], s["weapon"]) == (map_name, "defender", "operator")}
        for k in data["kills"]:
            if (k["map"], k["side"], k["weapon"], k["after_plant"]) != (map_name, "defender", "operator", False) or k["seconds"] > EARLY or k["game_id"] not in current():
                continue
            at, to = turn(map_name, *k["at"]), turn(map_name, *k["to"])
            start = starts.get((k["game_id"], k["round"], k["player_id"]))
            if start and math.dist(start, at) > NEAR:
                start = None
            found.append({"from": [at, start] if start else [at], "to": to, "seconds": k["seconds"], "series": path.stem,
                          "start": start, "bearing": bearing(at, to), "team_id": k["team_id"]})
    return found


def held(map_name, at, without=None):
    """Return the angle pros mostly shot along from a spot: its bearing, the shots along it, all shots, and the room it hits. None if unclear."""
    near = []
    for s in shots(map_name):
        if s["series"] != without:
            spot = min(s["from"], key=lambda p: math.dist(p, at))
            if math.dist(spot, at) <= NEAR and not blocked(map_name, spot, at):
                near.append((bearing(spot, s["to"]), s["to"]))
    if len(near) < LEAST:
        return None
    best = max((b for b, _ in near), key=lambda b: sum(off(b, other) <= WIDE for other, _ in near))
    middle = best + statistics.median((b - best + 180) % 360 - 180 for b, _ in near if off(b, best) <= WIDE)
    along = [area(map_name, *to) for b, to in near if off(b, middle) <= WIDE]
    if len(along) * 2 <= len(near):  # no angle has most of the shots
        return None
    return {"bearing": middle, "shots": len(along), "of": len(near), "to": max(sorted(set(along)), key=along.count)}


def score():
    """Return, for each early kill close to its start spot, how many degrees off each rule was: (held or None, nearest barrier)."""
    found = []
    for name in PLANS:
        for s in shots(name):
            if s["start"] and s["seconds"] <= 20 and PLANS[name].BARRIERS:
                guess = held(name, s["start"], s["series"])
                found.append((guess and off(guess["bearing"], s["bearing"]), off(facing(name, s["start"]), s["bearing"]), s["team_id"] == FLYQUEST_RED))
    return found


def score_ults():
    """The same for kills with Chamber's ult, which held() has not learned from, by the spot the shot came from. Needs `pros.py chamber`."""
    found = []
    for path in sorted((OUT / "pros" / "chamber").glob("*.json")):
        for game, _, r in json.loads(path.read_text(encoding="utf-8"))["rounds"]:
            for k in r["ults"] if game in current() and PLANS[r["map"]].BARRIERS else []:
                if k["seconds"] <= 20 and k["x"] is not None and k["victim_x"] is not None:
                    at = turn(r["map"], k["x"], k["y"])
                    shot, guess = bearing(at, turn(r["map"], k["victim_x"], k["victim_y"])), held(r["map"], at, path.stem)
                    found.append((guess and off(guess["bearing"], shot), off(facing(r["map"], at), shot), r["team_id"] == FLYQUEST_RED))
    return found


def check():
    long, corner = held("haven", (6950, -7850)), held("haven", (-3350, -9400))
    assert long["to"] == "A Long" and corner["to"] == "C Long"  # A Site by its barrier, and the back of C Site
    assert off(350, 10) == 20


if __name__ == "__main__":
    check()
    for gun, results in (("Operator", score()), ("Chamber's ult", score_ults())):
        told = [r for r in results if r[0] is not None]
        print(f"{gun}: {len(told)} of {len(results)} early kills had an answer, {sum(r[2] for r in told)} of them by FlyQuest Red")
        for name, misses in (("pros' shots", [r[0] for r in told]), ("nearest barrier", [r[1] for r in told])):
            print(f"{name}: middle miss {statistics.median(misses):.0f} degrees, within 25 {sum(m <= 25 for m in misses)}, within 50 {sum(m <= 50 for m in misses)}")
