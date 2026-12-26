"""Name the place a feed position (cm) is in: its room where we have the walls, else the nearest callout."""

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
        "A Back": [(7350, -7850)], "A Site": [(6600, -6750), (6000, -7600), (6000, -5600)],
        "A Main": [(6300, -4500)], "A Lobby": [(6800, -2450)], "A Screens": [(5650, -8900)],
        "A Rafters": [(5450, -6250)], "A Tower": [(4650, -6750)], "A Ramps": [(4400, -4650), (4300, -5400)],
        "A Sewer": [(4850, -2350)], "Mid Vent": [(3150, -5350)], "Mid Top": [(2000, -4600)],
        "Mid Bottom": [(1900, -2900)], "Mid Mail": [(1150, -4800)], "B Stairs": [(1050, -6750)],
        "B Tower": [(150, -5300)], "B Link": [(-50, -2400)], "B Rafters": [(-650, -6100)],
        "B Alley": [(-1150, -8050)], "B Lobby": [(-1300, -2000)], "B Site": [(-2200, -6250)],
        "B Main": [(-2200, -3850)], "B Back": [(-3100, -7400)], "Defender Spawn": [(2150, -8950)],
        "Attacker Spawn": [(1900, 50)]}
}

# Left, top, right, bottom of the rooms inside the Haven walls. These win over the nearest label.
# The passage from C Site to C Garage counts as C Garage.
ROOMS = {"haven": {
    "A Site": [(5910, -10200, 7450, -8410), (4820, -11040, 5910, -8410), (5260, -8900, 6980, -7550)],
    "A Tower": [(6120, -11740, 7220, -10220)],
    "A Link": [(2940, -11220, 4620, -8900)],
    "B Site": [(910, -10330, 2940, -8200)],
    "B Back": [(1490, -10930, 2350, -10330)],
    "C Link": [(-680, -10110, 910, -9320)],
    "C Window": [(-620, -9320, 760, -8790)],
    "C Garage": [(-410, -8790, 760, -7260), (-1400, -8540, -410, -8090)],
    "C Site": [(-3720, -10440, -1400, -7760)],
}}


def area(map_name, x, y):
    """Return the place name, or "" for a map without callouts."""
    for name, rooms in ROOMS.get(map_name, {}).items():
        if any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in rooms):
            return name
    points = [(name, p) for name, spots in CALLOUTS.get(map_name, {}).items() for p in spots]
    return min(points, key=lambda n: (n[1][0] - x) ** 2 + (n[1][1] - y) ** 2)[0] if points else ""


def check():
    # Player spots checked against the VOD of series 2934574, map 5
    checked = [(6575, -7853), (5550, -7997), (-2239, -5652), (-437, -8171), (2280, -8861), (-2664, -8677), (2497, -8569)]
    assert [area("haven", *p) for p in checked] == ["A Site", "A Site", "C Long", "C Garage", "B Site", "C Site", "B Site"]
    assert area("bind", 0, 0) == ""


if __name__ == "__main__":
    check()
    print("ok")
