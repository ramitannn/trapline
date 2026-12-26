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

# Left, top, right, bottom of the rooms inside the walls. These win over the nearest label, and the first match wins.
# On Haven, the passage from C Site to C Garage counts as C Garage. On Split, the doorway from A Back to A Site
# counts as A Back, and the rafters come before the sites below them. Rooms with a barrier reach just past it, because
# players press against it before the round.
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
}, "split": {
    "A Back": [(6260, -8120, 7620, -7650)],
    "A Screens": [(4510, -9100, 6920, -8370), (5940, -8370, 6470, -8120), (4510, -8370, 5330, -7970)],
    "A Rafters": [(5240, -7210, 5600, -6200)],
    "A Site": [(7300, -7650, 8340, -5320), (6460, -7120, 7300, -5870), (5580, -8120, 6460, -7120),
               (5400, -7210, 6460, -5360)],
    "A Tower": [(3640, -7970, 5240, -6930), (4080, -6930, 5260, -5870), (3670, -6260, 4080, -5870)],
    "A Ramps": [(3970, -5870, 4990, -4670), (3970, -4670, 4840, -3810), (4840, -4210, 5120, -3810)],
    "A Main": [(5980, -5360, 6430, -5120), (5590, -5120, 6700, -3580), (6680, -5010, 7510, -3470),
               (4840, -4670, 5590, -4210)],
    "A Lobby": [(6560, -3470, 7900, -2620), (6380, -2620, 7310, -1370), (4940, -2040, 6380, -1370),
                (3940, -2040, 4940, -420)],
    "A Sewer": [(6160, -3220, 6560, -2780), (5730, -3220, 6160, -2180), (3560, -2640, 5730, -2180),
                (3560, -3400, 3940, -2640)],
    "Mid Vent": [(1880, -5920, 3190, -5110), (3190, -6260, 3670, -5110)],
    "Mid Top": [(1590, -5170, 2620, -3800)],
    "Mid Mail": [(810, -5270, 1590, -4430)],
    "Mid Bottom": [(1330, -3800, 2570, -2080), (2570, -3220, 3560, -2780)],
    "B Stairs": [(890, -7180, 1300, -6570), (170, -6570, 1300, -6260)],
    "B Tower": [(-160, -6260, 810, -3980), (-600, -5990, -160, -5740)],
    "B Rafters": [(-800, -7120, -600, -5590)],
    "B Alley": [(-1680, -8350, 40, -7720), (-1560, -7720, -1170, -7120), (-510, -7720, 40, -7180)],
    "B Site": [(-2670, -7120, -800, -5000), (-3510, -6380, -2670, -5000), (-800, -5590, -630, -5070)],
    "B Back": [(-3510, -7850, -2670, -6380)],
    "B Garage": [(-3100, -5000, -2470, -4320), (-3100, -4320, -1010, -2980), (-1820, -3390, -570, -2750)],
    "B Link": [(-420, -3210, 320, -2370), (-420, -2370, 230, -1780)],
    "B Lobby": [(-1820, -2750, -570, -680)],
    "Defender Spawn": [(1680, -10100, 2720, -7690), (1680, -7690, 2380, -7020)],
    "Attacker Spawn": [(1150, -1260, 2810, 1060)],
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
    assert all(area("split", *spots[0]) == name for name, spots in CALLOUTS["split"].items())
    assert area("bind", 0, 0) == ""


if __name__ == "__main__":
    check()
    print("ok")
