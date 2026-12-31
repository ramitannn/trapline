"""Estimate which way a defence Killjoy turret faces and what it can see.

The feed does not record a turret's direction. The player's aim is no guide: they can flip the turret, and since patch
12.04 (3 March 2026) turn it to any angle. So the rule is that it faces the nearest barrier in sight, where attackers
come from, or the nearest one at all if walls hide them. Tested on the first player that each defence turret hurt, all
teams on Haven, Pearl, Ascent and Lotus: 338 of 384 were inside the predicted cone. Without the part about sight it was
313, and with the player's aim it was 90. Where a second barrier is in plain sight, rivals() names both and no direction
is shown, unless WATCHED settles it: the rule failed all 4 on Fracture.
"""
import math
from functools import cache

from callouts import PLANS, area
from heights import crossing, tall_boxes, under_floors

CONE = 100  # degrees a turret can see, since patch 8.0
SIGHT = 5000  # cm, for a turret. No limit is published; 95% of the turret hits in FlyQuest Red's matches are within 49 m
PLAYER_SIGHT = 20000  # cm, longer than any map, so only walls and boxes stop a player's view

# (map, room of the turret): the number of the barrier it watches, where the nearest one is wrong
WATCHED = {
    ("fracture", "A Site"): 0,  # A Dish, through A Drop. From someone who knows the game: no turret hit is recorded here
    ("fracture", "B Generator"): 6,  # B Arcade, where all 4 recorded hits went
}
# maps, or rooms of one, where real hits show that a turret with two barriers in sight watches the nearer one
SETTLED = {
    "haven",  # 17 of 18 hits
    ("ascent", "B Site"),  # from on top of the wall to Defender Spawn, 11 of 12 players hit were on the way in from B Main, none at the other barriers
}


def bearing(a, b):
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def solid(plan):
    """Return the walls that block a view: the outline, or SIGHT where a map has openings to see through and not to walk through."""
    return getattr(plan, "SIGHT", plan.OUTLINE)


def hidden(map_name, a, b):
    """True if a wall stands between two spots."""
    for loop in solid(PLANS[map_name]):
        for (x0, y0), (x1, y1) in zip(loop, loop[1:] + loop[:1]):
            side = lambda px, py, qx, qy, x, y: (qx - px) * (y - py) - (qy - py) * (x - px) > 0
            if side(*a, *b, x0, y0) != side(*a, *b, x1, y1) and side(x0, y0, x1, y1, *a) != side(x0, y0, x1, y1, *b):
                return True
    return False


@cache
def walls(map_name):
    plan = PLANS[map_name]
    return [piece for line in [[*loop, loop[0]] for loop in solid(plan)] + plan.WALLS for piece in zip(line, line[1:])]


def blocked(map_name, a, b):
    """True if a wall, thin ones too, stands between two spots."""
    (ax, ay), (bx, by) = a, b  # written out, as this runs millions of times
    dx, dy = bx - ax, by - ay
    for (px, py), (qx, qy) in walls(map_name):
        if (dx * (py - ay) - dy * (px - ax) > 0) != (dx * (qy - ay) - dy * (qx - ax) > 0):
            wx, wy = qx - px, qy - py
            if (wx * (ay - py) - wy * (ax - px) > 0) != (wx * (by - py) - wy * (bx - px) > 0):
                return True
    return False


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
    if (map_name, area(map_name, *at)) in WATCHED:
        a, *_, b = PLANS[map_name].BARRIERS[WATCHED[map_name, area(map_name, *at)]]
        return bearing(at, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
    middle = lambda ends: ((ends[0][0] + ends[-1][0]) / 2, (ends[0][1] + ends[-1][1]) / 2)
    barrier = min(PLANS[map_name].BARRIERS, key=lambda b: (hidden(map_name, at, middle(b)), math.dist(middle(b), at)))
    x, y = middle(barrier)
    if math.dist((x, y), at) < 500:  # right behind it the middle can be off to the side, so look 3 m past it. Of 23 hits 21 fit, 20 without. Further away this is worse
        dx, dy = barrier[-1][1] - barrier[0][1], barrier[0][0] - barrier[-1][0]
        ahead = math.copysign(300 / math.hypot(dx, dy), (x - at[0]) * dx + (y - at[1]) * dy)
        x, y = x + dx * ahead, y + dy * ahead
    return bearing(at, (x, y))


def rivals(map_name, at):
    """Return the rooms a turret could watch if two barriers in plain sight do not fit in one view, else nothing."""
    if not {map_name, (map_name, area(map_name, *at))}.isdisjoint(SETTLED | WATCHED.keys()):
        return []
    middles = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, *_, b in PLANS[map_name].BARRIERS]
    seen = sorted((m for m in middles if not hidden(map_name, at, m)), key=lambda m: math.dist(m, at))
    turns = [bearing(at, m) for m in seen]
    if all(abs((t - turns[0] + 180) % 360 - 180) <= CONE / 2 for t in turns):
        return []
    past = lambda m: [m[i] + (m[i] - at[i]) / math.dist(m, at) * 100 for i in (0, 1)]  # 1 m behind the barrier
    return list(dict.fromkeys(area(map_name, *past(m)) for m in seen))


