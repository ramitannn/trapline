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
from landing import CURVES, bursts, centre, floor_heights, land
from parse_match import DATA, FLYQUEST_RED, OUT, envelopes, read_rounds
from pick import maps, rows

haven_area = partial(area, "haven")
GRID = 25  # heat cell, in cm
BLUR = 150  # how far one spot spreads, in cm
LANDING_BLUR = 300  # wider, as an estimated landing is off by about 5 m
EYE = 170  # aim height above the floor, in cm. Fitted, with REACH, to 20 gadgets on the video of 2934574 map 5
# How far a gadget can be placed, in cm: the "Targeting Range" listed for each at valorant.gs. On that video 450 fits
# the turrets best. The alarmbots there rule out 900 but not more than 1000.
# No source lists one for Chamber's Trademark. Followed to the first wall, barrier or floor, 96% of 2243 buy-phase aims on six maps end within
# 13 m, with 304 between 12 and 13 m, 66 in the next metre and 11 in the one after. Not checked on video.
REACH = {"turret": 450, "alarmbot": 1000, "trademark": 1300}
AIM = ("x", "y"), ("view_x", "view_y"), ("to_x", "to_y")  # the last is where a teleport ended
KEEP = {"turret": 1, "alarmbot": 1, "nanoswarm": 2, "trapwire": 2, "spycam": 1, "cyber-cage": 2, "trademark": 1, "shear": 1, "razorvine": 2,
        "toxic-screen": 1, "poison-cloud": 1}  # how many can be out at once
# Seconds after the barriers drop that still count as set up before the round. Of 5,349 pro rounds with a Poison Cloud only after the drop, 4,820 have it within 2.
GRACE = {"poison-cloud": 2}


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


@cache
def numbered(floor):
    """Return the floor with one number per cell, as a walk looks up millions: (column 0, row 0, cells per column, open or not)."""
    left, top = min(c for c, _ in floor) - 1, min(r for _, r in floor) - 1
    high = max(r for _, r in floor) - top + 2
    is_open = bytearray((max(c for c, _ in floor) - left + 2) * high)
    for c, r in floor:
        is_open[(c - left) * high + r - top] = 1
    return left, top, high, is_open


@cache
def line(wide, high, odd_c, odd_r, per_column):
    """Return the cells on a straight line as steps in cell numbers. Python rounds a half to the even side, so odd and even starts differ."""
    steps = 2 * max(abs(wide), abs(high)) or 1
    return tuple(dict.fromkeys((round(odd_c + wide * i / steps) - odd_c) * per_column + round(odd_r + high * i / steps) - odd_r
                               for i in range(steps)))


