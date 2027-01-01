"""Estimate where a nanoswarm or a Razorvine lands, from where the player stood and aimed.

The feed never records a landing spot. It does record who a swarm hurt and where they were, so the throw curve
is fitted to those hits. `python analysis/landing.py` refits it and prints the error on hits left out of the fit.
Needs `python analysis/parse_match.py all` first. `python analysis/landing.py razorvine` does the same for Razorvine, on every pro
match, and needs `python analysis/pros.py vyse`.
"""
import csv
import math
import random
import statistics
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from itertools import product

from parse_match import OUT, read_rounds
from pick import maps

CURVE = (6000, 9, 180)  # speed squared over gravity (cm), extra upward degrees, height above the floor (cm)
# Razorvine's was fitted to 350 hits from half of the matches. On 523 hits from the other half the miss is 4.7 m in the middle case, against
# 8.2 m from where the player stood. Stopping the throw at walls gained 0.1 m, so it is left out.
CURVES = {"nanoswarm": CURVE, "razorvine": (8000, 5, 170)}
TILE = 300  # floor height is read per 3 m tile, in cm


def floor_heights(casts):
    """Return a function giving the floor height at a spot, from where players stood when they cast."""
    seen = defaultdict(list)
    for c in casts:
        seen[int(float(c["x"]) // TILE), int(float(c["y"]) // TILE)].append(float(c["z"]))
    tiles = {k: statistics.median(v) for k, v in seen.items()}

    def height(x, y, unknown):
        i, j = int(x // TILE), int(y // TILE)
        if (i, j) in tiles:
            return tiles[i, j]
        near = [tiles[i + a, j + b] for a in (-1, 0, 1) for b in (-1, 0, 1) if (i + a, j + b) in tiles]
        return statistics.median(near) if near else unknown
    return height


def land(cast, height, curve=CURVE):
    """Follow the throw until it meets the floor. shortcut: ignores walls, so a throw that bounces off one is wrong."""
    power, lift, start = curve
    x, y, z, vx, vy, vz = (float(cast[k]) for k in ("x", "y", "z", "view_x", "view_y", "view_z"))
    flat = math.hypot(vx, vy)
    angle = min(math.atan2(vz, flat) + math.radians(lift), math.radians(89))
    for far in range(25, 9000, 25):
        px, py = x + vx / flat * far, y + vy / flat * far
        if z + start + far * math.tan(angle) - far ** 2 / (2 * power * math.cos(angle) ** 2) <= height(px, py, z):
            break
    return px, py


def bursts(hits):
    """Split one player's swarm hits in a round into detonations: a gap of 3 seconds starts a new one."""
    out = []
    for h in sorted(hits, key=lambda h: h["at"]):
        if out and (h["at"] - out[-1][-1]["at"]).total_seconds() < 3:
            out[-1].append(h)
        else:
            out.append([h])
    return out


def centre(burst):
    spots = {(h["to"]["x"], h["to"]["y"]) for h in burst if h["to"]}
    return tuple(statistics.mean(v) for v in zip(*spots)) if spots else None


def known_hits():
    """Return [(map, hit centre, casts it could come from, was it set in the buy phase)] for every Killjoy in all series."""
    series = sorted({g["series_id"] for g in maps})
    casts = {}
    for s in series:
        with open(OUT / f"casts_{s}.csv", newline="", encoding="utf-8") as f:
            casts[s] = [c for c in csv.DictReader(f) if c["x"]]
    with ProcessPoolExecutor(4) as pool:
        parsed = dict(zip(series, pool.map(read_rounds, series)))
    heights, found = {}, []
    for name in {g["map"] for g in maps}:
        heights[name] = floor_heights([c for rows in casts.values() for c in rows if c["map"] == name])
    for s, games in parsed.items():
        swarms = defaultdict(list)
        for c in casts[s]:
            if c["ability"] == "nanoswarm" and c["after_round"] == "False":
                swarms[c["game_id"], c["round"], c["player_id"]].append(c)
        for game, rounds in games.items():
            for r in rounds:
                for who in sorted({h["by"] for h in r["hits"] if h["gadget"] == "nanoswarm"}) if not r["void"] else ():
                    for b in bursts([h for h in r["hits"] if h["gadget"] == "nanoswarm" and h["by"] == who]):
                        could = [c for c in swarms[game, str(r["number"]), who]
                                 if datetime.fromisoformat(c["occurred_at"]) < b[0]["at"]][-2:]
                        if could and centre(b):
                            found.append((could[0]["map"], centre(b), could, all(float(c["seconds"]) < 0 for c in could)))
    return heights, found


def fit():
    heights, found = known_hits()
    curves = list(product(range(4000, 12001, 1000), range(0, 19, 3), (60, 120, 180)))
    # a throw can come from either swarm, so the nearer one counts, for the player's own spot as well
    miss = {k: [min(math.dist(at, land(c, heights[m], k)) for c in could) / 100 for m, at, could, _ in found] for k in curves}
    stood = [min(math.dist(at, (float(c["x"]), float(c["y"]))) for c in could) / 100 for _, at, could, _ in found]
    best = lambda rows: min(curves, key=lambda k: statistics.mean(min(miss[k][i], 12) for i in rows))
    everything = range(len(found))
    tested = {}
    for fold in range(5):
        curve = best([i for i in everything if i % 5 != fold])
        tested |= {i: miss[curve][i] for i in everything if i % 5 == fold}
    print("best curve", best(everything), "in use", CURVE)
    for label, rows in (("all", everything), ("buy phase", [i for i in everything if found[i][3]])):
        for name, error in (("where the player stood", stood), ("estimated landing, unseen hits", tested)):
            e = [error[i] for i in rows]
            print(f"{label}, {name}: median miss {statistics.median(e):.1f} m, "
                  f"{sum(v <= 5 for v in e)} of {len(e)} within 5 m, {sum(v <= 8 for v in e)} within 8 m")


def fit_vines():
    """Fit Razorvine's curve on half of the matches and print the miss on the other half."""
    from callouts import PLANS
    from heatmap import every_match
    from pros import read
    heights, found = {}, []
    for name in PLANS:
        casts, _, hits = read(name, "vyse")
        heights[name] = floor_heights(every_match(name)) if casts else None
        thrown = defaultdict(list)
        for c in sorted(casts, key=lambda c: c["occurred_at"]):
            if c["ability"] == "razorvine":
                thrown[c["game_id"], c["round"]].append(c)
        for key, mine in hits.items():
            for b in bursts([h for h in mine if h["to"]]):
                could = [c for c in thrown[key] if datetime.fromisoformat(c["occurred_at"]) < b[0]["at"]][-2:]
                if could and all(c["seconds"] < 0 for c in could):
                    found.append((name, key[0], centre(b), could))
    games = sorted({game for _, game, _, _ in found})
    random.Random(1).shuffle(games)
    seen = set(games[::2])
    learn, test = [f for f in found if f[1] in seen], [f for f in found if f[1] not in seen]
    random.Random(2).shuffle(learn)
    miss = lambda rows, curve: [min(math.dist(at, land(c, heights[m], curve)) for c in could) / 100 for m, _, at, could in rows]
    best = min(product((4000, 6000, 8000, 10000), (0, 5, 10), (120, 170)), key=lambda k: statistics.mean(min(e, 12) for e in miss(learn[:350], k)))
    print("best curve", best, "in use", CURVES["razorvine"])
    for label, e in (("where the player stood", [min(math.dist(at, (c["x"], c["y"])) for c in could) / 100 for _, _, at, could in test]),
                     ("estimated landing", miss(test, CURVES["razorvine"]))):
        print(f"unseen matches, {label}: median miss {statistics.median(e):.1f} m, {sum(v <= 5 for v in e)} of {len(e)} within 5 m, {sum(v <= 8 for v in e)} within 8 m, "
              f"RMSE {math.sqrt(statistics.mean(v * v for v in e)):.1f} m, maximum {max(e):.1f} m")


def check():
    level = lambda x, y, unknown: 0
    throw = {"x": 0, "y": 0, "z": 0, "view_x": 1, "view_y": 0, "view_z": 0}
    x, y = land(throw, level)
    assert y == 0 and 1000 < x < 4000
    assert land(throw | {"view_z": .5}, level)[0] > x > land(throw | {"view_z": -.5}, level)[0]  # aim higher, land further


if __name__ == "__main__":
    check()
    fit_vines() if sys.argv[1:] == ["razorvine"] else fit()
