"""Count FlyQuest Red's Killjoy setup on defence by room, and turn the spots into smooth heat.

Needs `python analysis/parse_match.py all` first.
"""
import csv
import math
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from functools import cache, partial
from heapq import heappop, heappush

from callouts import PLANS, area, turned
from landing import bursts, centre, floor_heights, land
from parse_match import DATA, FLYQUEST_RED, OUT, envelopes, read_rounds
from pick import maps, rows

haven_area = partial(area, "haven")
GRID = 25  # heat cell, in cm
BLUR = 150  # how far one spot spreads, in cm
LANDING_BLUR = 300  # wider, as an estimated landing is off by about 5 m
EYE = 170  # aim height above the floor, in cm. Fitted, with REACH, to 20 gadgets on the video of 2934574 map 5
# How far a gadget can be placed, in cm: the "Targeting Range" listed for each at valorant.gs. On that video 450 fits
# the turrets best. The alarmbots there rule out 900 but not more than 1000.
REACH = {"turret": 450, "alarmbot": 1000}
AIM = ("x", "y"), ("view_x", "view_y")
KEEP = {"turret": 1, "alarmbot": 1, "nanoswarm": 2}  # how many can be out at once


@cache
def open_floor(name="haven", ledges=True):
    """Return the grid cells a player can stand in before the round. Walls, barriers and, if asked, ledges are left out."""
    plan = PLANS[name]
    edges = [(a, b) for loop in plan.OUTLINE for a, b in zip(loop, loop[1:] + loop[:1])]
    ys = [y for (_, y), _ in edges]
    cells = set()
    for row in range(min(ys) // GRID, max(ys) // GRID + 1):
        y = (row + .5) * GRID
        cross = sorted(x0 + (y - y0) * (x1 - x0) / (y1 - y0) for (x0, y0), (x1, y1) in edges if (y0 <= y) != (y1 <= y))
        for left, right in zip(cross[::2], cross[1::2]):
            cells.update((col, row) for col in range(math.ceil(left / GRID - .5), math.floor(right / GRID - .5) + 1))
    for (x0, y0), (x1, y1) in (piece for line in plan.WALLS + plan.BARRIERS + (plan.LEDGES if ledges else []) for piece in zip(line, line[1:])):
        steps = max(1, round(math.dist((x0, y0), (x1, y1)) / 10))
        for i in range(steps + 1):
            cells.discard((int((x0 + (x1 - x0) * i / steps) // GRID), int((y0 + (y1 - y0) * i / steps) // GRID)))
    return frozenset(cells)


def clear(floor, a, b):
    """True if the straight line between two cells stays on the floor."""
    (c, r), wide, high = a, b[0] - a[0], b[1] - a[1]
    steps = 2 * max(abs(wide), abs(high)) or 1
    for i in range(steps):  # a plain loop, as this runs millions of times
        if (round(c + wide * i / steps), round(r + high * i / steps)) not in floor:
            return False
    return True


def walk(floor, start, limit):
    """Return {cell: distance in cells} for the shortest way there on foot, up to a limit."""
    corner, best, done, queue = {start: start}, {start: 0}, {}, [(0, start)]  # corner: the last turn on the way
    while queue:
        far, cell = heappop(queue)
        if cell in done:
            continue
        done[cell] = far
        c, r = cell
        for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            to = (c + i, r + j)
            if to in done or to not in floor or (c + i, r) not in floor or (c, r + j) not in floor:
                continue
            known = best.get(to, limit + 1e-9)
            for turn in (corner[cell], cell):  # straight from the last turn if it can be seen, else turn here
                there = done[turn] + math.dist(turn, to)
                if there >= known:
                    break
                if turn == cell or clear(floor, turn, to):
                    best[to], corner[to] = there, turn
                    heappush(queue, (there, to))
                    break
    return done


@cache
def spread(floor, start, blur):
    """Return [(cell, weight), ...] for one spot. Heat fades with walking distance."""
    return [(cell, math.exp(-(far * GRID) ** 2 / (2 * blur ** 2))) for cell, far in walk(floor, start, 3.5 * blur / GRID).items()]


def heat(places, floor, blur=BLUR):
    """Blur {(x, y): rounds} into {cell: weight}. Heat fades with walking distance, so it bends round corners and never passes a wall."""
    out = {}
    for (x, y), rounds in places.items():
        col, row = int(x // GRID), int(y // GRID)
        near = [(c, r) for c in range(col - 4, col + 5) for r in range(row - 4, row + 5) if (c, r) in floor]
        if not near:
            continue
        # players lean on walls and barriers, so start from the closest open cell
        start = min(near, key=lambda c: math.dist(((c[0] + .5) * GRID, (c[1] + .5) * GRID), (x, y)))
        for cell, weight in spread(floor, start, blur):
            out[cell] = out.get(cell, 0) + len(rounds) * weight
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
        for p in {place(float(c[at[0]]), float(c[at[1]])) for c in found if at[0] in c}:
            places.setdefault(p, []).append(key)
    return places


def rounds_per_place(casts, ability, place):
    return Counter({p: len(rounds) for p, rounds in rounds_at(casts, ability, place).items()})


def usual_spots(places, room=haven_area, least=5):
    """Return the busiest spots of each room: 5 or more rounds, or `least`, within 1.5 m, and 3 m or more apart, so none counts twice."""
    rooms, usual = {}, []
    for p, rounds in places.items():
        rooms.setdefault(room(*p), {})[p] = len(rounds)
    for name, spots in rooms.items():
        near = {p: sum(n for q, n in spots.items() if math.dist(p, q) <= 150) for p in spots}
        while near and max(near.values()) >= least:
            best = max(near, key=near.get)
            rounds = near[best]
            near = {p: n for p, n in near.items() if math.dist(p, best) > 300}
            # rounded to 50 cm, so the page holds no exact positions
            usual.append({"room": name, "rounds": rounds, "at": [round(v / 50) * 50 for v in best]})
    return usual


def box_ahead(x, y, dx, dy, boxes):
    """Return a point 50 cm onto the first box within turret reach along the aim, or its middle if it is thin."""
    found = []
    for box in boxes:
        hits = []
        for (x0, y0), (x1, y1) in zip(box, box[1:] + box[:1]):
            side = dx * (y1 - y0) - dy * (x1 - x0)
            if side:
                far = ((x0 - x) * (y1 - y0) - (y0 - y) * (x1 - x0)) / side
                along = ((x0 - x) * dy - (y0 - y) * dx) / side
                if far >= 0 and 0 <= along <= 1:
                    hits.append(far)
        if hits and min(hits) <= REACH["turret"]:
            found.append((min(hits), min(50, (max(hits) - min(hits)) / 2)))
    if found:
        far = sum(min(found))
        return x + dx * far, y + dy * far


def place(cast, height, floor, boxes=PLANS["haven"].BOXES):
    """Follow the aim to the floor, stopping at walls, barriers and the gadget's reach. Aimed up, it goes on the box ahead, or None if there is none."""
    x, y, z, vx, vy, vz = (float(cast[k]) for k in ("x", "y", "z", "view_x", "view_y", "view_z"))
    flat = math.hypot(vx, vy)
    if vz >= 0:
        return box_ahead(x, y, vx / flat, vy / flat, boxes)
    end = x, y
    for far in range(0, int(REACH[cast["ability"]] * flat) + 1, 10):
        step = x + vx / flat * far, y + vy / flat * far
        if far > 50 and (int(step[0] // GRID), int(step[1] // GRID)) not in floor:
            break
        end = step
        if z + EYE + far * vz / flat <= height(*step, z):
            break
    return end


def every_match(name):
    """Return where players stood for each cast in every recorded match on a map, all teams, for its floor heights."""
    games = {g["game_id"]: g["series_id"] for g in rows("games.csv") if g["map"] == name}
    with ProcessPoolExecutor(4) as pool:
        found = pool.map(cast_spots, sorted(set(games.values())), chunksize=4)
        return [turned(name, spot) for game, spot in (pair for pairs in found for pair in pairs) if game in games]


def cast_spots(series):
    return [(c["game_id"], c["interpolated"]["position"])
            for c in envelopes(DATA / "val-ability-supplements" / f"{series}.jsonl.zst") if c["quality"] == "ok"]


def add_landings(casts, everyone, floor, boxes):
    """Give every cast an estimated spot, land_x and land_y. A gadget placed by hand and aimed up with no box ahead gets none."""
    height = floor_heights(everyone)
    for c in casts:
        if c["ability"] == "nanoswarm":
            x, y = land(c, height)
            if (int(x // GRID), int(y // GRID)) not in floor:
                col, row = min(floor, key=lambda f: math.dist(((f[0] + .5) * GRID, (f[1] + .5) * GRID), (x, y)))
                x, y = (col + .5) * GRID, (row + .5) * GRID
            c["land_x"], c["land_y"] = x, y
        elif c["ability"] in REACH and (spot := place(c, height, floor, boxes)):
            c["land_x"], c["land_y"] = spot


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


def load(name="haven"):
    """Return FlyQuest Red's Killjoy defence casts on a map, the rounds those cover, and their gadget hits."""
    casts, rounds, hits = [], {}, {}
    played = [g for g in maps if g["map"] == name]
    with ProcessPoolExecutor(4) as pool:
        parsed = list(pool.map(read_rounds, [g["series_id"] for g in played]))
    for g, games in zip(played, parsed):
        with open(OUT / f"casts_{g['series_id']}.csv", newline="", encoding="utf-8") as f:
            casts += [turned(name, c, *AIM) for c in csv.DictReader(f) if c["game_id"] == g["game_id"] and c["x"]]
        for r in games[g["game_id"]]:
            for p in r["players"].values():
                if not r["void"] and (p["team_id"], p["side"], p["agent"]) == (FLYQUEST_RED, "defender", "killjoy"):
                    key = g["game_id"], str(r["number"])
                    rounds[key] = (p["player"], g["session_valid"])
                    hits[key] = [h | {"to": turned(name, h["to"]), "live": (h["at"] - r["live"]).total_seconds()} for h in r["hits"]
                                 if r["players"][h["by"]]["team_id"] == FLYQUEST_RED and (not r["won"] or h["at"] < r["won"])]
    killjoy = [c for c in casts if (c["team_id"], c["agent"]) == (FLYQUEST_RED, "killjoy")
               and (c["game_id"], c["round"]) in rounds and c["after_round"] == "False"]
    # Haven keeps the heights its aim was checked with. Ascent has two matches, too few for the whole floor.
    add_landings(killjoy, casts if name == "haven" else every_match(name), open_floor(name), PLANS[name].BOXES)
    return killjoy, rounds, hits


def check():
    floor = open_floor()
    spread = heat({(-450, -8200): [1]}, floor)
    assert max(spread, key=spread.get) in {(-18 + i, -328 + j) for i in (-1, 0) for j in (-1, 0)}
    assert not any(area("haven", c * GRID, r * GRID) == "Mid Doors" for c, r in spread)  # the barrier stops it
    # a swarm in front of the 1 m step at A Site on Ascent: its heat is cut there only while ledges count
    past = lambda ledges: sum(w for (_, r), w in heat({(5400, -6300): [1]}, open_floor("ascent", ledges), LANDING_BLUR).items() if r * GRID < -6600)
    assert past(True) < past(False) / 3
    aimed = {"ability": "turret", "x": -430, "y": -8190, "z": 0, "view_x": .6, "view_y": -.7, "view_z": -.36}
    x, y = place(aimed, lambda x, y, unknown: 0, floor)
    assert haven_area(x, y) == "C Garage" and 400 < math.dist((x, y), (-430, -8190)) < 450  # 1.7 m down at this aim
    level = {"ability": "turret", "x": 1900, "y": -9000, "z": 0, "view_x": 0, "view_y": 1, "view_z": -.01}
    assert 440 <= place(level | {"y": -8900}, lambda x, y, unknown: 0, floor)[1] + 8900 <= 450  # stops at its reach
    assert place(aimed | {"view_z": .4}, None, floor) is None  # aimed up, no box there
    x, y = place({"ability": "turret", "x": 2497, "y": -8569, "z": 400, "view_x": .89, "view_y": .38, "view_z": .26}, None, floor)
    assert 2720 <= x <= 2920 and -8500 <= y <= -8330  # on a box, seen on the VOD of 2934574 map 5, round 12
    assert usual_spots({(6250, -9200): range(9), (6300, -9200): [9], (1900, -8950): range(9)}) == [
        {"room": "A Site", "rounds": 10, "at": [6250, -9200]}, {"room": "B Site", "rounds": 9, "at": [1900, -8950]}]
    row = {(0, 0): range(6), (250, 0): range(5), (400, 0): range(4), (900, 0): range(4)}  # 900 has too few to mark
    assert [(u["rounds"], u["at"][0]) for u in usual_spots(row, lambda x, y: "Room")] == [(9, 250)]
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
