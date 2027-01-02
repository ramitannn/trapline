"""Write web/public/data/scouting.json, FlyQuest Red's findings with the rounds behind them, and data/pros/<map>.json, the same
findings for every pro team's Killjoy, Cypher, Chamber, Vyse and Viper together, and data/teams/<team id>.json, the same findings for one pro team's latest season.

Needs `python analysis/parse_match.py all`, `python analysis/pros.py`, `python analysis/pros.py cypher`, `python analysis/pros.py chamber`, `python analysis/pros.py vyse`, `python analysis/pros.py viper`, `python analysis/weapons.py` and `python analysis/heights.py` first. The files hold round lists, so git ignores
them, and the website must sit behind a password when hosted.

`python analysis/export_web.py viper` redoes one agent and leaves the rest of the files as they are. It is for a change to how that agent is
worked out. After new matches, a new agent, a change to a floor plan or to the Operator, run the full export.
"""
import base64
import csv
import json
import math
import pathlib
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import cache, partial
from itertools import groupby

from angles import FOLDER as WEAPONS, WIDE, held
from callouts import CALLOUTS, PLANS, ROOMS, area as area_on, inside, turn, turned
from facing import CONE, PLAYER_SIGHT, bearing, blocked, clear_shot, facing, places, rivals, view as turret_view
from heatmap import GRID, LANDING_BLUR, effects, heat, last_casts, load as load_killjoy, open_floor, rounds_at, usual_spots, spread
from landing import CURVES
from operator_profile import BUCKETS, bucket, load as load_operator, rounds_by, spot
from parse_match import FLYQUEST_RED, OUT
from pick import rows
from pros import load as load_pros
from wire import variations

EVERYONE, ANY_TIME = "Everyone", "Any time"
FULL_BUY = 20_000  # team gear value at barrier drop
BUYS = {"fullBuys": "f", "lowBuys": "l", "pistols": "p"}  # where the findings of one kind of round are kept, and its letter in a match's "buys"
KINDS = (None, *BUYS)  # None is all rounds
# the maps where FlyQuest Red ran each agent on defence in 2026
OWN_MAPS = {
    "killjoy": ("haven", "ascent", "pearl"),
    "cypher": ("fracture",),
    "chamber": ("breeze", "fracture"),
    "vyse": ("lotus",),
    "viper": ("split", "haven", "breeze", "corrode", "bind", "lotus")}
# defence rounds of every pro team, checked on each run
PRO_ROUNDS = {
    "killjoy": {"haven": 2309, "icebox": 2308, "pearl": 972, "ascent": 1016, "lotus": 418, "fracture": 84, "split": 25, "abyss": 18, "bind": 12},
    "cypher": {"haven": 5580, "sunset": 2059, "ascent": 1312, "fracture": 1103, "lotus": 894, "split": 759, "pearl": 136, "abyss": 64,
               "corrode": 198, "bind": 168, "breeze": 60, "summit": 12},
    "chamber": {"lotus": 906, "haven": 512, "corrode": 477, "pearl": 458, "bind": 412, "ascent": 387, "split": 322, "fracture": 263, "breeze": 246,
                "sunset": 186, "abyss": 130, "icebox": 57, "summit": 19},
    "vyse": {"lotus": 3712, "ascent": 1355, "corrode": 560, "split": 487, "sunset": 408, "bind": 390, "haven": 363,
             "fracture": 336, "pearl": 191, "icebox": 51, "abyss": 16, "breeze": 12},
    "viper": {"split": 3923, "lotus": 3321, "icebox": 2427, "bind": 2142, "haven": 1689, "breeze": 1430, "corrode": 1078,
              "sunset": 291, "abyss": 42, "summit": 34, "ascent": 24, "fracture": 12}}
# (view, ability, whether it shows the estimated landing instead of where the player stood)
GADGETS = {
    "killjoy": (("turret", "turret", False), ("placed", "turret", True), ("alarmbot", "alarmbot", False), ("alarmbotPlaced", "alarmbot", True),
                ("nanoswarm", "nanoswarm", False), ("landing", "nanoswarm", True)),
    "cypher": (("wire", "trapwire", True), ("trapwire", "trapwire", False), ("spycam", "spycam", False), ("cage", "cyber-cage", False)),
    "chamber": (("tripPlaced", "trademark", True), ("trip", "trademark", False), ("anchor", "rendezvous", True)),
    "vyse": (("shearPlaced", "shear", True), ("shear", "shear", False), ("vines", "razorvine", True), ("razorvine", "razorvine", False),
             ("rose", "arc-rose", False)),
    "viper": (("screenPlaced", "toxic-screen", True), ("screen", "toxic-screen", False), ("cloud", "poison-cloud", False))}
PROS_LEAST = 20  # rounds a pro needs to be listed by name. Everyone counts in the total.
SHOWN = ("series", "opponent", "date", "turretDamage", "buys")
PATH = pathlib.Path("web/public/data/scouting.json")


def turret_damage(game):
    """False for the older patches, whose feed never records turret damage. The first turret hit in any match is on 12.05."""
    return tuple(map(int, game["patch"].split("."))) >= (12, 5)


def plain(team):
    """The feed numbers teams that share a name."""
    return re.sub(r" \(\d+\)$", "", team).strip()


@cache
def season():
    """Return all games, {series: its first day}, {team id: name} and {team id: the last year it played}. The VCT teams have no 2026 matches here."""
    games = rows("games.csv")
    first, names, last = {}, {}, {}
    for g in games:
        first[g["series_id"]] = min(first.get(g["series_id"], "9"), g["started_at"][:10])
        for t in (g["team1_id"], g["team2_id"]):
            last[t] = max(last.get(t, ""), g["started_at"][:4])
        names |= {g[f"{t}_id"]: plain(g[f"{t}_name"]) for t in ("team1", "team2")}
    newest = max(last.values())
    shared = Counter(names.values())
    names = {t: f"{n} ({last[t]})" if shared[n] > 1 and last[t] != newest else n for t, n in names.items()}
    assert len(set(names.values())) == len(names)  # else a coach could not tell two teams apart
    return games, first, names, last


def buy(number, gear):
    """The kind of a round by the team's gear: p a pistol round, f a full buy, l less than that."""
    return "p" if int(number) in (1, 13) else "f" if gear >= FULL_BUY else "l"


def by_buy(gear):
    """Split {(game, round): gear} into {kind: the rounds of that kind}, with None for no limit."""
    return {None: None} | {kind: {k for k, g in gear.items() if buy(k[1], g) == letter} for kind, letter in BUYS.items()}


@cache
def buys(series, game):
    """Return one letter for each round of a game, by the defending team's gear, with - for unknown."""
    rounds = {r["round"]: r["loadout"] for r in json.loads((OUT / "weapons" / f"{series}.json").read_text(encoding="utf-8"))["rounds"] if r["game_id"] == game}
    return "".join("-" if n not in rounds else buy(n, rounds[n]) for n in range(1, max(rounds, default=0) + 1))


def match_list(map_name, team=FLYQUEST_RED):
    """Return a team's matches on one map in its latest season, oldest first, dated by the first map of each series."""
    found = []
    games, first, _, last = season()
    for g in games:
        if g["map"] == map_name and team in (g["team1_id"], g["team2_id"]) and g["started_at"][:4] == last[team]:
            found.append({
                "series": g["series_id"], "game": g["game_id"], "turretDamage": turret_damage(g), "buys": buys(g["series_id"], g["game_id"]),
                "opponent": plain(g["team2_name"] if g["team1_id"] == team else g["team1_name"]),
                "date": first[g["series_id"]]})
    return sorted(found, key=lambda m: m["date"])


