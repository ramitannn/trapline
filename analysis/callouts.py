"""Name the place a feed position (cm) is in. Rooms are the real floor, cut at doors, barriers, windows and ledges."""
import math

import haven_outline
import split_outline

# Fitted to callout maps. The first point is the callout's label; a further one covers a part of the room nearer to
# another room's label.
CALLOUTS = {
    "haven": {
        "A Site": [(6250, -9200)], "A Tower": [(6550, -10250)], "A Link": [(3900, -9350)],
        "A Sewer": [(3450, -7950)], "A Long": [(6000, -6750)], "A Lobby": [(3650, -6200)],
        "A Garden": [(3300, -4450)], "B Site": [(1900, -8950)], "B Back": [(1900, -10450)],
        "C Site": [(-2250, -8900)], "C Link": [(-200, -10200)], "C Window": [(100, -8850)],
        "C Garage": [(200, -7850)], "C Cubby": [(-2250, -6350)], "C Long": [(-2450, -5150)],
        "C Lobby": [(-1050, -4700)], "Mid Doors": [(350, -6300)], "Mid Courtyard": [(1900, -6800)],
        "Mid Window": [(1800, -5550)], "Defender Spawn": [(3100, -12350)], "Attacker Spawn": [(1550, -2600)]},
    "split": {
        "A Back": [(7350, -7850)], "A Site": [(6600, -6750)],
        "A Main": [(6300, -4500)], "A Lobby": [(6800, -2450)], "A Screens": [(5650, -8900)],
        "A Rafters": [(5450, -6250)], "A Tower": [(4650, -6750)], "A Ramps": [(4400, -4650)],
        "A Sewer": [(4850, -2350)], "Mid Vent": [(3150, -5350)], "Mid Top": [(2000, -4600)],
        "Mid Bottom": [(1900, -2900)], "Mid Mail": [(1150, -4800)], "B Stairs": [(1050, -6750)],
        "B Tower": [(150, -5300)], "B Link": [(-50, -2400)], "B Rafters": [(-650, -6100)],
        "B Alley": [(-1150, -8050)], "B Lobby": [(-1300, -2000)], "B Site": [(-2200, -6250)],
        "B Garage": [(-2200, -3850)], "B Back": [(-3100, -7400)], "Defender Spawn": [(2150, -8950)],
        "Attacker Spawn": [(1900, 50)]}
}

