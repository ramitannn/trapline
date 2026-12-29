"""Estimate which way a defence Killjoy turret faces and what it can see.

The feed does not record a turret's direction. The player's aim is no guide: they can flip the turret, and since patch
12.04 (3 March 2026) turn it to any angle. So the rule is that it faces the nearest barrier in sight, where attackers
come from, or the nearest one at all if walls hide them. Tested on the first player that each defence turret hurt, all
teams on Haven, Pearl, Ascent, Lotus and Fracture: 305 of 342 were inside the predicted cone. Without the part about
sight it was 285, and with the player's aim it was 74. It failed all 4 on Fracture, where a second barrier was in plain
sight, so rivals() names both and no direction is shown.
"""
import math
from functools import cache

from callouts import PLANS, area

CONE = 100  # degrees a turret can see, since patch 8.0
SIGHT = 5000  # cm. No limit is published; 95% of the turret hits in FlyQuest Red's matches are within 49 m

SETTLED = {"haven"}  # where two barriers are in sight there, 17 of 18 real hits were towards the nearer one


def bearing(a, b):
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def hidden(map_name, a, b):
    """True if a wall stands between two spots."""
    for loop in PLANS[map_name].OUTLINE:
        for (x0, y0), (x1, y1) in zip(loop, loop[1:] + loop[:1]):
            side = lambda px, py, qx, qy, x, y: (qx - px) * (y - py) - (qy - py) * (x - px) > 0
            if side(*a, *b, x0, y0) != side(*a, *b, x1, y1) and side(x0, y0, x1, y1, *a) != side(x0, y0, x1, y1, *b):
                return True
    return False


@cache
def walls(map_name):
    plan = PLANS[map_name]
    return [piece for line in [[*loop, loop[0]] for loop in plan.OUTLINE] + plan.WALLS for piece in zip(line, line[1:])]


def blocked(map_name, a, b):
    """True if a wall, thin ones too, stands between two spots."""
    side = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]) > 0
    return any(side(a, b, p) != side(a, b, q) and side(p, q, a) != side(p, q, b) for p, q in walls(map_name))


@cache
def clear_shot(map_name, a, b, most=150):
    """Return both ends of a shot, each moved up to `most` cm to clear the walls, and how far they moved together.

    A recorded spot can be a split second old, which is over a metre for a runner. Where that does not help, nothing moves and the last value is None.
    """
    ring = [(0, 0)] + [(r * math.cos(t * math.pi / 8), r * math.sin(t * math.pi / 8)) for r in range(25, most + 1, 25) for t in range(16)]
    spots = lambda at: [(round(math.hypot(*d)), (round(at[0] + d[0], -1), round(at[1] + d[1], -1))) for d in ring]
    near = [[s for s in spots(at) if s[0] == 0 or not blocked(map_name, at, s[1])] for at in (a, b)]  # never moved through a wall
    for moved, p, q in sorted((i + j, p, q) for i, p in near[0] for j, q in near[1]):
        if not blocked(map_name, p, q):
            return p, q, moved
    return spots(a)[0][1], spots(b)[0][1], None


def facing(map_name, at):
    """Return the likely bearing of a defence turret at a spot: towards the middle of the nearest barrier in sight."""
    middles = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, *_, b in PLANS[map_name].BARRIERS]
    return bearing(at, min(middles, key=lambda m: (hidden(map_name, at, m), math.dist(m, at))))


def rivals(map_name, at):
    """Return the rooms a turret could watch if two barriers in plain sight do not fit in one view, else nothing."""
    if map_name in SETTLED:
        return []
    middles = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, *_, b in PLANS[map_name].BARRIERS]
    seen = sorted((m for m in middles if not hidden(map_name, at, m)), key=lambda m: math.dist(m, at))
    turns = [bearing(at, m) for m in seen]
    if all(abs((t - turns[0] + 180) % 360 - 180) <= CONE / 2 for t in turns):
        return []
    past = lambda m: [m[i] + (m[i] - at[i]) / math.dist(m, at) * 100 for i in (0, 1)]  # 1 m behind the barrier
    return list(dict.fromkeys(area(map_name, *past(m)) for m in seen))


def view(map_name, at, middle):
    """Return the floor a turret can see, as a polygon. Walls block it. Boxes do not, as their heights are not known."""
    plan = PLANS[map_name]
    walls = [(a, b) for loop in plan.OUTLINE for a, b in zip(loop, loop[1:] + loop[:1])]
    walls += [piece for line in plan.WALLS for piece in zip(line, line[1:])]
    # a ray each degree, and one on both sides of every corner, so the edges are sharp
    turns = {float(t) for t in range(-CONE // 2, CONE // 2 + 1)}
    for corner in {p for wall in walls for p in wall}:
        turn = (bearing(at, corner) - middle + 180) % 360 - 180
        turns |= {t for t in (turn - .01, turn + .01) if abs(t) <= CONE / 2}
    points = [at]
    for turn in sorted(turns):
        dx, dy = (f(math.radians(middle + turn)) for f in (math.cos, math.sin))
        far = SIGHT
        for (x0, y0), (x1, y1) in walls:
            wx, wy = x1 - x0, y1 - y0
            cross = dx * wy - dy * wx
            if cross:
                along = ((x0 - at[0]) * wy - (y0 - at[1]) * wx) / cross
                if 0 < along < far and 0 <= ((x0 - at[0]) * dy - (y0 - at[1]) * dx) / cross <= 1:
                    far = along
        points.append((round(at[0] + dx * far), round(at[1] + dy * far)))
    return points


def places(map_name, polygon, step=50):
    """Return the rooms inside a view, most floor first. Slivers under 5 square metres are left out."""
    size = {}
    inside = lambda x, y: sum((y0 <= y) != (y1 <= y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0)
                              for (x0, y0), (x1, y1) in zip(polygon, polygon[1:] + polygon[:1])) % 2
    xs, ys = zip(*polygon)
    for x in range(int(min(xs)), int(max(xs)), step):
        for y in range(int(min(ys)), int(max(ys)), step):
            if inside(x, y):
                name = area(map_name, x, y)
                size[name] = size.get(name, 0) + (step / 100) ** 2
    return sorted((n for n in size if size[n] >= 5), key=lambda n: -size[n])


def check():
    garage = (-250, -8500)  # Haven, C Garage: the barrier is on the attackers' side, at larger y
    seen = view("haven", garage, facing("haven", garage))
    assert 0 < facing("haven", garage) < 90
    assert seen[0] == garage and all(math.dist(garage, p) <= SIGHT + 1 for p in seen)
    assert places("haven", seen)[0] == "C Garage" and "C Site" not in places("haven", seen)  # not through the wall

    assert not rivals("haven", garage) and set(rivals("fracture", (3000, -7700))) == {"A Rope", "A Dish"}
    under = view("fracture", (-5600, -8800), facing("fracture", (-5600, -8800)))
    assert "B Tunnel" not in places("fracture", under)  # it runs below the floor of B Canteen

    # a real shot shape on Haven: into C Cubby past the corner of C Long, one metre short of a clear path
    p, q, moved = clear_shot("haven", (-3530, -9370), (-2070, -6410))
    assert blocked("haven", (-3530, -9370), (-2070, -6410)) and not blocked("haven", p, q) and 0 < moved <= 200


if __name__ == "__main__":
    check()
    print("ok")