def walk(floor, start, limit):
    """Return {cell: distance in cells} for the shortest way there on foot, up to a limit."""
    left, top, high, is_open = numbered(floor)
    first = (start[0] - left) * high + start[1] - top
    corner, best, done, queue = {first: first}, {first: 0}, {}, [(0, first)]  # corner: the last turn on the way
    around = [(i * high + j, i * high, j) for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))]
    while queue:
        far, cell = heappop(queue)
        if cell in done:
            continue
        done[cell] = far
        for step, i, j in around:
            to = cell + step
            if to in done or not (is_open[to] and is_open[cell + i] and is_open[cell + j]):
                continue
            known = best.get(to, limit + 1e-9)
            c, r = divmod(to, high)
            for turn in (corner[cell], cell):  # straight from the last turn if it can be seen, else turn here
                tc, tr = divmod(turn, high)
                there = done[turn] + math.hypot(c - tc, r - tr)
                if there >= known:
                    break
                if turn != cell:
                    if not all([is_open[turn + k] for k in line(c - tc, r - tr, (tc + left) & 1, (tr + top) & 1, high)]):
                        continue
                best[to], corner[to] = there, turn
                heappush(queue, (there, to))
                break
    return {(cell // high + left, cell % high + top): far for cell, far in done.items()}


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


def first_teleports(casts):
    """Return {(game_id, round): [cast]} for rounds whose first Rendezvous after the barriers dropped was a teleport.

    The feed has no cast for putting the anchor down, so where the first teleport ended is the only record of it. It is exact
    enough: 570 of 1971 first teleports ended within 25 cm of one from another round of the same game, as a practised spot would.
    A cast that moves nobody is taken to be the anchor picked up: it starts the same cooldown, and what is put down next is another anchor."""
    first = {}
    for c in sorted(casts, key=lambda c: c["occurred_at"]):
        if c["ability"] == "rendezvous" and float(c["seconds"]) >= 0:
            first.setdefault((c["game_id"], c["round"]), c)
    return {key: [c] for key, c in first.items() if c.get("to_x") not in (None, "")}


def last_casts(casts, ability):
    """Return {(game_id, round): [cast, ...]}, the last placements of each buy phase, and of GRACE after it. For Arc Rose, every use in the round.

    The feed never has an Arc Rose before the barriers drop, in 7,881 rounds, and players aim at walls from 0 to 50 m away when it is used.
    So it is taken to record the flash, not the rose being put down."""
    if ability == "rendezvous":
        return first_teleports(casts)
    if ability == "arc-rose":
        used = {}
        for c in casts:
            if c["ability"] == ability and float(c["seconds"]) >= 0 and c["x"]:
                used.setdefault((c["game_id"], c["round"]), []).append(c)
        return used
    by_round = {}
    for c in sorted(casts, key=lambda c: c["occurred_at"]):
        if c["ability"] == ability and (float(c["seconds"]) < 0 or float(c["seconds"]) <= GRACE.get(ability, -1)) and c["x"]:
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


def usual_spots(places, room=haven_area, least=5, on_floor=lambda x, y: True):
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
            # rounded to 50 cm, so the page holds no exact positions, but never into a wall, where nothing is in view, or the next room
            col, row = (round(v / 50) * 50 for v in best)
            near_by = [[col, row]] + sorted(([col + dx, row + dy] for dx in range(-100, 101, 50) for dy in range(-100, 101, 50)), key=lambda p: math.dist(p, best))
            near_by = [p for p in near_by if room(*p) == name] or near_by
            usual.append({"room": name, "rounds": rounds, "at": next((p for p in near_by if on_floor(*p)), near_by[0])})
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


def wall_ahead(x, y, dx, dy, floor):
    """Return the floor just behind a wall 0.5 to 2 m thick within turret reach along the aim: the turret goes on top and looks out over it.
    On Ascent 9 of the 12 players hit by turrets put up so from Defender Spawn could be seen from there, and none from where the player stood."""
    is_floor = lambda far: (int((x + dx * far) // GRID), int((y + dy * far) // GRID)) in floor
    near = next((far for far in range(50, REACH["turret"] + 1, 10) if not is_floor(far)), None)
    past = near and next((far for far in range(near, near + 201, 10) if is_floor(far)), None)
    if past and past - near >= 50:  # thinner is a barrier or a ledge
        return x + dx * (past + 10), y + dy * (past + 10)


def place(cast, height, floor, boxes=PLANS["haven"].BOXES):
    """Follow the aim to the floor, stopping at walls, barriers and the gadget's reach.
    Aimed up, it goes on the box ahead, a turret also on a thin wall, or None if there is neither."""
    x, y, z, vx, vy, vz = (float(cast[k]) for k in ("x", "y", "z", "view_x", "view_y", "view_z"))
    flat = math.hypot(vx, vy)
    if vz >= 0:
        return box_ahead(x, y, vx / flat, vy / flat, boxes) or (wall_ahead(x, y, vx / flat, vy / flat, floor) if cast["ability"] == "turret" else None)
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
        if c["ability"] in CURVES:
            x, y = land(c, height, CURVES[c["ability"]])
            if (int(x // GRID), int(y // GRID)) not in floor:
                col, row = min(floor, key=lambda f: math.dist(((f[0] + .5) * GRID, (f[1] + .5) * GRID), (x, y)))
                x, y = (col + .5) * GRID, (row + .5) * GRID
            c["land_x"], c["land_y"] = x, y
        elif c["ability"] == "rendezvous" and c.get("to_x") not in (None, ""):
            c["land_x"], c["land_y"] = c["to_x"], c["to_y"]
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
        for burst in bursts(mine) if ability in CURVES else [mine] if mine else []:
            before = sorted((c for c in everything[key] if datetime.fromisoformat(c["occurred_at"]) < burst[0]["at"]),
                            key=lambda c: c["occurred_at"])[-KEEP[ability]:]
            at = centre(burst)
            # with two out, the one that landed nearer did it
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
    assert usual_spots({(110, 0): range(9)}, lambda x, y: "Room", 5, lambda x, y: x > 105)[0]["at"] == [150, 0]
    here = lambda x, y: x

    def c(rnd, at, x, ability="turret", seconds=-5):
        return {"game_id": "g", "round": rnd, "occurred_at": at, "x": x, "y": 0, "ability": ability, "seconds": seconds}
    casts = [c("1", "a", 0), c("1", "b", 5000), c("2", "a", 5000), c("2", "c", 0, seconds=3)]
    assert rounds_per_place(casts, "turret", here) == {5000: 2}  # last placement wins, live casts ignored
    swarms = [c("1", t, x, "nanoswarm") for t, x in (("a", 0), ("b", 5000), ("c", 5000))]
    assert rounds_per_place(swarms, "nanoswarm", here) == {5000: 1}  # a round counts once per place
    jumps = [c("1", "a", 0, "rendezvous", 5) | {"to_x": 9}, c("1", "b", 0, "rendezvous", 9) | {"to_x": 7}, c("2", "a", 0, "rendezvous", 5) | {"to_x": None},
             c("2", "b", 0, "rendezvous", 9) | {"to_x": 7}, c("3", "a", 0, "rendezvous", -5) | {"to_x": 9}]
    clouds = [{"game_id": "g", "round": str(n), "ability": a, "occurred_at": str(n), "seconds": s, "x": 1} for n, (a, s) in enumerate((("poison-cloud", -1), ("poison-cloud", 2), ("poison-cloud", 2.1), ("toxic-screen", 0)))]
    assert ([k[1] for k in last_casts(clouds, "poison-cloud")], last_casts(clouds, "toxic-screen")) == (["0", "1"], {})
    assert {k[1]: found[0]["to_x"] for k, found in last_casts(jumps, "rendezvous").items()} == {"1": 9}  # the first one, only if it moved them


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
        for ability in ("turret", "alarmbot", "nanoswarm"):
            print("  ", ability, dict(rounds_per_place(casts, ability, haven_area).most_common()))
