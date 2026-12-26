"""Count FlyQuest Red's Killjoy setup on Haven defence by room, and turn the spots into smooth heat.

Needs `python parse_match.py all` first.
"""
import csv
import math
import statistics
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from functools import partial

from callouts import area
from haven_outline import BARRIERS, OUTLINE, WALLS
from landing import bursts, centre, floor_heights, land
from parse_match import FLYQUEST_RED, OUT, read_rounds
from pick import maps

haven_area = partial(area, "haven")
GRID = 25  # heat cell, in cm
BLUR = 150  # how far one spot spreads, in cm
LANDING_BLUR = 300  # wider, as an estimated landing is off by about 5 m
EYE = 120  # assumed aim height above the floor, in cm; the feed does not give it
KEEP = {"turret": 1, "alarmbot": 1, "nanoswarm": 2}  # how many can be out at once


def open_floor():
    """Return the grid cells a player can stand in before the round. Walls and barriers are left out."""
    edges = [(a, b) for loop in OUTLINE for a, b in zip(loop, loop[1:] + loop[:1])]
    ys = [y for (_, y), _ in edges]
    cells = set()
    for row in range(min(ys) // GRID, max(ys) // GRID + 1):
        y = (row + .5) * GRID
        cross = sorted(x0 + (y - y0) * (x1 - x0) / (y1 - y0) for (x0, y0), (x1, y1) in edges if (y0 <= y) != (y1 <= y))
        for left, right in zip(cross[::2], cross[1::2]):
            cells.update((col, row) for col in range(math.ceil(left / GRID - .5), math.floor(right / GRID - .5) + 1))
    for (x0, y0), (x1, y1) in WALLS + BARRIERS:
        steps = max(1, round(math.dist((x0, y0), (x1, y1)) / 10))
        for i in range(steps + 1):
            cells.discard((int((x0 + (x1 - x0) * i / steps) // GRID), int((y0 + (y1 - y0) * i / steps) // GRID)))
    return cells


def heat(places, floor, blur=BLUR):
    """Blur {(x, y): rounds} into {cell: weight}. Heat only reaches cells with a clear line to the spot."""
    out = {}
    reach = round(2.5 * blur / GRID)
    for (x, y), rounds in places.items():
        col, row = int(x // GRID), int(y // GRID)
        for c in range(col - reach, col + reach + 1):
            for r in range(row - reach, row + reach + 1):
                dx, dy = (c + .5) * GRID - x, (r + .5) * GRID - y
                far = math.hypot(dx, dy)
                if far > 2.5 * blur or (c, r) not in floor:
                    continue
                # the first 50 cm is skipped, as players lean right on walls and barriers
                if all((int((x + dx * d / far) // GRID), int((y + dy * d / far) // GRID)) in floor
                       for d in range(50, int(far), GRID)):
                    out[c, r] = out.get((c, r), 0) + len(rounds) * math.exp(-far ** 2 / (2 * blur ** 2))
    return out


def last_casts(casts, ability):
    """Return {(game_id, round): [cast, ...]}, the last placements of each buy phase."""
    by_round = {}
    for c in sorted(casts, key=lambda c: c["occurred_at"]):
        if c["ability"] == ability and float(c["seconds"]) < 0 and c["x"]:
            by_round.setdefault((c["game_id"], c["round"]), []).append(c)
    return {key: found[-KEEP[ability]:] for key, found in by_round.items()}


def rounds_at(casts, ability, place, at=("x", "y")):
    """Return {place: [(game_id, round), ...]}. `at` names the columns: where the player stood, or land_x and land_y."""
    places = {}
    for key, found in last_casts(casts, ability).items():
        for p in {place(float(c[at[0]]), float(c[at[1]])) for c in found}:
            places.setdefault(p, []).append(key)
    return places


def turret_aims(casts, floor):
    """Estimate where the turret goes, once per room, from the spot used most.

    Only for 10 or more rounds cast within 1.5 m of one point, with 80% aimed within 20 degrees of the middle aim.
    The feed gives aim, not the landing spot, so the end point follows the aim down to a flat floor.
    """
    rooms, aims = {}, []
    for (c,) in last_casts(casts, "turret").values():
        spot = float(c["x"]), float(c["y"])
        rooms.setdefault(haven_area(*spot), []).append((spot, [float(c[k]) for k in ("view_x", "view_y", "view_z")]))
    for room, found in rooms.items():
        near = max(([f for f in found if math.dist(f[0], p) <= 150] for p, _ in found), key=len)
        x, y, vx, vy, vz = (statistics.mean(v) for v in zip(*(p + tuple(view) for p, view in near)))
        middle = math.atan2(vy, vx)
        steady = sum(math.cos(math.atan2(v[1], v[0]) - middle) >= math.cos(math.radians(20)) for _, v in near)
        if len(near) < 10 or steady < .8 * len(near) or vz >= 0:
            continue
        reach = EYE * math.hypot(vx, vy) / -vz
        end = x, y
        for d in range(0, int(reach) + 1, 10):  # stops at the first wall or barrier
            step = x + d * math.cos(middle), y + d * math.sin(middle)
            if d > 50 and (int(step[0] // GRID), int(step[1] // GRID)) not in floor:
                break
            end = step
        aims.append({"room": room, "rounds": len(near), "from": [round(x, -1), round(y, -1)], "to": [round(v, -1) for v in end]})
    return aims


def rounds_per_place(casts, ability, place):
    return Counter({p: len(rounds) for p, rounds in rounds_at(casts, ability, place).items()})


def add_landings(casts, everyone, floor):
    """Give each nanoswarm cast an estimated landing spot, land_x and land_y, moved to the nearest open floor."""
    height = floor_heights(everyone)
    for c in casts:
        if c["ability"] == "nanoswarm":
            x, y = land(c, height)
            if (int(x // GRID), int(y // GRID)) not in floor:
                col, row = min(floor, key=lambda f: math.dist(((f[0] + .5) * GRID, (f[1] + .5) * GRID), (x, y)))
                x, y = (col + .5) * GRID, (row + .5) * GRID
            c["land_x"], c["land_y"] = x, y


def effects(casts, hits, ability):
    """Return [(cast, seconds after the barriers, damage, players hit)] for buy-phase gadgets that did damage."""
    placed, everything, out = last_casts(casts, ability), {}, []
    for c in casts:
        if c["ability"] == ability:
            everything.setdefault((c["game_id"], c["round"]), []).append(c)
    for key, found in placed.items():
        mine = [h for h in hits.get(key, []) if h["gadget"] == ability]
        for burst in bursts(mine) if ability == "nanoswarm" else [mine] if mine else []:
            before = sorted((c for c in everything[key] if datetime.fromisoformat(c["occurred_at"]) < burst[0]["at"]),
                            key=lambda c: c["occurred_at"])[-KEEP[ability]:]
            at = centre(burst)
            # with two swarms out, the one that landed nearer did it
            cast = min(before, key=lambda c: math.dist(at, (c["land_x"], c["land_y"])) if at and "land_x" in c else 0, default=None)
            if cast in found:  # one placed again after the barriers drop is not part of the setup
                out.append((cast, burst[0]["live"], sum(h["damage"] for h in burst), len({h["victim"] for h in burst})))
    return out


def load():
    """Return FlyQuest Red's Killjoy defence casts on Haven, the rounds those cover, and their gadget hits."""
    casts, rounds, hits = [], {}, {}
    haven = [g for g in maps if g["map"] == "haven"]
    with ProcessPoolExecutor(4) as pool:
        parsed = list(pool.map(read_rounds, [g["series_id"] for g in haven]))
    for g, games in zip(haven, parsed):
        with open(OUT / f"casts_{g['series_id']}.csv", newline="", encoding="utf-8") as f:
            casts += [c for c in csv.DictReader(f) if c["game_id"] == g["game_id"] and c["x"]]
        for r in games[g["game_id"]]:
            for p in r["players"].values():
                if not r["void"] and (p["team_id"], p["side"], p["agent"]) == (FLYQUEST_RED, "defender", "killjoy"):
                    key = g["game_id"], str(r["number"])
                    rounds[key] = (p["player"], g["session_valid"])
                    hits[key] = [h | {"live": (h["at"] - r["live"]).total_seconds()} for h in r["hits"]
                                 if r["players"][h["by"]]["team_id"] == FLYQUEST_RED and (not r["won"] or h["at"] < r["won"])]
    killjoy = [c for c in casts if (c["team_id"], c["agent"]) == (FLYQUEST_RED, "killjoy")
               and (c["game_id"], c["round"]) in rounds and c["after_round"] == "False"]
    add_landings(killjoy, casts, open_floor())
    return killjoy, rounds, hits


def check():
    floor = open_floor()
    spread = heat({(-450, -8200): [1]}, floor)
    assert max(spread, key=spread.get) in {(-18 + i, -328 + j) for i in (-1, 0) for j in (-1, 0)}
    assert not any(area("haven", c * GRID, r * GRID) == "Mid Doors" for c, r in spread)  # the barrier stops it
    aimed = [{"game_id": "g", "round": str(i), "occurred_at": "a", "x": -430, "y": -8190, "ability": "turret", "seconds": -5,
              "view_x": .6, "view_y": -.7, "view_z": -.36} for i in range(10)]
    assert [(a["room"], a["rounds"]) for a in turret_aims(aimed, floor)] == [("C Garage", 10)]
    assert not turret_aims(aimed[:9], floor)  # too few rounds to draw
    here = lambda x, y: x

    def c(rnd, at, x, ability="turret", seconds=-5):
        return {"game_id": "g", "round": rnd, "occurred_at": at, "x": x, "y": 0, "ability": ability, "seconds": seconds}
    casts = [c("1", "a", 0), c("1", "b", 5000), c("2", "a", 5000), c("2", "c", 0, seconds=3)]
    assert rounds_per_place(casts, "turret", here) == {5000: 2}  # last placement wins, live casts ignored
    swarms = [c("1", t, x, "nanoswarm") for t, x in (("a", 0), ("b", 5000), ("c", 5000))]
    assert rounds_per_place(swarms, "nanoswarm", here) == {5000: 1}  # a round counts once per place


if __name__ == "__main__":
    check()
    killjoy, rounds, hits = load()
    for ability in ("turret", "nanoswarm"):
        found = effects(killjoy, hits, ability)
        print(ability, "did damage in", len({(c["game_id"], c["round"]) for c, *_ in found}), "rounds")
        for c, at, damage, players in sorted(found, key=lambda f: (f[0]["occurred_at"], f[1])):
            stood = haven_area(float(c["x"]), float(c["y"]))
            print(f"   {c['series']} round {c['round']}: {at:.0f}s, {damage} damage, {players} hit, stood {stood}"
                  + (f", landed {haven_area(c['land_x'], c['land_y'])}" if "land_x" in c else ""))
    groups = {"all": rounds, "valid only": {k: v for k, v in rounds.items() if v[1] == "True"}}
    groups |= {name: {k: v for k, v in rounds.items() if v[0] == name} for name in sorted({v[0] for v in rounds.values()})}
    for label, group in groups.items():
        print(f"{label}: {len(group)} defence rounds, {len({g for g, _ in group})} maps")
        casts = [c for c in killjoy if (c["game_id"], c["round"]) in group]
        for ability in KEEP:
            print("  ", ability, dict(rounds_per_place(casts, ability, haven_area).most_common()))
