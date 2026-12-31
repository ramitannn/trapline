"""Estimate where a Cypher trapwire sits, from where he stood and aimed.

The feed never records it. So the aim is followed to the first wall or box, and the wire runs from there straight across to
the next one. In a doorway with a barrier it runs along the barrier, as players aim at the door frame. `python analysis/wire.py` measures the error on wires that hurt someone: how far the person hurt was from the
nearest estimated wire. The rule was picked on Haven; the doorway part was added after Lotus showed it was missing, so the
other maps are a fair test of the rest but not quite of that part.
Needs `python analysis/pros.py cypher` first.
"""
import math
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from functools import cache

from callouts import PLANS, inside

REACH = 2000  # cm from the player. mobalytics.gg lists 20 m, and the aims in the data stop there too
LONGEST = 1800  # cm from end to end. The game stops at 15 m, but on Haven people were hurt along lines that measure 16 to 18 m on our plans
SHORTEST = 100  # cm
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


def away(p, ends):
    """Return how far a spot is from a wire."""
    (ax, ay), (bx, by) = ends
    t = max(0, min(1, ((p[0] - ax) * (bx - ax) + (p[1] - ay) * (by - ay)) / (math.dist(*ends) ** 2 or 1)))
    return math.dist(p, (ax + t * (bx - ax), ay + t * (by - ay)))


def add_wires(map_name, casts):
    """Give each trapwire its estimated ends, and a spot by its middle as land_x and land_y. One that fits nowhere gets none.

    The spot is 40 cm to the player's side, as a wire in a doorway lies on the border of two rooms."""
    for c in casts:
        if c["ability"] == "trapwire" and (ends := wire(map_name, c)):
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
    apart = lambda p, q: min(max(math.dist(p[0], q[i]), math.dist(p[1], q[1 - i])) for i in (0, 1))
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
    for x, dx in ((0, 1), (1, 0)):  # away() on a wire along each axis, beside it and past its end
        assert away((300 * dx + 100 * x, 300 * x + 100 * dx), ((0, 0), (600 * dx, 600 * x))) == 100
    assert away((700, 0), ((0, 0), (600, 0))) == 100
    # from C Site on Haven, aimed at the wall below: the wire runs from it straight up to the box across
    (ax, ay), (bx, by) = wire("haven", {"x": -2664, "y": -8677, "view_x": .6, "view_y": -.8})
    assert ax == bx and 1400 < by - ay < LONGEST
    # from B Site on Lotus at the frame of the B Main door: across the door, not up the site
    assert wire("lotus", {"x": -200, "y": -6400, "view_x": -.39, "view_y": .92}) == ((-505, -5695), (10, -5695))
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
