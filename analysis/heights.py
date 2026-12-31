"""Measure how high each map's boxes and floors are, into out/heights.json, and which boxes block a view.

`python analysis/heights.py` takes about a minute and needs `python analysis/weapons.py` first. The height is where players stood:
the supplement holds it for every ability cast, so a box nobody was seen on has none and never blocks.
"""
import json
import math
import random
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from statistics import median

from callouts import PLANS, inside, turn
from parse_match import DATA, OUT, envelopes
from pick import current, rows

PATH = OUT / "heights.json"
CELL = 200  # cm, floor height is kept per cell
HEAD = 170  # cm above its floor. A lower box hides nobody who stands
EYES = 150  # cm above what the watcher stands on
LATE = 100  # cm. A recorded spot can be a split second old, so a shooter this close to a box may have been on it
SEEN_PAST = .5  # a box that real kills cross at least this often, against made-up shots, does not block


def crossing(box, a, b):
    """Return the parts of the way from a to b, 0 to 1, where the line goes in and out of a box, or None."""
    dx, dy, at = b[0] - a[0], b[1] - a[1], []
    for (x0, y0), (x1, y1) in zip(box, box[1:] + box[:1]):
        wx, wy = x1 - x0, y1 - y0
        cross = dx * wy - dy * wx
        if cross:
            t, u = ((x0 - a[0]) * wy - (y0 - a[1]) * wx) / cross, ((x0 - a[0]) * dy - (y0 - a[1]) * dx) / cross
            if 0 <= t <= 1 and 0 <= u <= 1:
                at.append(t)
    return (min(at), max(at)) if len(at) > 1 else None


def reach(box, x, y):
    """How far a spot is from the frame around a box, 0 inside it."""
    xs, ys = zip(*box)
    return math.hypot(max(min(xs) - x, 0, x - max(xs)), max(min(ys) - y, 0, y - max(ys)))