def view(map_name, at, middle, cone=CONE, shot=None, limit=SIGHT):
    """Return the floor in view from a spot, a turret's unless `cone` and `limit` say otherwise, as a polygon. Walls and tall boxes block it.
    A box that a real `shot` from there went past does not."""
    plan = PLANS[map_name]
    walls = [(a, b) for loop in solid(plan) for a, b in zip(loop, loop[1:] + loop[:1])]
    walls += [piece for line in plan.WALLS for piece in zip(line, line[1:])]
    walls += [side for box in tall_boxes(map_name, tuple(at)) if not (shot and crossing(box, at, shot)) for side in zip(box, box[1:] + box[:1])]
    ways_in, ends = under_floors(map_name, tuple(at)), [piece for line, _ in getattr(plan, "UNDER", []) for piece in zip(line, line[1:])]
    # a ray each degree, and one on both sides of every corner, so the edges are sharp
    turns = {float(t) for t in range(-cone // 2, cone // 2 + 1)}
    for corner in {p for wall in walls + [line for line, _ in ways_in] for p in wall}:
        turn = (bearing(at, corner) - middle + 180) % 360 - 180
        turns |= {t for t in (turn - .01, turn + .01) if abs(t) <= cone / 2}
    rays = []
    for turn in sorted(turns):
        dx, dy = (f(math.radians(middle + turn)) for f in (math.cos, math.sin))

        def meets(lines, far, past=0):
            """Return how far along the ray the first of these lines is, or `far`."""
            for (x0, y0), (x1, y1) in lines:
                wx, wy = x1 - x0, y1 - y0
                cross = dx * wy - dy * wx
                if cross:
                    along = ((x0 - at[0]) * wy - (y0 - at[1]) * wx) / cross
                    if past < along < far and 0 <= ((x0 - at[0]) * dy - (y0 - at[1]) * dx) / cross <= 1:
                        far = along
            return far

        far = meets(walls, limit)
        for line, reach in ways_in:
            into = meets([line], far)
            if into < far:
                # coming along the floor above, the way out below is hidden. From outside, the stairs up to that floor are
                far = into if meets(ends, into) < into else meets(ends, min(far, into * max(reach, 1)), into)
        rays.append([turn, far])
    # a gap under 1 degree wide is where two drawn walls do not quite meet, not something to see through
    for i in range(1, len(rays) - 1):
        for j in range(i, len(rays) - 1):
            if rays[j][0] - rays[i][0] >= 1:
                break
            edge = max(rays[i - 1][1], rays[j + 1][1])
            if min(far for _, far in rays[i:j + 1]) > edge * 1.05:
                for ray in rays[i:j + 1]:
                    ray[1] = edge
    return [at] + [(round(at[0] + math.cos(math.radians(middle + t)) * far), round(at[1] + math.sin(math.radians(middle + t)) * far)) for t, far in rays]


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
    assert max(math.dist((-3350, -9400), p) for p in view("haven", (-3350, -9400), 60, 50, limit=PLAYER_SIGHT)) < PLAYER_SIGHT  # a wall ends every ray
    assert places("haven", seen)[0] == "C Garage" and "C Site" not in places("haven", seen)  # not through the wall

    assert abs(facing("icebox", (3100, -3000)) - 90) < 30  # right behind the barrier it looks out, not along it
    assert not rivals("haven", garage) and not rivals("fracture", (3000, -7700))
    drop = places("fracture", view("fracture", (3050, -7700), facing("fracture", (3050, -7700))))
    assert "A Drop" in drop and "A Rope" not in drop
    under = view("fracture", (-5600, -8800), facing("fracture", (-5600, -8800)))
    assert "B Tunnel" not in places("fracture", under)  # it runs below the floor of B Canteen

    tube = (2300, -2100)  # Icebox: Mid Blue shows through the window in the right wall, and the wall beside it is solid
    assert not blocked("icebox", tube, (3000, -2100)) and blocked("icebox", tube, (3000, -2700))
    assert "B Site" in places("icebox", view("icebox", (-335, -4300), 90))  # under B Hall

    # a real shot shape on Haven: into C Cubby past the corner of C Long, one metre short of a clear path
    p, q, moved = clear_shot("haven", (-3530, -9370), (-2070, -6410))
    assert blocked("haven", (-3530, -9370), (-2070, -6410)) and not blocked("haven", p, q) and 0 < moved <= 200


if __name__ == "__main__":
    check()
    print("ok")