# Where one room ends and the next begins: doors, barriers, windows and ledges, as lines from wall to wall. The game files
# give a point for each name but no borders, so these follow the walls.
BORDERS = {"haven": [
    [(4610, -11190), (3985, -11195)],  # Defender Spawn / A Link
    [(6100, -11715), (6100, -11190)],  # Defender Spawn / A Tower
    [(115, -11135), (-310, -11135)],  # Defender Spawn / C Link
    [(7000, -10230), (6230, -10230)],  # A Tower / A Site, over the railing
    [(5290, -10820), (5290, -10375)],  # A Link / A Site
    [(2910, -9500), (2910, -9090)],  # A Link / B Site
    [(7020, -7670), (6490, -7670)],  # A Site / A Long, barrier
    [(5280, -8410), (5280, -7985)],  # A Site / A Sewer, barrier
    [(3560, -6770), (3270, -6770)],  # A Sewer / A Lobby
    [(4055, -6630), (4055, -6170)],  # A Long / A Lobby
    [(3620, -5525), (3300, -5525)],  # A Lobby / A Garden
    [(2725, -4975), (2480, -4975)],  # A Garden / Mid Window
    [(2180, -4610), (2210, -3985)],  # A Garden / Attacker Spawn
    [(2310, -10325), (1480, -10325)],  # B Site / B Back
    [(895, -9880), (895, -9480)],  # B Site / C Link
    [(2010, -8215), (1565, -8215)],  # B Site / Mid Courtyard, barrier
    [(2815, -5875), (1190, -5875)],  # Mid Courtyard / Mid Window, wall and window
    [(710, -6815), (710, -5885), (815, -5885)],  # Mid Courtyard / Mid Doors
    [(420, -7245), (-120, -7245)],  # Mid Doors / C Garage
    [(1020, -5050), (525, -5050)],  # Mid Doors / Attacker Spawn
    [(-1090, -10915), (-1090, -10380)],  # C Link / C Site
    [(-285, -9270), (-515, -9270)],  # C Link / C Window
    [(710, -8775), (-415, -8775)],  # C Window / C Garage, wall and window
    [(-1385, -8505), (-1385, -8110)],  # C Garage / C Site
    [(-2390, -7720), (-2940, -7720)],  # C Site / C Long, barrier
    [(-2390, -6910), (-2395, -6190)],  # C Long / C Cubby
    [(-1650, -5430), (-1650, -4980)],  # C Long / C Lobby
    [(95, -4610), (90, -3880)],  # C Lobby / Attacker Spawn
], "split": [
    [(4505, -8420), (4505, -7985)],  # Defender Spawn / A Screens
    [(3635, -7985), (3960, -7985)],  # Defender Spawn / A Tower
    [(1690, -7690), (1695, -7190)],  # Defender Spawn / B Stairs
    [(15, -7690), (15, -7190)],  # B Alley / B Stairs
    [(-1555, -7120), (-1180, -7120)],  # B Alley / B Site
    [(-2700, -7120), (-2700, -6395), (-3510, -6395)],  # B Back / B Site
    [(-805, -7120), (-805, -5595), (-605, -5595), (-605, -5745)],  # B Rafters / B Site, ledge
    [(-605, -5965), (-605, -5745)],  # B Rafters / B Tower
    [(-605, -5745), (-190, -5745), (-190, -4820)],  # B Tower / B Site, ledge and wall
    [(-3090, -5015), (-2495, -5015)],  # B Site / B Garage, barrier
    [(195, -6285), (615, -6285)],  # B Stairs / B Tower
    [(785, -4870), (785, -4435)],  # B Tower / Mid Mail, barrier
    [(1595, -4870), (1590, -4435)],  # Mid Mail / Mid Top
    [(2135, -5175), (2490, -5175)],  # Mid Top / Mid Vent, barrier
    [(3675, -6260), (3675, -5890)],  # Mid Vent / A Tower, ledge
    [(1590, -3810), (2610, -3800)],  # Mid Top / Mid Bottom
    [(3545, -3215), (3545, -2790)],  # Mid Bottom / A Sewer, barrier
    [(1300, -2820), (1300, -2385)],  # Mid Bottom / B Link
    [(-585, -2165), (-585, -1795)],  # B Link / B Lobby
    [(-1805, -2755), (-585, -2755)],  # B Garage / B Lobby, barrier
    [(130, -910), (130, -360)],  # B Lobby / Attacker Spawn
    [(3950, -965), (3950, -415)],  # Attacker Spawn / A Lobby
    [(6570, -3125), (6570, -2875)],  # A Lobby / A Sewer
    [(6790, -3470), (7505, -3470)],  # A Lobby / A Main, barrier
    [(4830, -4655), (4830, -4225), (5095, -4225)],  # A Main / A Ramps
    [(5990, -5370), (6415, -5370)],  # A Main / A Site, barrier
    [(3985, -5875), (4780, -5875)],  # A Ramps / A Tower
    [(5235, -7055), (5235, -6755)],  # A Tower / A Rafters
    [(5595, -7210), (5595, -6200), (5405, -6200)],  # A Rafters / A Site, ledge
    [(6030, -8350), (6380, -8350)],  # A Screens / A Site
    [(6465, -8115), (6465, -7770)],  # A Back / A Site, left
    [(7300, -7670), (7605, -7670)],  # A Back / A Site, right
]}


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


ROOMS = {name: cut_rooms(plan.OUTLINE, BORDERS[name], CALLOUTS[name])
         for name, plan in (("haven", haven_outline), ("split", split_outline))}


def area(map_name, x, y):
    """Return the place name, the nearest one off the floor, or "" for a map without callouts."""
    for name, loops in ROOMS.get(map_name, {}).items():
        if inside(loops, x, y):
            return name
    points = [(name, p) for name, spots in CALLOUTS.get(map_name, {}).items() for p in spots]
    return min(points, key=lambda n: (n[1][0] - x) ** 2 + (n[1][1] - y) ** 2)[0] if points else ""


def check():
    # Player spots checked against the VOD of series 2934574, map 5
    checked = [(6575, -7853), (5550, -7997), (-2239, -5652), (-437, -8171), (2280, -8861), (-2664, -8677), (2497, -8569)]
    assert [area("haven", *p) for p in checked] == ["A Site", "A Site", "C Long", "C Garage", "B Site", "C Site", "B Site"]
    assert all(area("split", *spots[0]) == name for name, spots in CALLOUTS["split"].items())
    # Defenders held at a barrier, from the feed, are in the room behind it
    held = [("split", 752, -4808, "B Tower"), ("split", -3058, -5052, "B Site"), ("haven", -2900, -7754, "C Site")]
    assert all(area(name, x, y) == room for name, x, y, room in held)
    size = lambda loops: sum(x0 * y1 - x1 * y0 for loop in loops for (x0, y0), (x1, y1) in zip(loop, loop[1:] + loop[:1]))
    for name, plan in (("haven", haven_outline), ("split", split_outline)):  # the rooms fill the floor, no gap or overlap
        assert abs(sum(map(size, ROOMS[name].values())) / abs(size(plan.OUTLINE)) - 1) < .001
    assert area("bind", 0, 0) == ""


if __name__ == "__main__":
    check()
    print("ok")