def load_buys():
    """Return FlyQuest Red's rounds as by_buy() splits them, and {kind: {map: defence rounds}}."""
    gear, sides = {}, []
    for path in sorted(OUT.glob("rounds_[0-9]*.csv")):
        with open(path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row["team_id"] == FLYQUEST_RED:
                    gear[row["game_id"], row["round"]] = int(row["loadout"])
                    if row["side"] == "defender":
                        sides.append((row["map"], (row["game_id"], row["round"])))
    split = by_buy(gear)
    return split, {kind: Counter(name for name, k in sides if k in split[kind]) for kind in BUYS}


def group(total, areas):
    """One finding. Every round is [match index, round number]."""
    return {"total": total, "areas": [{"name": name, "rounds": sorted(r)}
                                      for name, r in sorted(areas.items(), key=lambda a: (-len(set(a[1])), a[0]))]}


@cache
def sight(map_name, x, y):
    """Return the likely view of a turret at a spot and the rooms in it, or what it could face instead. Many players share a spot."""
    if could := rivals(map_name, (x, y)):
        return {"view": [], "sees": [], "could": could}
    view = turret_view(map_name, (x, y), facing(map_name, (x, y)))
    return {"view": view, "sees": places(map_name, view)}


def proof(map_name, at, hurt, hits):
    """Return how many players the turrets at a spot hit inside its likely view, how many they hit in all, and the room most of the others were in.
    `hurt` is what effects() found. A player counts once a round."""
    way, inside, others = facing(map_name, tuple(at)), 0, Counter()
    for c, *_ in hurt:
        here = c.get("land_x"), c.get("land_y")
        if None in here or math.dist(here, at) > 150:
            continue
        for x, y in {h["victim"]: (h["to"]["x"], h["to"]["y"]) for h in hits[c["game_id"], c["round"]] if h["gadget"] == "turret" and h["to"]}.values():
            if abs((bearing(here, (x, y)) - way + 180) % 360 - 180) <= CONE / 2:
                inside += 1
            else:
                others[area_on(map_name, x, y)] += 1
    return [inside, inside + others.total(), others.most_common(1)[0][0] if others else None]


def picture(cells):
    """Pack heat into one byte per cell, 255 at the hottest. The power keeps lesser spots visible but faint."""
    # one cell of padding takes its neighbour's heat, so the colour runs right up to the walls
    padded = dict(cells)
    for (c, r), heat_here in cells.items():
        for near in ((c - 1, r - 1), (c - 1, r), (c - 1, r + 1), (c, r - 1), (c, r + 1), (c + 1, r - 1), (c + 1, r), (c + 1, r + 1)):
            if near not in cells and padded.get(near, 0) < heat_here:
                padded[near] = heat_here
    left, top = min(c for c, _ in padded), min(r for _, r in padded)
    wide, high = max(c for c, _ in padded) - left + 1, max(r for _, r in padded) - top + 1
    peak = max(padded.values())
    levels = bytearray(wide * high)
    for (c, r), here in padded.items():
        level = round(255 * (here / peak) ** .6)
        levels[(r - top) * wide + c - left] = level if level >= 8 else 0  # less is too faint to see on the page
    # most cells are cold, so a run of zeros is packed as a zero and its length
    packed = bytearray()
    for level, run in groupby(levels):
        run = len(list(run))
        while run and level == 0:
            packed += bytes((0, min(run, 255)))
            run -= min(run, 255)
        packed += bytes([level]) * run
    return {"x": left * GRID, "y": top * GRID, "wide": wide, "high": high, "levels": base64.b64encode(packed).decode()}


def placed_later(casts, ability, room_at):
    """Return {round: the room the player stood in} for the first of a gadget put down after the barriers dropped, in rounds with none before.
    Half of these come within 2 seconds, so a round without one before the start is not a round without the gadget."""
    before, first = last_casts(casts, ability), {}
    for c in sorted(casts, key=lambda c: c["occurred_at"]):
        key = c["game_id"], c["round"]
        if c["ability"] == ability and key not in before and c["x"] and str(c.get("after_round")) != "True":
            first.setdefault(key, room_at(float(c["x"]), float(c["y"])))
    return first


def gadget_views(agent, map_name, matches, data, only=None, names=None, share=0, snap=False):
    """`only` keeps just those rounds. `names` picks the players to list. `share` is the part of all rounds a spot needs to be marked, on top of the usual 5.
    `snap` puts the heat's spots 50 cm apart: thousands take long to spread, and the pros' teams can then share the work."""
    room_at = partial(area_on, map_name)
    by_game = {m["game"]: i for i, m in enumerate(matches)}
    casts, rounds, hits = data
    if only is not None:
        rounds = {k: v for k, v in rounds.items() if k in only}
        casts = [c for c in casts if (c["game_id"], c["round"]) in only]
        hits = {k: v for k, v in hits.items() if k in only}
        if not rounds:
            return {}
    floor = open_floor(map_name, ledges=False)  # a ledge is no wall, so it must not cut the heat

    def gadget_group(ability, player, landed=False):
        kept = {k for k, (name, _) in rounds.items() if player in (EVERYONE, name)}
        rows = [c for c in casts if (c["game_id"], c["round"]) in kept]
        at = ("land_x", "land_y") if landed else ("x", "y")
        areas = {p: [(by_game[g], int(n)) for g, n in r] for p, r in rounds_at(rows, ability, room_at, at).items()}
        spots = rounds_at(rows, ability, lambda x, y: (x, y), at)
        screens = landed and ability == "toxic-screen"
        wires = screens or landed and ability in ("trapwire", "shear")
        shared = {}
        for key, placed in last_casts(rows, ability).items() if wires else ():
            for c in (c for c in placed if "wire" in c):  # a wire is a line, so its heat runs along it, on the player's side of a door
                (ax, ay), (bx, by) = c["wire"]
                dx, dy = c["land_x"] - (ax + bx) / 2, c["land_y"] - (ay + by) / 2
                steps = max(1, round(math.dist((ax, ay), (bx, by)) / 150))
                for i in range(steps):
                    t = (i + .5) / steps
                    if screens:  # a metre apart, as one is 60 m long, and only where there is floor under it
                        p = ((ax + (bx - ax) * t) // 100 * 100 + 50, (ay + (by - ay) * t) // 100 * 100 + 50)
                        if inside(PLANS[map_name].OUTLINE, *p):
                            shared.setdefault(p, []).append(key)
                    else:
                        shared.setdefault((ax + (bx - ax) * t + dx, ay + (by - ay) * t + dy), []).append(key)
        shared = lines = shared or spots
        if snap and not screens:
            shared = {}
            for (x, y), r in lines.items():
                shared.setdefault((x // 50 * 50 + 25, y // 50 * 50 + 25), []).extend(r)
        wide = [LANDING_BLUR] if landed and ability in CURVES else []
        found = group(len(kept), areas) | ({"heat": picture(heat(shared, floor, *wide))} if shared else {})
        if ability in ("trademark", "shear", "razorvine", "arc-rose", "toxic-screen", "poison-cloud"):
            found["every"] = round_refs(kept)  # These agents have no whole setup, which is what the page counts buys from
        if ability == "rendezvous":  # known only from a teleport, so it is out of those rounds, and `of` is all with Chamber
            found |= {"total": len({r for found_at in spots.values() for r in found_at}), "of": len(kept)}
        if landed and ability not in CURVES:
            found["usual"] = [] if wires else usual_spots(spots, room_at, max(5, share * len(kept)), partial(inside, PLANS[map_name].OUTLINE))
            for u in found["usual"]:
                x, y = u["at"]
                if (x // GRID, y // GRID) not in floor:  # rounding can put a spot by a wall inside it
                    col, row = min(floor, key=lambda c: math.dist(((c[0] + .5) * GRID, (c[1] + .5) * GRID), (x, y)))
                    u["at"] = [round((col + .5) * GRID), round((row + .5) * GRID)]
            hurt = effects(rows, hits, ability) if ability == "turret" else []
            for u in found["usual"] if ability == "turret" else []:
                u |= sight(map_name, *u["at"])
                if u["sees"]:
                    u["hits"] = proof(map_name, u["at"], hurt, hits)
            if wires:  # of all pros only ways that two players share, in half the usual share of rounds, as one room has many ways to put a wire
                put = [((key, room_at(c["land_x"], c["land_y"])), c["wire"]) for key, placed in last_casts(rows, ability).items() for c in placed if "wire" in c]
                stood = {key: ends[0] for (key, _), ends in put}
                for ends, placed in variations(put, max(10 if share else 2, share / 2 * len(kept))):
                    keys = {k for k, _ in placed}
                    if share and len({rounds[k][0] for k in keys}) < 2:
                        continue
                    if screens:  # the player's end first, as it is the only one the map marks
                        ends = sorted(ends, key=lambda end: math.dist(end, stood[min(keys)]))
                    found["usual"].append({"room": Counter(sorted(room for _, room in placed)).most_common(1)[0][0], "rounds": len(keys),
                                           "at": ends[0] if screens else [sum(v) / 2 for v in zip(*ends)], "wire": ends,
                                           "players": len({rounds[k][0] for k in keys}), "list": sorted((by_game[g], int(n)) for g, n in keys)})
            known = {r for spot in spots.values() for r in spot}
            if ability != "rendezvous":
                found["unknown"] = Counter(room_at(float(c["x"]), float(c["y"]))
                                           for r, (c, *_) in last_casts(rows, ability).items() if r not in known).most_common()
        if ability not in ("nanoswarm", "cyber-cage", "rendezvous", "arc-rose"):  # those are thrown all round long
            found["later"] = Counter(placed_later(rows, ability, room_at).values()).most_common()
        if ability == "turret" or ability in CURVES:  # trapwires do damage too, but the feed does not say which wire did it
            for a in found["areas"]:
                a["hits"] = [[by_game[c["game_id"]], int(c["round"]), round(live), damage]
                             for c, live, damage, _ in effects(rows, hits, ability)
                             if at[0] in c and room_at(float(c[at[0]]), float(c[at[1]])) == a["name"]]
        return found

    def round_refs(keys):
        return sorted((by_game[game], int(number)) for game, number in keys)

    names = names or sorted({name for name, _ in rounds.values()}, key=lambda n: (-sum(n == v[0] for v in rounds.values()), n))
    views = {}
    for view, ability, landed in GADGETS[agent]:
        views[view] = {p: {ANY_TIME: gadget_group(ability, p, landed)} for p in [EVERYONE, *names]}
    if agent in ("vyse", "viper"):
        return views
    if agent == "chamber":
        def ult_group(player, spots_of):
            kept = [k for k, (name, _) in rounds.items() if player in (EVERYONE, name)]
            # the likely view of a start is learned from Operator kills. angles.py tests it on ult kills
            return gun_group(map_name, by_game, [u | {"map": map_name, "game_id": g, "series": g, "round": n, "player": rounds[g, n][0], "agent": agent, "saved": False}
                                                 for g, n in kept for u in spots_of(hits[g, n])]) | {"of": len(kept)}
        for view, spots_of in (("ultStart", lambda u: [u["start"]] if u["start"] else []), ("ult", lambda u: u["kills"])):
            views[view] = {p: {ANY_TIME: ult_group(p, spots_of)} for p in [EVERYONE, *names]}
        shown = {view: {p: times for p, times in people.items() if times[ANY_TIME]["total"] or view.startswith("trip")} for view, people in views.items()}
        return {view: people for view, people in shown.items() if people}

    def rooms_of(ability):
        """Return {round: [the room the player stood in for each gadget left out]}."""
        return {key: sorted(room_at(float(c["x"]), float(c["y"])) for c in placed) for key, placed in last_casts(casts, ability).items()}

    def named(gadget, room, key, many=""):
        """Name a gadget that stays, or say that it came after the start or not at all."""
        return f"{room} {gadget}" if room else f"{gadget}{many} placed later" if key in late[gadget] else f"no {gadget}{many}"

    # a setup is the rooms of the gadgets that stay, with the rooms of the loose ones and of those placed after the start counted inside it
    casts = [c for c in casts if (c["game_id"], c["round"]) in rounds]
    late = {gadget: placed_later(casts, gadget, room_at) for gadget in ("turret", "alarmbot", "trapwire", "spycam")}
    if agent == "killjoy":
        turrets, alarmbots = rooms_of("turret"), rooms_of("alarmbot")
        view, loose, thrown, at = "setup", "swarms", "nanoswarm", ("land_x", "land_y")

        def describe(key):
            (turret,), (alarmbot,) = turrets.get(key, [None]), alarmbots.get(key, [None])
            return f"{named('turret', turret, key)}, {named('alarmbot', alarmbot, key)}", {"turret": turret, "alarmbot": alarmbot}
    else:
        wires, cameras = rooms_of("trapwire"), rooms_of("spycam")
        view, loose, thrown, at = "cypherSetup", "cages", "cyber-cage", ("x", "y")

        def describe(key):
            placed, (camera,) = wires.get(key, []), cameras.get(key, [None])
            rooms = list(dict.fromkeys(placed))
            name = f"Two {rooms[0]} trapwires" if len(rooms) < len(placed) else f"{' and '.join(rooms)} trapwire{'s' * (len(rooms) > 1)}" if rooms else named("trapwire", None, key, "s")
            return f"{name}, {named('spycam', camera, key)}", {"wires": placed, "camera": camera}

    setups, by_round = {}, {}
    for key in rounds:
        name, parts = describe(key)
        name = name[0].upper() + name[1:]
        setups.setdefault(name, {"parts": parts, "rounds": set(), "loose": {}, "late": {}})["rounds"].add(key)
        by_round[key] = name
        for gadget, found in late.items():
            if key in found:
                setups[name]["late"].setdefault((gadget, found[key]), set()).add(key)
    for key, placed in last_casts(casts, thrown).items():
        if key not in by_round:
            continue
        for cast in placed:
            room = room_at(float(cast[at[0]]), float(cast[at[1]]))
            setups[by_round[key]]["loose"].setdefault(room, set()).add(key)

    def setup_group(player):
        kept = {key for key, (name, _) in rounds.items() if player in (EVERYONE, name)}
        selected = {name: setup["rounds"] & kept for name, setup in setups.items()}
        found = group(len(kept), {name: round_refs(keys) for name, keys in selected.items() if keys})
        for area in found["areas"]:
            setup = setups[area["name"]]
            loose_areas = [(room, keys & kept) for room, keys in setup["loose"].items()]
            area.update(setup["parts"] | {loose: [
                {"name": room, "rounds": round_refs(keys)}
                for room, keys in sorted(loose_areas, key=lambda item: (-len(item[1]), item[0])) if keys],
                "late": [{"gadget": gadget.capitalize(), "name": room, "rounds": round_refs(keys & kept)}
                         for (gadget, room), keys in sorted(setup["late"].items(), key=lambda item: (-len(item[1]), item[0])) if keys & kept]})
        return found

    views[view] = {p: {ANY_TIME: setup_group(p)} for p in [EVERYONE, *names]}
    return views


@cache
def on_floor(map_name, at):
    """The spot, or the nearest floor if it is inside a wall, as rounding can put it there."""
    floor = open_floor(map_name, ledges=False)
    if (at[0] // GRID, at[1] // GRID) in floor:
        return at
    return min((((c + .5) * GRID, (r + .5) * GRID) for c, r in floor), key=lambda p: math.dist(p, at))


@cache
def shot_view(map_name, start, end):
    """The floor in a 50 degree view from where a kill was shot, towards the person killed."""
    return turret_view(map_name, on_floor(map_name, start), bearing(start, end), 2 * WIDE, end, PLAYER_SIGHT)


def start_view(map_name, at, room):
    """Return the room of a start spot and, where pros shot from it often enough, the room they shot into, how many did and the floor in view."""
    at = on_floor(map_name, at)
    angle = held(map_name, at)
    return {"room": room} | ({"to": angle["to"], "shots": angle["shots"], "of": angle["of"],
                              "view": turret_view(map_name, at, angle["bearing"], 2 * WIDE, limit=PLAYER_SIGHT)} if angle and angle["to"] != room else {})


def walked(map_name, track):
    """[[second, x, y, joined], ...] to 50 cm. joined: seen at most 3 seconds after the point before, with no wall between, so a line may join them."""
    points = [(t, *turn(map_name, x, y)) for t, x, y in track]
    return [[t, round(x / 50) * 50, round(y / 50) * 50, int(i > 0 and t - points[i - 1][0] <= 3 and not blocked(map_name, points[i - 1][1:], (x, y)))]
            for i, (t, x, y) in enumerate(points)]


def gun_group(map_name, by_game, rows):
    """One finding from round starts or kills with a gun. `by_game` numbers the matches."""
    areas = {p: [(by_game[g], n) for g, _, n in r] for p, r in rounds_by(rows, spot).items()}
    # rounded to 50 cm, so the page holds no exact positions
    dots = {}
    for r in rows:
        if r["x"]:
            dots.setdefault((round(float(r["x"]) / 50) * 50, round(float(r["y"]) / 50) * 50), []).append(spot(r))
    starts = rows and "victim_x" not in rows[0]
    found = group(len({(r["game_id"], r["round"]) for r in rows}), areas) | {
        "dots": [[*p, len(rooms), *([start_view(map_name, p, max(rooms, key=rooms.count))] if starts else [])] for p, rooms in dots.items()]}
    # who held it: [match, round, player, agent], and at a round's start whether it was saved from the round before
    found["held"] = sorted({(by_game[r["game_id"]], int(r["round"]), r["player"], r["agent"], *([str(r["saved"]) == "True"] if starts else [])) for r in rows})
    for a in found["areas"] if rows and "victim_x" in rows[0] else []:  # each kill: from, to, the room the victim was in, cm moved, seconds, view
        a["shots"] = []
        for r in rows:
            if r["x"] and r["victim_x"] and spot(r) == a["name"]:
                ends = [(float(r[f"{who}x"]), float(r[f"{who}y"])) for who in ("", "victim_")]
                start, end, moved = clear_shot(map_name, *ends)
                a["shots"].append([*start, *end, area_on(map_name, *ends[1]), moved, round(float(r["seconds"])), shot_view(map_name, tuple(start), tuple(end))])
    return found


def operator_views(map_name, matches, starts, kills, only=None):
    """`starts` and `kills` are one team's rows on the map, as operator_profile.load() returns them."""
    by_game = {m["game"]: i for i, m in enumerate(matches)}  # an abandoned map can be played again in the same series
    starts, kills = ([r | {"series": r["game_id"]} for r in found if only is None or (r["game_id"], r["round"]) in only] for found in (starts, kills))

    operator_group = partial(gun_group, map_name, by_game)

    def players(rows):
        """The main holder comes first, so the page opens on them."""
        if not rows:
            return {}
        first, *rest = rounds_by(rows, lambda r: r["player"])
        return {p: [r for r in rows if p in (EVERYONE, r["player"])] for p in [first, EVERYONE, *rest]}

    views = {
        "start": {p: {ANY_TIME: operator_group(rows)} for p, rows in players(starts).items()},
        "kills": {p: {ANY_TIME: operator_group(rows), **{b: operator_group([r for r in rows if bucket(r) == b]) for b in BUCKETS}}
                  for p, rows in players(kills).items()}}
    # the kills play over time, with everyone who started a round with the Operator: [match, round, player, last second, walked()]
    for p, times in views["kills"].items():
        times[ANY_TIME]["tracks"] = [[by_game[r["game_id"]], int(r["round"]), r["player"], r["until"], walked(map_name, r["track"])]
                                     for r in starts if r.get("track") and p in (EVERYONE, r["player"])]
    return {view: people for view, people in views.items() if people}


def part(found, team, matches):
    """One team's part of an agent's rounds gathered from all pro teams, from its own matches only."""
    casts, facts, hits = found
    games = {m["game"] for m in matches}
    rounds = {k: (player_name(f), None) for k, f in facts.items() if f["team_id"] == team and k[0] in games}
    return [c for c in casts if (c["game_id"], c["round"]) in rounds], rounds, hits


@cache
def current_names():
    return {p["player_id"]: p["name"] for p in rows("players.csv")}


def player_name(row):
    """The name a player goes by now, so a renamed one is not listed twice."""
    return current_names().get(row["player_id"], row["player"])


def team_operators(map_name):
    """Return {team id: {"defence", "views", and the same for each kind of buy}} for every pro team that defended on a map in its latest season, from out/weapons/."""
    spread.cache_clear()
    defended, starts, kills = {}, {}, {}
    for series in season()[1]:
        found = json.loads((WEAPONS / f"{series}.json").read_text(encoding="utf-8"))
        for r in found["rounds"]:
            if r["map"] == map_name:
                defended.setdefault(r["team_id"], {})[r["game_id"], str(r["round"])] = r["loadout"]
        for kind, into in (("starts", starts), ("kills", kills)):
            for r in found[kind]:
                if (r["map"], r["side"], r["weapon"]) == (map_name, "defender", "operator"):
                    row = {"map": map_name, "game_id": r["game_id"], "series": series, "round": str(r["round"]), "player": player_name(r),
                           "agent": r["agent"], "saved": r.get("saved"), "x": r["at"][0], "y": r["at"][1], "until": r.get("until"), "track": r.get("track")}
                    if kind == "kills":
                        row |= {"seconds": r["seconds"], "victim_x": r["to"][0], "victim_y": r["to"][1]}
                    into.setdefault(r["team_id"], []).append(turned(map_name, row, ("x", "y"), ("victim_x", "victim_y")))
    out = {}
    for team, rounds in defended.items():
        matches = match_list(map_name, team)
        games = {m["game"] for m in matches}
        rounds = {k: loadout for k, loadout in rounds.items() if k[0] in games}
        if not rounds:
            continue
        split = by_buy(rounds)
        views = partial(operator_views, map_name, matches, *([r for r in found.get(team, []) if r["game_id"] in games] for found in (starts, kills)))
        out[team] = {"defence": len(rounds), "views": views()} | {kind: {"defence": len(split[kind]), "views": views(split[kind])} for kind in BUYS}
    return out


def write_teams(gadgets, operators):
    """Write one file per pro team from {(map, agent): {team: {kind: views}}} and {map: team_operators()}.
    Return [{"id", "name", "year", "maps": {map: defence rounds}}] of the teams with something to show, by name."""
    folder = PATH.parent / "teams"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.json"):
        old.unlink()
    listed = []
    for team, name in sorted(season()[2].items(), key=lambda t: t[1].lower()):
        found = {}
        for map_name, teams in operators.items():
            if team == FLYQUEST_RED or team not in teams:  # FlyQuest Red's findings are in scouting.json
                continue
            here = teams[team]
            views = {kind: {v: people for agent in GADGETS for v, people in gadgets[map_name, agent].get(team, {}).get(kind, {}).items()}
                     | (here[kind] if kind else here)["views"] for kind in KINDS}
            if views[None]:
                found[map_name] = {"defence": here["defence"], "views": views[None], **{k: {"defence": here[k]["defence"], "views": views[k]} for k in BUYS},
                                   "matches": [{k: m[k] for k in SHOWN} for m in match_list(map_name, team)]}
        if found:
            (folder / f"{team}.json").write_text(json.dumps({"maps": found}, separators=(",", ":")), encoding="utf-8")
            listed.append({"id": team, "name": name, "year": season()[3][team], "maps": {m: f["defence"] for m, f in found.items()}})
    return listed


def pros(map_name, agent):
    """Return every pro team's findings with an agent on a map, in the same shape as FlyQuest Red's, and the rounds they cover.
    Then the same for each team alone, {team id: {kind: views}}."""
    spread.cache_clear()  # one map's walks can take hundreds of MB, and a worker does many maps
    casts, facts, hits = load_pros(map_name, agent)
    assert len(facts) == PRO_ROUNDS[agent].get(map_name, 0), (map_name, agent, len(facts))
    if not facts:
        return None, {}
    gathered = casts, facts, hits
    # both teams can play the agent in one game, so a match here is one team's defence in it
    key = lambda k: (f"{k[0]} {facts[k]['team_id']}", k[1])
    casts = [c | {"game_id": key((c["game_id"], c["round"]))[0]} for c in casts]
    first, games = {}, {}
    for g in rows("games.csv"):
        games[g["game_id"]] = g
        first[g["series_id"]] = min(first.get(g["series_id"], "9"), g["started_at"][:10])
    matches = {}
    for k, f in facts.items():
        g = games[k[0]]
        other = g["team2_name"] if f["team_id"] == g["team1_id"] else g["team1_name"]
        matches[key(k)[0]] = {"series": g["series_id"], "opponent": f"{plain(f['team'])} v {plain(other)}", "date": first[g["series_id"]],
                              "turretDamage": turret_damage(g), "buys": buys(g["series_id"], g["game_id"])}
    matches = sorted(({"game": game} | m for game, m in matches.items()), key=lambda m: (m["date"], m["series"], m["game"]))
    # a player keeps their latest name and team
    latest = {f["player_id"]: f for _, f in sorted(facts.items(), key=lambda kf: first[games[kf[0][0]]["series_id"]])}
    names = Counter(f["player"] for f in latest.values())
    name = {i: f["player"] if names[f["player"]] == 1 else f"{f['player']} ({plain(f['team'])})" for i, f in latest.items()}
    rounds = {key(k): (name[f["player_id"]], None) for k, f in facts.items()}
    data = casts, rounds, {key(k): h for k, h in hits.items()}
    gear = {k: f["loadout"] for k, f in facts.items()}
    split = by_buy({key(k): g for k, g in gear.items()})
    listed = [n for n, count in Counter(n for n, _ in rounds.values()).most_common() if count >= PROS_LEAST]
    views = partial(gadget_views, agent, map_name, matches, data, names=listed, share=.02, snap=True)
    about = {"teams": len({f["team_id"] for f in facts.values()}), "players": len(latest),
             "of": {name[i]: plain(f["team"]) for i, f in latest.items() if name[i] in listed},
             "matches": [{k: m[k] for k in SHOWN} for m in matches]}
    together = about, {kind: views(split[kind]) for kind in KINDS}, set(rounds)
    # after the pros together, whose walks these can use again
    split, alone = by_buy(gear), {}
    for one in sorted({f["team_id"] for f in facts.values()}):
        its = match_list(map_name, one)
        found = part(gathered, one, its)
        if found[1]:
            alone[one] = {kind: gadget_views(agent, map_name, its, found, split[kind], snap=True) for kind in KINDS}
    return together, alone


def write_pros(map_name, found):
    """Write one map's file from {agent: pros()} and return how many rounds it holds. Each agent has its own matches, which
    its rounds point into. A map without any of the agents gets no file."""
    path = PATH.parent / "pros" / f"{map_name}.json"
    path.unlink(missing_ok=True)
    found = {agent.title(): f for agent, f in found.items() if f}
    if not found:
        return 0
    data = {"agents": {agent: about for agent, (about, *_) in found.items()},
            "views": {v: people for _, views, _ in found.values() for v, people in views[None].items()},
            **{kind: {"views": {v: people for _, views, _ in found.values() for v, people in views[kind].items()}} for kind in BUYS}}
    path.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    return len(set().union(*(rounds for *_, rounds in found.values())))  # a team can play both agents in one round


def own_agent(name, agent, split):
    """FlyQuest Red's findings with one agent on one map, {kind: views}."""
    matches = match_list(name)
    data = load_killjoy(name) if agent == "killjoy" else part(load_pros(name, agent), FLYQUEST_RED, matches)
    return {kind: gadget_views(agent, name, matches, data, split[kind]) for kind in KINDS}


def own(name, split, defence):
    """FlyQuest Red's side of one map. Every finding lives in ["views"][view][player][time] or, for one kind of buy, [kind]["views"][view][player][time]."""
    spread.cache_clear()  # one map's walks can take hundreds of MB, and a worker does many maps
    plan, matches = PLANS[name], match_list(name)
    starts, kills = ([r for r in load_operator(kind, "defender") if r["map"] == name] for kind in ("operators", "operator_kills"))
    kills = [k for k in kills if k["after_round"] == "False"]
    tracks = {(s["game_id"], str(s["round"]), s["player_id"]): {k: s.get(k) for k in ("until", "track")} for series in {m["series"] for m in matches}
              for s in json.loads((WEAPONS / f"{series}.json").read_text(encoding="utf-8"))["starts"] if s["weapon"] == "operator"}
    starts = [r | tracks.get((r["game_id"], r["round"], r["player_id"]), {}) for r in starts]
    gadgets = [own_agent(name, agent, split) for agent in GADGETS if name in OWN_MAPS[agent]]
    views = lambda kind: {v: people for found in gadgets for v, people in found[kind].items()} | operator_views(name, matches, starts, kills, split[kind])
    return {
        "defence": sum(r["map"] == name for r in load_operator("rounds", "defender")),
        **{kind: {"defence": defence[kind][name], "views": views(kind)} for kind in BUYS},
        "plan": {"outline": plan.OUTLINE, "sites": plan.SITES, "boxes": plan.BOXES, "walls": plan.WALLS, "ledges": plan.LEDGES, "barriers": plan.BARRIERS,
                 **{key.lower(): getattr(plan, key, []) for key in ("TUNNELS", "BLOCKS", "WINDOWS", "ROUTES")},
                 "rooms": ROOMS[name], "labels": {n: p[0] for n, p in CALLOUTS[name].items()}},
        "checked": name == "haven",  # places compared with match video
        "matches": [{k: m[k] for k in SHOWN} for m in matches],
        "views": views(None)}


def build(pool, split, defence):
    """Every map at once: the pros' and teams' files are written, FlyQuest Red's findings are returned."""
    # the biggest maps go first, so none is left running alone at the end
    jobs = sorted(((name, agent) for name in PLANS for agent in GADGETS), key=lambda j: -PRO_ROUNDS[j[1]].get(j[0], 0))
    pro = {job: pool.submit(pros, *job) for job in jobs}
    found = {name: pool.submit(own, name, split, defence) for name in PLANS}
    operators = {name: pool.submit(team_operators, name) for name in PLANS}
    gadgets, operators = {job: pro[job].result()[1] for job in jobs}, {name: f.result() for name, f in operators.items()}
    check_teams(gadgets, operators, {name: f.result() for name, f in found.items()})
    pro_rounds = {name: write_pros(name, {agent: pro[name, agent].result()[0] for agent in GADGETS}) for name in PLANS}
    # the pros' findings are in pros/<map>.json, so here is only how many rounds they have
    return {"team": "FlyQuest Red", "teams": write_teams(gadgets, operators), "grid": GRID,
            "maps": {name: found[name].result() | {"pros": pro_rounds[name]} for name in PLANS}}


def same_rounds(made, kept, where):
    """Findings made the way every other team's are must hold the same rounds as FlyQuest Red's own."""
    def held_rounds(views):
        return {(v, p, t): (f["total"], sorted((a["name"], [list(r) for r in a["rounds"]]) for a in f["areas"]))
                for v, people in views.items() for p, times in people.items() for t, f in times.items()}
    made, kept = held_rounds(made), held_rounds(kept)
    assert made.keys() == kept.keys(), (where, made.keys() ^ kept.keys())
    # an estimated spot can differ a little: the floor heights on Haven are learned from other matches
    wrong = [k for k in kept if made[k] != kept[k] and k[0] not in ("placed", "alarmbotPlaced", "landing", "setup")]
    assert not wrong, (where, wrong)


def check_teams(gadgets, operators, own_maps):
    for name, mine in own_maps.items():
        theirs = operators[name].get(FLYQUEST_RED)
        assert (theirs["defence"] if theirs else 0) == mine["defence"], name
        for kind in KINDS:
            made = dict((theirs[kind] if kind else theirs)["views"]) if theirs else {}
            for agent in GADGETS:
                made |= gadgets[name, agent].get(FLYQUEST_RED, {}).get(kind, {})
            same_rounds(made, (mine[kind] if kind else mine)["views"], (name, kind))


def swap(views, agent, new):
    """Put an agent's new views where its old ones were."""
    old = {v for v, *_ in GADGETS[agent]} | {"killjoy": {"setup"}, "cypher": {"cypherSetup"}, "chamber": {"ultStart", "ult"}}.get(agent, set())
    kept = list(views.items())
    at = next((i for i, (v, _) in enumerate(kept) if v in old), len(kept))
    views.clear()
    views.update(kept[:at] + list(new.items()) + [(v, people) for v, people in kept[at:] if v not in old])


def swap_all(holder, agent, found):
    """swap() for all rounds and for each kind of buy."""
    for kind in KINDS:
        swap((holder[kind] if kind else holder)["views"], agent, found.get(kind, {}))


def redo(pool, agent, split, defence):
    """Work out one agent again on every map and put it into the files. Nothing is written before every check has passed.

    shortcut: it trusts that the matches are those of the last full export, so each team and map is already in the files. Else it stops."""
    names = sorted((name for name in PLANS if PRO_ROUNDS[agent].get(name)), key=lambda name: -PRO_ROUNDS[agent][name])
    jobs = {name: pool.submit(pros, name, agent) for name in names}
    mine = {name: pool.submit(own_agent, name, agent, split) for name in OWN_MAPS[agent]}
    data, teams = json.loads(PATH.read_text(encoding="utf-8")), {}
    for name in names:
        for team, found in jobs[name].result()[1].items():
            if team != FLYQUEST_RED:  # its findings are in scouting.json
                teams.setdefault(team, {})[name] = found
    for name, job in mine.items():
        alone = jobs[name].result()[1][FLYQUEST_RED]
        for kind, views in job.result().items():
            same_rounds(alone[kind], views, (name, kind))
        swap_all(data["maps"][name], agent, job.result())
    check(data, defence)
    listed = {t["id"]: t["maps"] for t in data["teams"]}
    missing = [(team, name) for team, maps in teams.items() for name in maps if name not in listed.get(team, {})]
    assert not missing, ("not in the last full export, so run that", missing)
    for name in names:
        (about, views, _), _ = jobs[name].result()
        path = PATH.parent / "pros" / f"{name}.json"
        found = json.loads(path.read_text(encoding="utf-8"))
        found["agents"][agent.title()] = about
        swap_all(found, agent, views)
        path.write_text(json.dumps(found, separators=(",", ":")), encoding="utf-8")
    for team, maps in teams.items():
        path = PATH.parent / "teams" / f"{team}.json"
        found = json.loads(path.read_text(encoding="utf-8"))
        for name, views in maps.items():
            swap_all(found["maps"][name], agent, views)
        path.write_text(json.dumps(found, separators=(",", ":")), encoding="utf-8")
    return data


def check(data, defence):
    views = {"wire": 1, "screen": 2, "cloud": 3, "start": 4}
    swap(views, "viper", {"screenPlaced": 5, "screen": 6})
    assert list(views.items()) == [("wire", 1), ("screenPlaced", 5), ("screen", 6), ("start", 4)]
    for name, m in data["maps"].items():  # every defence round is one kind of buy
        assert sum(m[kind]["defence"] for kind in BUYS) == m["defence"], name
        for view, people in m["views"].items():
            for player, times in people.items() if view != "kills" else ():
                parts = [m[kind]["views"].get(view, {}).get(player, {}).get(ANY_TIME) for kind in BUYS]
                assert sum(p["total"] for p in parts if p) == times[ANY_TIME]["total"], (name, view, player)
    assert sum(h[4] for m in data["maps"].values() for t in m["views"].get("start", {}).get(EVERYONE, {}).values() for h in t["held"]) == 60  # saved
    for name, m in data["maps"].items():  # the checked rounds of each agent, less those where a team played both
        counts = [PRO_ROUNDS[agent].get(name, 0) for agent in GADGETS]
        assert max(counts) <= m["pros"] <= sum(counts)
    def areas(found):
        return {a["name"]: len({tuple(r) for r in a["rounds"]}) for a in found["areas"]}
    cypher = {v: data["maps"]["fracture"]["views"][v] for v in ("cypherSetup", "wire", "trapwire", "spycam", "cage")}
    assert all(people[p][ANY_TIME]["total"] == 12 for people in cypher.values() for p in (EVERYONE, "melya"))
    assert sum(areas(cypher["cypherSetup"][EVERYONE][ANY_TIME]).values()) == 12  # every round has one setup
    ults = Counter()
    for name, defended in (("breeze", 24), ("fracture", 12)):
        chamber = {v: data["maps"][name]["views"][v][EVERYONE][ANY_TIME] for v in ("trip", "tripPlaced", "ultStart", "ult")}
        assert chamber["trip"]["total"] == len(chamber["trip"]["every"]) == chamber["tripPlaced"]["total"] == chamber["ult"]["of"] == defended
        ults["used"] += chamber["ultStart"]["total"]
        ults["rounds"] += chamber["ult"]["total"]
        ults["kills"] += sum(len(a["shots"]) for a in chamber["ult"]["areas"])
    assert (ults["used"], ults["rounds"], ults["kills"]) == (4, 3, 4)
    vyse = {v: data["maps"]["lotus"]["views"][v][EVERYONE][ANY_TIME] for v in ("shear", "razorvine", "shearPlaced", "vines")}
    assert all(v["total"] == len(v["every"]) == 7 for v in vyse.values())
    assert all(len({tuple(r) for a in v["areas"] for r in a["rounds"]}) + sum(n for _, n in v.get("unknown", [])) == 6 for v in vyse.values())
    assert areas(vyse["shear"]) == {"A Stairs": 4, "B Upper": 1, "Defender Spawn": 1}
    assert areas(vyse["razorvine"]) == {"A Stairs": 4, "B Upper": 1, "Defender Spawn": 1, "A Site": 1, "B Site": 1}
    rose = data["maps"]["lotus"]["views"]["rose"][EVERYONE][ANY_TIME]
    assert rose["total"] == 7 and areas(rose) == {"A Top": 1, "C Hall": 1, "C Link": 1, "C Bend": 1, "A Stairs": 1, "C Site": 1}
    assert all(data["maps"]["lotus"]["views"][view]["melya"][ANY_TIME]["total"] == 7 for view in vyse)
    assert all("later" in finding for finding in vyse.values())
    viper_rounds = {"split": 90, "haven": 88, "breeze": 53, "corrode": 31, "bind": 24, "lotus": 7}
    viper_areas = {
        "split": {"screen": {"B Stairs": 82, "A Back": 8},
                  "cloud": {"B Tower": 73, "A Site": 4, "Mid Vent": 2, "A Rafters": 1}},
        "haven": {"screen": {"B Site": 84, "A Site": 3, "C Site": 1},
                  "cloud": {"C Link": 54, "C Site": 11, "C Garage": 5, "Defender Spawn": 2, "A Site": 2, "A Link": 1}},
        "breeze": {"screen": {"Defender Side Arches": 21, "B Site": 16, "B Tunnel": 13, "A Site": 2, "A Ramp": 1},
                   "cloud": {"B Site": 27, "A Site": 8, "Defender Side Arches": 2, "B Tunnel": 2}},
        "corrode": {"screen": {"B Site": 27, "A Pocket": 2},
                    "cloud": {"Defender Spawn": 23, "B Site": 2, "B Elbow": 1, "A Yard": 1, "A Site": 1}},
        "bind": {"screen": {"B Window": 18, "A Lamps": 6}, "cloud": {"B Site": 18, "A Site": 6}},
        "lotus": {"screen": {"B Site": 7}, "cloud": {"C Bend": 5, "B Site": 1}},
    }
    assert sum(viper_rounds.values()) == 293
    for name, total in viper_rounds.items():
        viper = {v: data["maps"][name]["views"][v] for v in ("screen", "screenPlaced", "cloud")}
        assert all(viper[v][EVERYONE][ANY_TIME]["total"] == len(viper[v][EVERYONE][ANY_TIME]["every"]) == total for v in viper)
        assert all(viper[v]["melya"][ANY_TIME]["total"] == total for v in viper)
        assert all(areas(viper[v][EVERYONE][ANY_TIME]) == viper_areas[name][v.removesuffix("Placed")] for v in viper)
        assert all("later" in viper[v][EVERYONE][ANY_TIME] for v in viper)
        assert not viper["screenPlaced"][EVERYONE][ANY_TIME]["unknown"]
    haven, split = data["maps"]["haven"], data["maps"]["split"]
    assert (haven["defence"], split["defence"]) == (100, 90)
    # most checks read the finding for any time
    views = {v: {p: times[ANY_TIME] for p, times in people.items()} for v, people in haven["views"].items()}
    assert [views["turret"][p]["total"] for p in (EVERYONE, "Jazzyk1ns", "melya")] == [100, 88, 12]
    turret, alarmbot, nanoswarm = (areas(views[v][EVERYONE]) for v in ("turret", "alarmbot", "nanoswarm"))
    assert (turret["C Garage"], turret["C Site"], alarmbot["B Site"]) == (59, 29, 76)
    assert (nanoswarm["B Site"], nanoswarm["C Site"]) == (52, 39)
    hurt = lambda view: {tuple(h[:2]) for a in views[view][EVERYONE]["areas"] for h in a["hits"]}
    assert (len(hurt("turret")), len(hurt("nanoswarm"))) == (10, 11) and hurt("landing") == hurt("nanoswarm")
    placed = views["placed"][EVERYONE]
    assert not placed["unknown"] and areas(placed) == {"C Garage": 59, "C Site": 29, "B Site": 11, "A Site": 1}
    bot = views["alarmbotPlaced"][EVERYONE]
    assert not bot["unknown"] and bot["total"] == 100 and areas(bot)["B Site"] == 76
    assert "C Garage" in {u["room"] for u in placed["usual"]}  # seen on the VOD of 2934574 map 5, round 2
    assert all(0 <= u["hits"][0] <= u["hits"][1] and (u["hits"][2] is None) == (u["hits"][0] == u["hits"][1]) for u in placed["usual"])
    assert all("view" in u for u in placed["usual"]) and not any("view" in u for u in bot["usual"])
    assert areas(views["start"]["edith"]) == {"A Site": 17, "C Site": 14, "B Site": 2, "C Garage": 1}
    times = haven["views"]["kills"]["edith"]
    kill_count = {t: sum(len(a["rounds"]) for a in g["areas"]) for t, g in times.items()}
    assert (kill_count[ANY_TIME], times[ANY_TIME]["total"]) == (18, 15)
    assert sum(kill_count[b] for b in BUCKETS) == 18
    for view in ("turret", "start"):  # one spot per player per round, so the places add up to the total
        for player, found in views[view].items():
            if player != EVERYONE or view == "turret":
                assert sum(areas(found).values()) == found["total"]
    assert sum(d[2] for d in views["start"]["edith"]["dots"]) == 34
    watched = Counter()
    for _, _, n, seen in views["start"]["edith"]["dots"]:
        watched[seen.get("to")] += n
    assert watched["A Long"] == 9 and watched["C Long"] >= 8  # by the A Long barrier, and the back of C Site
    held, kills = (split["views"][v]["edith"][ANY_TIME] for v in ("start", "kills"))
    assert held["total"] == 29 and areas(held)["A Ramps"] == 6
    assert sum(len(a["rounds"]) for a in kills["areas"]) == 22
    all_setups = views["setup"][EVERYONE]
    assert all_setups["total"] == 100
    letters = Counter(haven["matches"][m]["buys"][r - 1] for a in all_setups["areas"] for m, r in a["rounds"])
    assert letters.total() == 100 and not letters["-"] and letters["f"] <= 72 <= letters["f"] + letters["p"]  # the 72 full buys, less any in a pistol round
    all_setup_counts = areas(all_setups)
    assert (all_setup_counts["C Garage turret, B Site alarmbot"],
            all_setup_counts["C Site turret, B Site alarmbot"],
            all_setup_counts["C Garage turret, no alarmbot"], all_setup_counts["C Garage turret, alarmbot placed later"]) == (53, 23, 3, 2)
    assert sum(n for name, n in areas(all_setups).items() if name.endswith((", no alarmbot", ", alarmbot placed later"))) == 9
    all_by_name = {a["name"]: a for a in all_setups["areas"]}
    assert {s["name"]: len({tuple(r) for r in s["rounds"]}) for s in all_by_name["C Garage turret, B Site alarmbot"]["swarms"]} == {
        "B Site": 40, "C Site": 25, "C Garage": 5, "A Long": 1, "C Cubby": 1, "C Long": 1, "Mid Doors": 1}
    assert {s["name"]: len({tuple(r) for r in s["rounds"]}) for s in all_by_name["C Site turret, B Site alarmbot"]["swarms"]} == {
        "C Site": 13, "B Site": 8, "C Garage": 4, "C Long": 1}
    assert {s["name"]: len({tuple(r) for r in s["rounds"]}) for s in all_by_name["C Garage turret, alarmbot placed later"]["swarms"]} == {"C Site": 2}
    jazzy_setups = views["setup"]["Jazzyk1ns"]
    melya_setups = views["setup"]["melya"]
    assert (jazzy_setups["total"], areas(jazzy_setups)["C Garage turret, B Site alarmbot"],
            areas(jazzy_setups)["C Site turret, B Site alarmbot"]) == (88, 50, 22)
    assert (melya_setups["total"], areas(melya_setups)["C Garage turret, B Site alarmbot"]) == (12, 3)

    full_setups = haven["fullBuys"]["views"]["setup"][EVERYONE][ANY_TIME]
    assert full_setups["total"] == 72
    full_setup_counts = areas(full_setups)
    assert (full_setup_counts["C Garage turret, B Site alarmbot"],
            full_setup_counts["C Site turret, B Site alarmbot"],
            full_setup_counts["C Garage turret, alarmbot placed later"]) == (44, 17, 2)
    assert sum(n for name, n in areas(full_setups).items() if name.endswith(", alarmbot placed later")) == 3
    full_by_name = {a["name"]: a for a in full_setups["areas"]}
    assert {s["name"]: len({tuple(r) for r in s["rounds"]}) for s in full_by_name["C Garage turret, B Site alarmbot"]["swarms"]} == {
        "B Site": 35, "C Site": 21, "C Garage": 5, "C Cubby": 1, "C Long": 1, "Mid Doors": 1}
    assert {s["name"]: len({tuple(r) for r in s["rounds"]}) for s in full_by_name["C Site turret, B Site alarmbot"]["swarms"]} == {
        "C Site": 12, "B Site": 5, "C Garage": 3, "C Long": 1}
    assert {s["name"]: len({tuple(r) for r in s["rounds"]}) for s in full_by_name["C Garage turret, alarmbot placed later"]["swarms"]} == {"C Site": 2}
    assert [(s["gadget"], s["name"], len(s["rounds"])) for s in full_by_name["C Garage turret, alarmbot placed later"]["late"]] == [("Alarmbot", "B Site", 2)]
    for map_views in (haven["views"], haven["fullBuys"]["views"]):
        for by_time in map_views["setup"].values():
            setup = by_time[ANY_TIME]
            assert sum(len({tuple(r) for r in area["rounds"]}) for area in setup["areas"]) == setup["total"]
    ascent = data["maps"]["ascent"]
    assert (ascent["defence"], ascent["fullBuys"]["defence"]) == (24, 17)
    ascent_views = {v: areas(people[EVERYONE][ANY_TIME]) for v, people in ascent["views"].items()}
    assert ascent_views["turret"] == ascent_views["placed"] == {"B Site": 21, "A Site": 2, "Mid Plaza": 1}
    assert (ascent_views["alarmbot"]["Mid Plaza"], ascent_views["alarmbotPlaced"]["Mid Plaza"]) == (19, 21)
    assert ascent_views["nanoswarm"]["Defender Spawn"] == ascent_views["landing"]["A Site"] == 14  # one practised long throw
    assert ascent_views["setup"]["B Site turret, Mid Plaza alarmbot"] == 17
    assert sum(defence["fullBuys"].values()) == 278
    assert (haven["fullBuys"]["defence"], split["fullBuys"]["defence"]) == (72, 64)
    full_views = haven["fullBuys"]["views"]
    assert [full_views["turret"][p][ANY_TIME]["total"] for p in (EVERYONE, "Jazzyk1ns", "melya")] == [72, 64, 8]
    assert areas(full_views["turret"]["Jazzyk1ns"][ANY_TIME]) == {"C Garage": 43, "C Site": 16, "B Site": 5}
    assert areas(full_views["turret"]["melya"][ANY_TIME]) == {"C Garage": 4, "C Site": 2, "B Site": 2}
    full_turret, full_alarmbot, full_nanoswarm = (areas(full_views[v][EVERYONE][ANY_TIME])
                                                  for v in ("turret", "alarmbot", "nanoswarm"))
    assert (full_turret["C Garage"], full_turret["C Site"], full_turret["B Site"]) == (47, 18, 7)
    assert [full_views[v][EVERYONE][ANY_TIME]["total"] for v in ("turret", "alarmbot", "nanoswarm", "placed")] == [72, 72, 72, 72]
    assert full_alarmbot["B Site"] == 61
    assert (full_nanoswarm["B Site"], full_nanoswarm["C Site"]) == (42, 35)
    assert areas(full_views["placed"][EVERYONE][ANY_TIME]) == {"C Garage": 47, "C Site": 18, "B Site": 7}
    assert (full_views["start"]["edith"][ANY_TIME]["total"],
            split["fullBuys"]["views"]["start"]["edith"][ANY_TIME]["total"]) == (34, 29)


def main(agent=None):
    split, defence = load_buys()
    (PATH.parent / "pros").mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(2, max_tasks_per_child=1) as pool:  # each worker can hold over 1 GB, so it gives it back after a job; six froze an 8 GB laptop
        data = redo(pool, agent, split, defence) if agent else build(pool, split, defence)
    check(data, defence)
    PATH.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    print("wrote", PATH)


if __name__ == "__main__":
    if sys.argv[1:] and (len(sys.argv) > 2 or sys.argv[1] not in GADGETS):
        sys.exit(f"Give one agent ({', '.join(GADGETS)}), or nothing for the full export.")
    main(*sys.argv[1:])
