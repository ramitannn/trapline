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
        "B Main": [(-2200, -3850)], "B Back": [(-3100, -7400)], "Defender Spawn": [(2150, -8950)],
        "Attacker Spawn": [(1900, 50)]}
}

# Left, top, right, bottom of the rooms inside the walls. These win over the nearest label, and the first match wins.
# On Haven, the passage from C Site to C Garage counts as C Garage. On Split, the doorway from A Back to A Site
# counts as A Back, and the rafters come before the sites below them.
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
    "A Back": [(7300, -8110, 7620, -7660), (6260, -8110, 7300, -7760)],
    "A Screens": [(5370, -9100, 6930, -8380), (5960, -8380, 6460, -8110), (4510, -9100, 5370, -7980)],
    "A Rafters": [(5240, -7210, 5650, -5480)],
    "A Site": [(7300, -7660, 8360, -5330), (6460, -7100, 7300, -5880), (5600, -8110, 6460, -5480)],
    "A Tower": [(3640, -7780, 5240, -6500), (3680, -6500, 4780, -5870)],
    "A Ramps": [(3980, -5870, 4990, -4670), (3980, -4670, 4840, -3820), (4840, -4230, 5110, -3820)],
    "A Main": [(6710, -4990, 7480, -3410), (6430, -4590, 6710, -3990), (5590, -5480, 6430, -3590),
               (4840, -4670, 5590, -4230)],
    "A Lobby": [(6380, -3410, 7900, -1380), (4910, -2030, 6380, -1380), (3950, -2030, 4910, -430)],
    "A Sewer": [(6160, -3210, 6380, -2790), (5750, -3210, 6160, -2620), (3590, -2620, 6160, -2190),
                (3590, -3600, 3920, -2620), (2560, -3210, 3590, -2790)],
    "Mid Vent": [(3190, -6260, 3680, -5170), (1890, -5900, 3190, -5170)],
    "Mid Top": [(1590, -5170, 2610, -4230), (1590, -4230, 2610, -3810)],
    "Mid Bottom": [(1350, -3810, 2560, -2080)],
    "Mid Mail": [(1520, -4850, 1590, -4430), (620, -5270, 1520, -4430)],
    "B Stairs": [(620, -7190, 1290, -6260), (190, -6550, 620, -6260)],
    "B Tower": [(-170, -6260, 620, -3990), (-620, -5960, -170, -5740)],
    "B Rafters": [(-800, -7100, -620, -5580)],
    "B Alley": [(-1950, -8640, 20, -7100)],
    "B Site": [(-2680, -7100, -800, -5080), (-800, -5580, -620, -5080), (-3490, -6380, -2680, -5020)],
    "B Back": [(-3490, -7850, -2680, -6380)],
    "B Main": [(-3090, -5080, -2490, -4310), (-3070, -4310, -1010, -3400), (-3070, -3400, -2180, -2990),
               (-1480, -3400, -1100, -3210)],
    "B Link": [(-400, -3160, 210, -1790), (-580, -2160, -400, -1790)],
    "B Lobby": [(-1800, -3210, -580, -700)],
    "Defender Spawn": [(1700, -10100, 2710, -7700), (1700, -7700, 2380, -7020)],
    "Attacker Spawn": [(1160, -1260, 2800, 1050)],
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
