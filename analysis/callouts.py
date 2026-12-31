"""Name the place a feed position (cm) is in. Rooms are the real floor, cut at doors, barriers, windows and ledges."""
import math
from importlib import import_module


def cut_rooms(outline, borders, names):
    """Cut the floor along the borders and return {name: [loop, ...]}, the outer edge first. Fill with the even-odd rule."""
    walls = [list(zip(loop, loop[1:] + loop[:1])) for loop in outline]
    edges = [e for loop in walls for e in loop]
    corners = [a for a, _ in edges]

    def on_wall(p):
        """Move a border's end onto the wall it meets. An end on another border stays."""
        corner = min(corners, key=lambda c: math.dist(c, p))
        if math.dist(corner, p) <= 15:
            return corner
        spots = {}
        for (x0, y0), (x1, y1) in edges:
            t = max(0, min(1, ((p[0] - x0) * (x1 - x0) + (p[1] - y0) * (y1 - y0)) / math.dist((x0, y0), (x1, y1)) ** 2))
            spots[(x0, y0), (x1, y1)] = round(x0 + t * (x1 - x0)), round(y0 + t * (y1 - y0))
        edge = min(spots, key=lambda e: math.dist(spots[e], p))
        if math.dist(spots[edge], p) > 15:
            return p
        edges.remove(edge)
        edges.extend([(edge[0], spots[edge]), (spots[edge], edge[1])])
        corners.append(spots[edge])
        return spots[edge]

    for line in borders:
        line = [on_wall(line[0]), *line[1:-1], on_wall(line[-1])]
        for a, b in zip(line, line[1:]):
            edges += [(a, b), (b, a)]  # a room on each side
        corners += line
    leaving = {}
    for a, b in edges:
        leaving.setdefault(a, []).append(b)
    loops = []
    while edges:
        a, b = first = edges[0]
        loop = []
        while not loop or (a, b) != first:
            edges.remove((a, b))
            loop.append(a)
            back = math.atan2(a[1] - b[1], a[0] - b[0])
            turn = lambda c: (back - math.atan2(c[1] - b[1], c[0] - b[0])) % math.tau or math.tau
            a, b = b, min(leaving[b], key=turn)
        loops.append(loop)
    size = lambda loop: sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(loop, loop[1:] + loop[:1]))
    whole = sorted((loop for loop in loops if size(loop) > 0), key=size)
    rooms = [[loop] for loop in whole]
    for gap in (loop for loop in loops if size(loop) < 0):
        next(r for r in rooms if inside([r[0]], *gap[0])).append(gap)  # a hole goes to the smallest room round it
    named = {name: [r for r in rooms if inside(r, *points[0])] for name, points in names.items()}
    assert len(rooms) == len(names) and all(len(r) == 1 for r in named.values()), {n: len(r) for n, r in named.items()}
    return {name: r[0] for name, r in named.items()}


def inside(loops, x, y):
    crossed = False
    for loop in loops:
        for (x0, y0), (x1, y1) in zip(loop, loop[1:] + loop[:1]):
            if (y0 <= y) != (y1 <= y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
                crossed = not crossed
    return crossed


MAPS = ("abyss", "ascent", "bind", "breeze", "corrode", "fracture", "haven", "icebox", "lotus", "pearl", "split", "summit",
        "sunset")
PLANS = {name: import_module(f"{name}_outline") for name in MAPS}
# The game files give a point for each name but no borders, so the borders follow the walls.
CALLOUTS = {name: plan.CALLOUTS for name, plan in PLANS.items()}
ROOMS = {name: cut_rooms(plan.OUTLINE, plan.BORDERS, plan.CALLOUTS) for name, plan in PLANS.items()}


def turn(map_name, x, y):
    """Turn a feed position so the defenders start at the top of the map, as every floor plan here is drawn."""
    if map_name == "icebox":
        return -x, -y
    return (x, y) if map_name in ("abyss", "ascent", "corrode", "haven", "split") else (y, -x)


def turned(map_name, row, *pairs):
    """Turn the named x and y columns of a row, in place, and return it. Empty ones stay as they are."""
    for a, b in pairs or (("x", "y"),):
        if row.get(a) not in (None, ""):
            row[a], row[b] = turn(map_name, float(row[a]), float(row[b]))
    return row


def area(map_name, x, y):
    """Return the place name of a turned position, the room with the nearest edge off the floor, or "" for a map without callouts."""
    rooms = ROOMS.get(map_name, {})
    for name, loops in rooms.items():
        if inside(loops, x, y):
            return name

    def far(ends):
        (x0, y0), (x1, y1) = ends
        t = max(0, min(1, ((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)) / (math.dist(*ends) ** 2 or 1)))
        return math.dist((x, y), (x0 + t * (x1 - x0), y0 + t * (y1 - y0)))

    return min(rooms, key=lambda name: min(far(e) for loop in rooms[name] for e in zip(loop, loop[1:] + loop[:1])), default="")


def check():
    # Player spots checked against the VOD of series 2934574, map 5
    checked = [(6575, -7853), (5550, -7997), (-2239, -5652), (-437, -8171), (2280, -8861), (-2664, -8677), (2497, -8569)]
    assert [area("haven", *p) for p in checked] == ["A Site", "A Site", "C Long", "C Garage", "B Site", "C Site", "B Site"]
    assert all(area(m, *spots[0]) == name for m, names in CALLOUTS.items() for name, spots in names.items())
    # Defenders held at a barrier, from the feed, are in the room behind it
    held = [("split", 752, -4808, "B Tower"), ("split", -3058, -5052, "B Site"), ("haven", -2900, -7754, "C Site"),
            ("ascent", 6096, -5258, "A Site"), ("ascent", -1157, -6406, "B Site"),
            ("ascent", 1143, -6368, "Mid Plaza"), ("ascent", 3445, -5513, "A Tree")]
    assert all(area(name, x, y) == room for name, x, y, room in held)
    size = lambda loops: sum(x0 * y1 - x1 * y0 for loop in loops for (x0, y0), (x1, y1) in zip(loop, loop[1:] + loop[:1]))
    for name, plan in PLANS.items():  # the rooms fill the floor, no gap or overlap
        assert abs(sum(map(size, ROOMS[name].values())) / abs(size(plan.OUTLINE)) - 1) < .001
    assert area("range", 0, 0) == ""


if __name__ == "__main__":
    check()
    print("ok")