def usual_height(heights):
    """The middle of the busiest 50 cm, so jumps and a second level do not count."""
    steps = Counter(z // 25 for z in heights)
    low = max(steps, key=lambda s: steps[s] + steps.get(s + 1, 0))
    return round(median(z for z in heights if low <= z // 25 <= low + 1))


def stood(series):
    """Return {map: {(x, y, z), ...}} where players were at a cast, without the ones going up or down."""
    maps, out = {g["game_id"]: g["map"] for g in rows("games.csv") if g["series_id"] == series}, defaultdict(set)
    path = DATA / "val-ability-supplements" / f"{series}.jsonl.zst"
    for cast in envelopes(path) if path.exists() else ():
        name = maps.get(cast["game_id"])
        for f in (cast["frame_before"], cast["frame_after"]) if name in PLANS else ():
            if f and abs(f["velocity"]["z"]) < 5:
                p = f["position"]
                out[name].add((*(round(v) for v in turn(name, p["x"], p["y"])), round(p["z"])))
    return dict(out)


def measure(name, points, kills):
    from facing import blocked  # facing reads this module's file
    boxes, cells = PLANS[name].BOXES, defaultdict(list)
    for p in points:
        cells[p[0] // CELL, p[1] // CELL].append(p)
    found = []
    for i, box in enumerate(boxes):
        xs, ys = zip(*box)
        near = [p for c in range(int(min(xs) - 150) // CELL, int(max(xs) + 150) // CELL + 1)
                for r in range(int(min(ys) - 150) // CELL, int(max(ys) + 150) // CELL + 1) for p in cells.get((c, r), ())]
        on = [p[2] for p in near if inside([box], *p[:2])]
        off = [p[2] for p in near if not any(inside([b], *p[:2]) for b in boxes)]
        found.append([usual_height(on), usual_height(off)] if len(on) >= 5 and len(off) >= 10 else [None, None])
    floor = {c: usual_height([p[2] for p in at]) for c, at in cells.items() if len(at) >= 3}
    # do real kills cross a tall box as often as shots made up from the same spots to other victims at a like distance?
    pick, real, chance = random.Random(3), Counter(), Counter()
    kills = [k for k in kills if math.dist(*k) > 300 and not blocked(name, *k)]
    tall = [i for i, (top, floor) in enumerate(found) if top is not None and top - floor >= HEAD]

    def add(count, a, b, weight):
        if inside(getattr(PLANS[name], "TUNNELS", []), *a):  # one floor over another, so how high the shooter stood is unknown
            return
        stands = max([floor.get((a[0] // CELL, a[1] // CELL), -math.inf)] + [
            top for box, (top, _) in zip(boxes, found) if top is not None and reach(box, *a) <= LATE])
        for i in (i for i in tall if found[i][0] > stands + EYES):  # a shot from higher up, over a box, says nothing about the floor
            cut = not inside([boxes[i]], *a) and not inside([boxes[i]], *b) and crossing(boxes[i], a, b)
            if cut and (cut[1] - cut[0]) * math.dist(a, b) >= 100:
                count[i] += weight
    for a, b in kills:
        add(real, a, b, 1)
        others = []
        for _ in range(150):
            other = pick.choice(kills)[1]
            if .6 < math.dist(a, other) / math.dist(a, b) < 1.6 and not blocked(name, a, other):
                others.append(other)
                if len(others) == 6:
                    break
        for other in others:
            add(chance, a, other, 1 / len(others))
    return {"boxes": [[*h, i in tall and (i in getattr(PLANS[name], "SOLID", ()) or not (chance[i] >= 5 and real[i] >= SEEN_PAST * chance[i]))] for i, h in enumerate(found)],
            "floor": {f"{c},{r}": z for (c, r), z in floor.items()}}


@cache
def heights(map_name):
    return json.loads(PATH.read_text(encoding="utf-8"))[map_name]


def floor_at(map_name, at):
    """Return the height of the floor at a spot. Where nobody was recorded, a turret on a ledge say, it is the nearest known floor within 5 m and no wall between."""
    from facing import blocked  # facing reads this module's file
    floor, (c, r) = heights(map_name)["floor"], (int(at[0] // CELL), int(at[1] // CELL))
    if f"{c},{r}" in floor:
        return floor[f"{c},{r}"]
    middle = lambda n: ((n[0] + .5) * CELL, (n[1] + .5) * CELL)
    near = sorted((n for i in range(-3, 4) for j in range(-3, 4) if f"{(n := (c + i, r + j))[0]},{n[1]}" in floor and math.dist(at, middle(n)) <= 500),
                  key=lambda n: math.dist(at, middle(n)))
    return next((floor[f"{n[0]},{n[1]}"] for n in near if not blocked(map_name, at, middle(n))), None)


@cache
def tall_boxes(map_name, at):
    """Return the boxes that hide what is behind them from someone at a spot: known to be tall, and over their eyes.
    With them come the lines of UNDER that someone this low cannot see over.

    shortcut: a player on higher ground behind the box may still be seen, upgrade if views across big height steps look wrong.
    """
    known, boxes = heights(map_name), PLANS[map_name].BOXES
    on = [top for box, (top, *_) in zip(boxes, known["boxes"]) if top is not None and inside([box], *at)]
    feet = max(on, default=floor_at(map_name, at))
    over = [line for line, top in getattr(PLANS[map_name], "UNDER", []) if feet is not None and feet + EYES < top]
    return over + [box for box, (top, floor, blocks) in zip(boxes, known["boxes"])
                   if blocks and not inside([box], *at) and top > (floor if feet is None else feet) + EYES]


def under_floors(map_name, at):
    """Return the ways in under a higher floor, for someone at a spot: (ends of a line, how many times further than the line they see the floor below).
    From high up that is not far, and 0 from the floor above it, which hides it."""
    feet, above = floor_at(map_name, at), inside(getattr(PLANS[map_name], "TUNNELS", []), *at)
    found = []
    for line, bottom, below in getattr(PLANS[map_name], "OVERHEAD", []):
        high = feet is not None and feet + EYES > bottom
        reach = math.inf if not high else 0 if above else (feet + EYES - below) / (feet + EYES - bottom)
        found += [(ends, reach) for ends in zip(line, line[1:])]
    return found


def check():
    square = [(0, 0), (100, 0), (100, 100), (0, 100)]
    assert crossing(square, (-100, 50), (300, 50)) == (.25, .5) and crossing(square, (-100, 150), (300, 150)) is None
    assert usual_height([0, 0, 1, 2, 90, 400, 401]) == 0
    middle = PLANS["haven"].BOXES[22]  # B Site: 4 m, and the spot by its right wall cannot see through it
    assert heights("haven")["boxes"][22][0] - heights("haven")["boxes"][22][1] == 400 and middle in tall_boxes("haven", (2750, -8700))
    assert middle not in tall_boxes("haven", (1900, -9175))  # from on top of it
    see = lambda *at: under_floors("icebox", at)[0][1]  # under B Tube: all of it from the yard, less from a ledge, nothing from the floor above
    assert see(3000, -1300) == math.inf and 1 < see(3250, -3000) < 3 and see(2350, -1300) in (0, math.inf)
    assert see(1450, -3650) < 3  # nobody was recorded on this ledge in B Kitchen, but the floor by it is high


if __name__ == "__main__":
    points, kills = defaultdict(set), defaultdict(list)
    for path in (OUT / "weapons").glob("*.json"):
        for k in json.loads(path.read_text(encoding="utf-8"))["kills"]:
            if k["game_id"] in current():
                kills[k["map"]].append((turn(k["map"], *k["at"]), turn(k["map"], *k["to"])))
    with ProcessPoolExecutor(5) as pool:
        for found in pool.map(stood, sorted({g["series_id"] for g in rows("games.csv")}), chunksize=8):
            for name, at in found.items():
                points[name] |= at
        jobs = {name: pool.submit(measure, name, sorted(points[name]), sorted(kills[name])) for name in PLANS}
        PATH.write_text(json.dumps({name: job.result() for name, job in jobs.items()}), encoding="utf-8")
    check()
    for name in PLANS:
        boxes = heights(name)["boxes"]
        print(name, len(boxes), "boxes,", sum(b[0] is not None for b in boxes), "with a height,", sum(b[2] for b in boxes), "block a view")
