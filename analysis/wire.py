"""Estimate where a Cypher trapwire, a Vyse Shear or a Viper Toxic Screen sits, from where the player stood and aimed.

The feed never records it. So the aim is followed to the first wall or box, and the wire runs from there straight across to
the next one. In a doorway with a barrier it runs along the barrier, as players aim at the door frame. `python analysis/wire.py` measures the error on wires that hurt someone: how far the person hurt was from the
nearest estimated wire. The rule was picked on Haven; the doorway part was added after Lotus showed it was missing, so the
other maps are a fair test of the rest but not quite of that part.
Needs `python analysis/pros.py cypher` first.

Shear has its own rule, shear(). Pros use it to shut a doorway, and mostly aim at a wall beside one or at the corner next to it. So the
aim picks a doorway, and the wall is drawn across it. Shear does no damage, so nothing in the data can test it but match video.

Toxic Screen has the simplest rule, screen(): a straight line along the aim that passes through walls.
"""
import math
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from functools import cache

from callouts import PLANS, inside

REACH = 2000  # cm from the player. mobalytics.gg lists 20 m, and the aims in the data stop there too
LONGEST = 1800  # cm from end to end. The game stops at 15 m, but on Haven people were hurt along lines that measure 16 to 18 m on our plans
SHORTEST = 100  # cm
SHEAR = 1500, 1200  # cm, Shear's reach and longest wall. valorant.fandom.com lists 1 to 12 m, and 15 m, which is where the aims in the data stop
DOORWAY = 1000  # cm, the widest gap between two walls that counts as a doorway where the map has no barrier
BESIDE = 150  # cm between the aim and a door frame, or a wall next to the aim, that still counts as aiming at it
FRONT = 500  # cm between a doorway and a Shear that runs past the front of it, as many barriers stand deep in the doorway
NEAREST = 800  # cm to the nearest doorway, for an aim that fits none by its walls
SCREEN = 6000  # cm, the length of a Toxic Screen. valorant.gs lists 6,000 units, and none of 79 seen on match video was painted past 61.5 m
FRAME = 100  # cm from a barrier's end that still counts as aiming at the door frame
SLACK = 100  # cm added to the reach, as neither the floor plans nor the recorded spots are exact
SAME = 300  # cm between the ends of two wires that count as one way, as the estimate is no finer than that


@cache
def surfaces(map_name):
    plan = PLANS[map_name]
    lines = [(line, kind, i if kind == "box" else None) for kind, closed, open_ in (("wall", plan.OUTLINE, plan.WALLS), ("box", plan.BOXES, []), ("barrier", [], plan.BARRIERS))
             for i, line in enumerate([[*loop, loop[0]] for loop in closed] + open_)]
    return [(a, b, kind, box) for line, kind, box in lines for a, b in zip(line, line[1:]) if a != b]


def crossed(map_name, x, y, dx, dy, limit, over):
    """Return the nearest (distance, end, end, kind, box) a straight line meets, or None. Boxes in `over` are passed over."""
    found = []
    for (x0, y0), (x1, y1), kind, box in surfaces(map_name):
        if box in over:
            continue
        side = dx * (y1 - y0) - dy * (x1 - x0)
        if side:
            far = ((x0 - x) * (y1 - y0) - (y0 - y) * (x1 - x0)) / side
            if 1 < far <= limit and 0 <= ((x0 - x) * dy - (y0 - y) * dx) / side <= 1:
                found.append((far, (x0, y0), (x1, y1), kind, box))
    return min(found, key=lambda hit: hit[:4], default=None)


def wire(map_name, cast):
    """Return both ends of the wire, or None where no wire fits. A box with nothing across from it was aimed over.

    A box aimed over, or stood on, stops neither the aim nor the wire: else the wire would end inside it."""
    x, y, vx, vy = (float(cast[k]) for k in ("x", "y", "view_x", "view_y"))
    flat = math.hypot(vx, vy)
    dx, dy = vx / flat, vy / flat
    over = {i for i, box in enumerate(PLANS[map_name].BOXES) if inside([box], x, y)}
    while met := crossed(map_name, x, y, dx, dy, REACH + SLACK, over):
        far, a, b, kind, box = met
        px, py = x + dx * far, y + dy * far
        for line in PLANS[map_name].BARRIERS:
            ends = line[0], line[-1]
            frame = away((px, py), ends) < 5 if kind == "barrier" else min(math.dist((px, py), end) for end in ends) <= FRAME
            if frame and math.dist(*ends) <= LONGEST:
                return ends
        if kind == "barrier":
            return None
        long = math.dist(a, b)
        nx, ny = (a[1] - b[1]) / long, (b[0] - a[0]) / long
        if nx * dx + ny * dy > 0:  # out of the wall, back towards the player
            nx, ny = -nx, -ny
        across = crossed(map_name, px + nx * 5, py + ny * 5, nx, ny, LONGEST, over)
        if across and across[3] != "barrier" and across[0] >= SHORTEST:
            return (px, py), (px + nx * (across[0] + 5), py + ny * (across[0] + 5))
        if kind == "wall":
            return None
        over.add(box)
    return None


def closest(p, ends):
    """Return the spot on a line that is closest to p."""
    (ax, ay), (bx, by) = ends
    t = max(0, min(1, ((p[0] - ax) * (bx - ax) + (p[1] - ay) * (by - ay)) / (math.dist(*ends) ** 2 or 1)))
    return ax + t * (bx - ax), ay + t * (by - ay)


def away(p, ends):
    """Return how far a spot is from a wire."""
    return math.dist(p, closest(p, ends))


def every_box(map_name):
    return frozenset(range(len(PLANS[map_name].BOXES)))


def apart(p, q):
    """Return how far the ends of two lines are from each other, whichever way round they are drawn."""
    return min(max(math.dist(p[0], q[i]), math.dist(p[1], q[1 - i])) for i in (0, 1))


def cuts(a, b, c, d):
    """Return whether the step from a to b crosses the line from c to d."""
    side = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) <= 0


@cache
def steps(map_name):
    """Return {spot: {spots a metre away with no wall between}} for the whole floor."""
    outline = PLANS[map_name].OUTLINE
    xs, ys = ([p[i] for loop in outline for p in loop] for i in (0, 1))
    # 37 and 41 keep the spots off the walls, which mostly stand on multiples of 5
    floor = {(x, y) for x in range(int(min(xs)) // 100 * 100 + 37, int(max(xs)), 100) for y in range(int(min(ys)) // 100 * 100 + 41, int(max(ys)), 100) if inside(outline, x, y)}
    found = {spot: set() for spot in floor}
    walls = [s[:2] for s in surfaces(map_name) if s[2] == "wall"]
    for x, y in floor:
        by = [(a, b) for a, b in walls if min(a[0], b[0]) <= x + 100 and max(a[0], b[0]) >= x and min(a[1], b[1]) <= y + 100 and max(a[1], b[1]) >= y]
        for spot in ((x + 100, y), (x, y + 100)):
            if spot in floor and not any(cuts((x, y), spot, *wall) for wall in by):
                found[x, y].add(spot)
                found[spot].add((x, y))
    return found


def dead_end(map_name, ends):
    """Return whether shutting this opening cuts one side off from the other: then it leads nowhere, and nobody comes through it."""
    (ax, ay), (bx, by) = ends
    near, long = steps(map_name), math.dist(*ends)
    sides = [((ax + bx) / 2 + (ay - by) / long * off, (ay + by) / 2 + (bx - ax) / long * off) for off in (110, -110)]
    start, other = (min(near, key=lambda spot: math.dist(spot, side)) for side in sides)
    seen, todo = {start}, [start]
    while todo:
        spot = todo.pop()
        new = {n for n in near[spot] - seen if not cuts(spot, n, *ends)}
        seen |= new
        todo += new
    return other not in seen


@cache
def doorways(map_name):
    """Return [(0 for a barrier or 1 for a gap, both ends)]: the barriers, then where a corner that sticks out is closest to the wall across.

    An opening into a dead end is left out, such as Pizza on Ascent."""
    plan, boxes = PLANS[map_name], every_box(map_name)
    found = [(0, (line[0], line[-1])) for line in plan.BARRIERS if math.dist(line[0], line[-1]) <= SHEAR[1]]
    walls = [s[:2] for s in surfaces(map_name) if s[2] == "wall"]
    for p in sorted({end for wall in walls for end in wall}):
        for long, q in sorted((math.dist(p, q), q) for wall in walls if p not in wall and SHORTEST < math.dist(p, q := closest(p, wall)) <= DOORWAY):
            ux, uy = (q[0] - p[0]) / long, (q[1] - p[1]) / long
            beside = any(((e[0] - p[0]) * ux + (e[1] - p[1]) * uy) / math.dist(e, p) > .5 for wall in walls if p in wall for e in wall if e != p)
            if beside or not all(inside(plan.OUTLINE, p[0] + ux * long * k, p[1] + uy * long * k) for k in (.05, .3, .5, .7, .95)):
                continue
            middle = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
            if min(away(middle, wall) for wall in walls) < long / 4:  # a small step in a wall, not an opening
                continue
            met = crossed(map_name, p[0] + ux * 2, p[1] + uy * 2, ux, uy, long - 10, boxes)
            if not (met and met[3] == "wall"):
                if all(apart((p, q), ends) >= BESIDE for _, ends in found):
                    found.append((1, (p, q)))
                break
    return [(gap, ends) for gap, ends in found if not gap or not dead_end(map_name, ends)]


def shear(map_name, cast):
    """Return both ends of the doorway a Shear shuts, or None. A box where nothing fits was aimed over.

    First a doorway with its frame at the aim, or one that a straight line out of a wall or box next to the aim runs across. Else the nearest."""
    plan = PLANS[map_name]
    x, y, vx, vy = (float(cast[k]) for k in ("x", "y", "view_x", "view_y"))
    flat = math.hypot(vx, vy)
    dx, dy = vx / flat, vy / flat
    over = {i for i, box in enumerate(plan.BOXES) if inside([box], x, y)}
    while met := crossed(map_name, x, y, dx, dy, SHEAR[0] + SLACK, over):
        far, _, _, kind, box = met
        px, py = p = x + dx * (far - 5), y + dy * (far - 5)  # just before the wall, so on the floor and not in it
        fits = []
        for gap, ends in doorways(map_name):
            frame = min(math.dist(p, end) for end in ends)
            if frame <= BESIDE or kind == "barrier" and away(p, ends) < 10:
                fits.append((gap, frame, ends))
        for a, b, side, i in surfaces(map_name):
            qx, qy = closest(p, (a, b))
            long = math.dist(a, b)
            if side == "barrier" or i in over or long < 60 or math.dist(p, (qx, qy)) > BESIDE:
                continue
            for nx, ny in (((a[1] - b[1]) / long, (b[0] - a[0]) / long), ((b[1] - a[1]) / long, (a[0] - b[0]) / long)):
                if not inside(plan.OUTLINE, qx + nx * 30, qy + ny * 30) or side == "box" and inside([plan.BOXES[i]], qx + nx * 30, qy + ny * 30):
                    continue
                across = crossed(map_name, qx + nx * 5, qy + ny * 5, nx, ny, SHEAR[1], over)
                end = across[0] + 5 if across else SHEAR[1]
                for gap, ends in doorways(map_name):
                    past = [((ex - qx) * nx + (ey - qy) * ny, abs((ex - qx) * ny - (ey - qy) * nx)) for ex, ey in ends]
                    if all(-SLACK <= along <= end + SLACK and off <= FRONT for along, off in past):
                        fits.append((gap, math.dist(p, (qx, qy)) + max(off for _, off in past), ends))
        if not fits and kind != "box":
            ox, oy = x + dx * max(far - 200, 0), y + dy * max(far - 200, 0)  # looks for the doorway from here, as its frame can hide it from the wall
            for gap, ends in doorways(map_name):
                qx, qy = q = closest((ox, oy), ends)
                long = math.dist((ox, oy), q)
                if away(p, ends) <= NEAREST:
                    hidden = long > 20 and crossed(map_name, ox, oy, (qx - ox) / long, (qy - oy) / long, long - 15, every_box(map_name))
                    if not hidden or hidden[3] != "wall":
                        fits.append((gap, away(p, ends), ends))
        if fits or kind != "box":
            return min(fits)[2] if fits else None
        over.add(box)
    return None


def screen(cast):
    """Return both ends of a Toxic Screen, the player's first.

    shortcut: on Bind the real one can carry on through a teleporter, which this misses. Add that if a coach needs it."""
    x, y, vx, vy = (float(cast[k]) for k in ("x", "y", "view_x", "view_y"))
    flat = math.hypot(vx, vy)
    return (x, y), (x + vx / flat * SCREEN, y + vy / flat * SCREEN)


def add_wires(map_name, casts):
    """Give each trapwire and Shear its estimated ends, and a spot by its middle as land_x and land_y. One that fits nowhere gets none.
    A Toxic Screen is too long for its middle to say much, so its spot is where the player stood.

    The spot is 40 cm to the player's side, as a wire in a doorway lies on the border of two rooms."""
    for c in casts:
        if c["ability"] == "toxic-screen" and c["x"]:
            c["wire"], c["land_x"], c["land_y"] = screen(c), float(c["x"]), float(c["y"])
        rule = {"trapwire": wire, "shear": shear}.get(c["ability"])
        if rule and (ends := rule(map_name, c)):
            c["wire"] = ends
            (ax, ay), (bx, by) = ends
            x, y, long = (ax + bx) / 2, (ay + by) / 2, math.dist(*ends) or 1
            nx, ny = (ay - by) / long, (bx - ax) / long
            side = 40 if nx * (float(c["x"]) - x) + ny * (float(c["y"]) - y) > 0 else -40
            c["land_x"], c["land_y"] = x + nx * side, y + ny * side


def variations(wires, least):
    """Group [(round, ends)] by both ends, SAME or less apart, and return [(ends, {rounds})] with `least` rounds or more, busiest first."""
    spots = {}
    for key, ends in wires:
        spots.setdefault(tuple(sorted(tuple(round(v / 50) * 50 for v in end) for end in ends)), set()).add(key)
    left, found = sorted(spots, key=lambda s: (-len(spots[s]), s)), []
    while left:
        near = [s for s in left if apart(left[0], s) <= SAME]
        found.append((left[0], set().union(*(spots[s] for s in near))))
        left = [s for s in left if s not in near]
    return sorted((f for f in found if len(f[1]) >= least), key=lambda f: -len(f[1]))


def errors(map_name):
    """Return [(cm to the nearest stood spot, cm to the nearest estimated wire or None)] for buy-phase wires that hurt someone."""
    from heatmap import last_casts
    from pros import load
    casts, _, hits = load(map_name, "cypher")
    add_wires(map_name, casts)
    later, found = {}, []
    for c in casts:
        if c["ability"] == "trapwire" and c["seconds"] >= 0:
            later.setdefault((c["game_id"], c["round"]), []).append(datetime.fromisoformat(c["occurred_at"]))
    for key, placed in last_casts(casts, "trapwire").items():
        first = hits[key][0] if hits[key] else None
        if first and first["to"] and not any(at < first["at"] for at in later.get(key, [])):
            hurt = first["to"]["x"], first["to"]["y"]
            found.append((min(math.dist(hurt, (c["x"], c["y"])) for c in placed),
                          min((away(hurt, c["wire"]) for c in placed if "wire" in c), default=None)))
    return found


def check():
    assert screen({"x": 100, "y": 200, "view_x": 0, "view_y": -.5}) == ((100, 200), (100, 200 - SCREEN))
    for x, dx in ((0, 1), (1, 0)):  # away() on a wire along each axis, beside it and past its end
        assert away((300 * dx + 100 * x, 300 * x + 100 * dx), ((0, 0), (600 * dx, 600 * x))) == 100
    assert away((700, 0), ((0, 0), (600, 0))) == 100
    # from C Site on Haven, aimed at the wall below: the wire runs from it straight up to the box across
    (ax, ay), (bx, by) = wire("haven", {"x": -2664, "y": -8677, "view_x": .6, "view_y": -.8})
    assert ax == bx and 1400 < by - ay < LONGEST
    # from B Site on Lotus at the frame of the B Main door: across the door, not up the site
    assert wire("lotus", {"x": -200, "y": -6400, "view_x": -.39, "view_y": .92}) == ((-505, -5695), (10, -5695))
    # Shears aimed at the wall beside that door, and at both front corners of B Site on Haven: across the door each time
    assert shear("lotus", {"x": 67, "y": -6411, "view_x": -.83, "view_y": .56}) == ((-505, -5695), (10, -5695))
    left, right = (shear("haven", {"x": x, "y": y, "view_x": vx, "view_y": .42}) for x, y, vx in ((2240, -8893, -.91), (1439, -8915, .9)))
    assert left == right == ((2010, -8215), (1565, -8215))
    # on Pearl the step in the wall beside B Main is no doorway, so a Shear aimed at it is across B Main
    assert all(apart(ends, ((-3960, -5850), (-4610, -5755))) > BESIDE for _, ends in doorways("pearl"))
    # Pizza on Ascent leads nowhere, so its opening is no doorway. The mouth of the corridor beside it is one
    assert dead_end("ascent", ((1595, -7595), (1595, -6910))) and all(apart(ends, ((1595, -7595), (1595, -6910))) > BESIDE for _, ends in doorways("ascent"))
    # from B Site on Haven, aimed over the long box by the wall: across the whole site, not inside the box
    (ax, ay), (bx, by) = wire("haven", {"x": 2200, "y": -8500, "view_x": -1, "view_y": .08})
    assert ay == by and round(ax) == 1085 and round(bx) == 2700
    same, other = ((0, 0), (600, 0)), ((0, 0), (0, 600))
    assert [(e, len(r)) for e, r in variations([(1, same), (2, ((590, 40), (20, 0))), (2, same), (3, other)], 1)] == [(same, 2), (other, 1)]
    assert wire("haven", {"x": -2664, "y": -8677, "view_x": 1, "view_y": .1}) is None  # nothing across from there in reach


if __name__ == "__main__":
    check()
    with ProcessPoolExecutor(5) as pool:
        found = dict(zip(PLANS, pool.map(errors, PLANS)))
    for label, rows in (("Haven, where the rule was picked", found["haven"]),
                        ("The other maps", [e for name, rows in found.items() if name != "haven" for e in rows])):
        for kind, i in (("stood", 0), ("wire", 1)):
            known = sorted(e[i] for e in rows if e[i] is not None)
            within = ", ".join(f"{sum(k <= cm for k in known)} within {cm // 100} m" for cm in (100, 300, 500))
            print(f"{label}, {kind}: {len(rows)} rounds, {len(known)} placed, median {known[len(known) // 2]:.0f} cm, {within}")
