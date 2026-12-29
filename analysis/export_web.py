"""Write web/public/data/scouting.json, FlyQuest Red's findings with the rounds behind them, and data/pros/<map>.json, the same
Killjoy findings for every pro team.

Needs `python analysis/parse_match.py all` and `python analysis/pros.py` first. The files hold round lists, so git ignores
them, and the website must sit behind a password when hosted.
"""
import base64
import csv
import json
import math
import pathlib
import re
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import cache, partial
from itertools import groupby

from callouts import CALLOUTS, PLANS, ROOMS, area as area_on
from facing import clear_shot, facing, places, rivals, view as turret_view
from heatmap import GRID, KEEP, LANDING_BLUR, effects, heat, last_casts, load as load_killjoy, open_floor, rounds_at, usual_spots
from operator_profile import BUCKETS, bucket, load as load_operator, rounds_by, spot
from parse_match import FLYQUEST_RED, OUT
from pick import maps, rows
from pros import load as load_pros

EVERYONE, ANY_TIME = "Everyone", "Any time"
FULL_BUY = 20_000  # team gear value at barrier drop
KILLJOY_MAPS = ("haven", "ascent", "pearl")  # FlyQuest Red ran no Killjoy on the others in 2026
PROS_LEAST = 20  # rounds a pro needs to be listed by name. Everyone counts in the total.
SHOWN = ("series", "opponent", "date", "turretDamage")
PATH = pathlib.Path("web/public/data/scouting.json")


def turret_damage(game):
    """False for the older patches, whose feed never records turret damage. The first turret hit in any match is on 12.05."""
    return tuple(map(int, game["patch"].split("."))) >= (12, 5)


def match_list(map_name):
    """Return the matches on one map, oldest first, dated by the first map of each series."""
    found = []
    for g in maps:
        if g["map"] == map_name:
            found.append({
                "series": g["series_id"], "game": g["game_id"], "turretDamage": turret_damage(g),
                "opponent": g["team2_name"] if g["team1_name"] == "FlyQuest Red" else g["team1_name"],
                "date": min(m["started_at"] for m in maps if m["series_id"] == g["series_id"])[:10]})
    return sorted(found, key=lambda m: m["date"])


def load_full_buys():
    """Return full-buy (game_id, round) keys and full-buy defence counts by map."""
    rounds, defence = set(), Counter()
    for path in sorted(OUT.glob("rounds_[0-9]*.csv")):
        with open(path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row["team_id"] == FLYQUEST_RED and int(row["loadout"]) >= FULL_BUY:
                    rounds.add((row["game_id"], row["round"]))
                    if row["side"] == "defender":
                        defence[row["map"]] += 1
    return rounds, defence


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


def picture(cells):
    """Pack heat into one byte per cell, 255 at the hottest. The power keeps lesser spots visible but faint."""
    # one cell of padding takes its neighbour's heat, so the colour runs right up to the walls
    padded = {(c + i, r + j): 0 for c, r in cells for i in (-1, 0, 1) for j in (-1, 0, 1)}
    for c, r in padded:
        padded[c, r] = cells.get((c, r)) or max(cells.get((c + i, r + j), 0) for i in (-1, 0, 1) for j in (-1, 0, 1))
    left, top = min(c for c, _ in padded), min(r for _, r in padded)
    wide, high = max(c for c, _ in padded) - left + 1, max(r for _, r in padded) - top + 1
    peak = max(padded.values())
    levels = [round(255 * (padded.get((left + c, top + r), 0) / peak) ** .6) for r in range(high) for c in range(wide)]
    levels = [level if level >= 8 else 0 for level in levels]  # too faint to see on the page
    # most cells are cold, so a run of zeros is packed as a zero and its length
    packed = bytearray()
    for level, run in groupby(levels):
        run = len(list(run))
        while run and level == 0:
            packed += bytes((0, min(run, 255)))
            run -= min(run, 255)
        packed += bytes([level]) * run
    return {"x": left * GRID, "y": top * GRID, "wide": wide, "high": high, "levels": base64.b64encode(packed).decode()}


def killjoy_views(map_name, matches, data, full_buys=None, names=None, share=0):
    """`names` picks the players to list. `share` is the part of all rounds a spot needs to be marked, on top of the usual 5."""
    room_at = partial(area_on, map_name)
    by_game = {m["game"]: i for i, m in enumerate(matches)}
    casts, rounds, hits = data
    if full_buys is not None:
        rounds = {k: v for k, v in rounds.items() if k in full_buys}
        casts = [c for c in casts if (c["game_id"], c["round"]) in full_buys]
        hits = {k: v for k, v in hits.items() if k in full_buys}
    floor = open_floor(map_name, ledges=False)  # a ledge is no wall, so it must not cut the heat

    def killjoy_group(ability, player, landed=False):
        kept = {k for k, (name, _) in rounds.items() if player in (EVERYONE, name)}
        rows = [c for c in casts if (c["game_id"], c["round"]) in kept]
        at = ("land_x", "land_y") if landed else ("x", "y")
        areas = {p: [(by_game[g], int(n)) for g, n in r] for p, r in rounds_at(rows, ability, room_at, at).items()}
        spots = rounds_at(rows, ability, lambda x, y: (x, y), at)
        shared = spots
        if share:  # thousands of spots take long to spread, so for the heat those of all pros are shared, 50 cm apart
            shared = {}
            for (x, y), r in spots.items():
                shared.setdefault((x // 50 * 50 + 25, y // 50 * 50 + 25), []).extend(r)
        wide = [LANDING_BLUR] if landed and ability == "nanoswarm" else []
        found = group(len(kept), areas) | ({"heat": picture(heat(shared, floor, *wide))} if shared else {})
        if landed and ability != "nanoswarm":
            found["usual"] = usual_spots(spots, room_at, max(5, share * len(kept)))
            for u in found["usual"]:
                x, y = u["at"]
                if (x // GRID, y // GRID) not in floor:  # rounding can put a spot by a wall inside it
                    col, row = min(floor, key=lambda c: math.dist(((c[0] + .5) * GRID, (c[1] + .5) * GRID), (x, y)))
                    u["at"] = [round((col + .5) * GRID), round((row + .5) * GRID)]
            for u in found["usual"] if ability == "turret" else []:
                u |= sight(map_name, *u["at"])
            known = {r for spot in spots.values() for r in spot}
            found["unknown"] = Counter(room_at(float(c["x"]), float(c["y"]))
                                       for r, (c,) in last_casts(rows, ability).items() if r not in known).most_common()
        if ability != "alarmbot":  # it does no damage, so the feed shows nothing of what it did
            for a in found["areas"]:
                a["hits"] = [[by_game[c["game_id"]], int(c["round"]), round(live), damage]
                             for c, live, damage, _ in effects(rows, hits, ability)
                             if at[0] in c and room_at(float(c[at[0]]), float(c[at[1]])) == a["name"]]
        return found

    names = names or sorted({name for name, _ in rounds.values()}, key=lambda n: -sum(n == v[0] for v in rounds.values()))
    views = {}
    for view, ability, landed in (("turret", "turret", False), ("placed", "turret", True), ("alarmbot", "alarmbot", False), ("alarmbotPlaced", "alarmbot", True),
                                  ("nanoswarm", "nanoswarm", False), ("landing", "nanoswarm", True)):
        views[view] = {p: {ANY_TIME: killjoy_group(ability, p, landed)} for p in [EVERYONE, *names]}

    turrets = last_casts(casts, "turret")
    alarmbots = last_casts(casts, "alarmbot")
    swarms = last_casts(casts, "nanoswarm")
    setups, by_round = {}, {}
    for key in rounds:
        placed = turrets.get(key, [])
        turret_room = room_at(float(placed[-1]["x"]), float(placed[-1]["y"])) if placed else None
        placed = alarmbots.get(key, [])
        alarmbot_room = room_at(float(placed[-1]["x"]), float(placed[-1]["y"])) if placed else None
        name = f"{turret_room + ' turret' if turret_room else 'No turret'}, {alarmbot_room + ' alarmbot' if alarmbot_room else 'no alarmbot'}"
        setup = setups.setdefault(name, {"turret": turret_room, "alarmbot": alarmbot_room,
                                         "rounds": set(), "swarms": {}})
        setup["rounds"].add(key)
        by_round[key] = name
    for key, placed in swarms.items():
        if key not in by_round:
            continue
        setup = setups[by_round[key]]
        for cast in placed:
            room = room_at(float(cast["land_x"]), float(cast["land_y"]))
            setup["swarms"].setdefault(room, set()).add(key)

    def round_refs(keys):
        return sorted((by_game[game], int(number)) for game, number in keys)

    def setup_group(player):
        kept = {key for key, (name, _) in rounds.items() if player in (EVERYONE, name)}
        selected = {name: setup["rounds"] & kept for name, setup in setups.items()}
        found = group(len(kept), {name: round_refs(keys) for name, keys in selected.items() if keys})
        for area in found["areas"]:
            setup = setups[area["name"]]
            swarm_areas = [(room, keys & kept) for room, keys in setup["swarms"].items()]
            area.update(turret=setup["turret"], alarmbot=setup["alarmbot"], swarms=[
                {"name": room, "rounds": round_refs(keys)}
                for room, keys in sorted(swarm_areas, key=lambda item: (-len(item[1]), item[0])) if keys])
        return found

    views["setup"] = {p: {ANY_TIME: setup_group(p)} for p in [EVERYONE, *names]}
    return views


def operator_views(map_name, matches, full_buys=None):
    by_series = {m["series"]: i for i, m in enumerate(matches)}
    assert len(by_series) == len(matches)  # a team plays a map once per series
    on_map = lambda kind: [r for r in load_operator(kind, "defender") if r["map"] == map_name
                           and (full_buys is None or (r["game_id"], r["round"]) in full_buys)]
    kills = [k for k in on_map("operator_kills") if k["after_round"] == "False"]

    def operator_group(rows):
        areas = {p: [(by_series[s], n) for s, _, n in r] for p, r in rounds_by(rows, spot).items()}
        # rounded to 50 cm, so the page holds no exact positions
        dots = Counter((round(float(r["x"]) / 50) * 50, round(float(r["y"]) / 50) * 50) for r in rows if r["x"])
        found = group(len({(r["game_id"], r["round"]) for r in rows}), areas) | {"dots": [[*p, n] for p, n in dots.items()]}
        for a in found["areas"] if rows and "victim_x" in rows[0] else []:  # each kill: from, to, the room the victim was in, cm moved
            a["shots"] = []
            for r in rows:
                if r["x"] and r["victim_x"] and spot(r) == a["name"]:
                    ends = [(float(r[f"{who}x"]), float(r[f"{who}y"])) for who in ("", "victim_")]
                    start, end, moved = clear_shot(map_name, *ends)
                    a["shots"].append([*start, *end, area_on(map_name, *ends[1]), moved])
        return found

    def players(rows):
        """The main holder comes first, so the page opens on them."""
        if not rows:
            return {}
        first, *rest = rounds_by(rows, lambda r: r["player"])
        return {p: [r for r in rows if p in (EVERYONE, r["player"])] for p in [first, EVERYONE, *rest]}

    views = {
        "start": {p: {ANY_TIME: operator_group(rows)} for p, rows in players(on_map("operators")).items()},
        "kills": {p: {ANY_TIME: operator_group(rows), **{b: operator_group([r for r in rows if bucket(r) == b]) for b in BUCKETS}}
                  for p, rows in players(kills).items()}}
    return {view: people for view, people in views.items() if people}


def pros(map_name):
    """Return every pro team's Killjoy findings on a map, in the same shape as FlyQuest Red's."""
    casts, facts, hits = load_pros(map_name)
    if not facts:
        return None
    # both teams can play Killjoy in one game, so a match here is one team's defence in it
    key = lambda k: (f"{k[0]} {facts[k]['team_id']}", k[1])
    casts = [c | {"game_id": key((c["game_id"], c["round"]))[0]} for c in casts]
    team = lambda name: re.sub(r" \(\d+\)$", "", name)  # the feed numbers teams that share a name
    first, games = {}, {}
    for g in rows("games.csv"):
        games[g["game_id"]] = g
        first[g["series_id"]] = min(first.get(g["series_id"], "9"), g["started_at"][:10])
    matches = {}
    for k, f in facts.items():
        g = games[k[0]]
        other = g["team2_name"] if f["team_id"] == g["team1_id"] else g["team1_name"]
        matches[key(k)[0]] = {"series": g["series_id"], "opponent": f"{team(f['team'])} v {team(other)}", "date": first[g["series_id"]],
                              "turretDamage": turret_damage(g)}
    matches = sorted(({"game": game} | m for game, m in matches.items()), key=lambda m: (m["date"], m["series"], m["game"]))
    # a player keeps their latest name and team
    latest = {f["player_id"]: f for _, f in sorted(facts.items(), key=lambda kf: first[games[kf[0][0]]["series_id"]])}
    names = Counter(f["player"] for f in latest.values())
    name = {i: f["player"] if names[f["player"]] == 1 else f"{f['player']} ({team(f['team'])})" for i, f in latest.items()}
    rounds = {key(k): (name[f["player_id"]], None) for k, f in facts.items()}
    data = casts, rounds, {key(k): h for k, h in hits.items()}
    full_buys = {key(k) for k, f in facts.items() if f["loadout"] >= FULL_BUY}
    listed = [n for n, count in Counter(n for n, _ in rounds.values()).most_common() if count >= PROS_LEAST]
    views = partial(killjoy_views, map_name, matches, data, names=listed, share=.02)
    return {"defence": len(rounds), "teams": len({f["team_id"] for f in facts.values()}), "players": len(latest),
            "of": {name[i]: team(f["team"]) for i, f in latest.items() if name[i] in listed},
            "matches": [{k: m[k] for k in SHOWN} for m in matches],
            "views": views(), "fullBuys": {"defence": len(full_buys), "views": views(full_buys)}}


def write_pros(map_name):
    """Write one map's file and return how many rounds it holds. A map without Killjoy gets none."""
    path = PATH.parent / "pros" / f"{map_name}.json"
    path.unlink(missing_ok=True)
    if not (found := pros(map_name)):
        return 0
    path.write_text(json.dumps(found, separators=(",", ":")), encoding="utf-8")
    return found["defence"]


def own(name, full_buys, full_buy_defence):
    """FlyQuest Red's side of one map. Every finding lives in ["views"][view][player][time] or ["fullBuys"]["views"][view][player][time]."""
    plan, matches = PLANS[name], match_list(name)
    killjoy = load_killjoy(name) if name in KILLJOY_MAPS else None
    views = lambda kept: (killjoy_views(name, matches, killjoy, kept) if killjoy else {}) | operator_views(name, matches, kept)
    return {
        "defence": sum(r["map"] == name for r in load_operator("rounds", "defender")),
        "fullBuys": {"defence": full_buy_defence[name], "views": views(full_buys)},
        "plan": {"outline": plan.OUTLINE, "sites": plan.SITES, "boxes": plan.BOXES, "walls": plan.WALLS,
                 "ledges": plan.LEDGES, "tunnels": getattr(plan, "TUNNELS", []), "barriers": plan.BARRIERS, "rooms": ROOMS[name], "labels": {n: p[0] for n, p in CALLOUTS[name].items()}},
        "checked": name == "haven",  # places compared with match video
        "matches": [{k: m[k] for k in SHOWN} for m in matches],
        "views": views(None)}


def build(pool, full_buys, full_buy_defence):
    """Both halves of every map at once: the pros' files are written, FlyQuest Red's findings are returned."""
    pro_rounds = {name: pool.submit(write_pros, name) for name in PLANS}
    found = {name: pool.submit(own, name, full_buys, full_buy_defence) for name in PLANS}
    # the pros' findings are in pros/<map>.json, so here is only how many rounds they have
    return {"team": "FlyQuest Red", "grid": GRID,
            "maps": {name: found[name].result() | {"pros": pro_rounds[name].result()} for name in PLANS}}


def check(data, full_buy_defence):
    assert {name: m["pros"] for name, m in data["maps"].items() if m["pros"]} == {
        "haven": 2309, "icebox": 2308, "pearl": 1483, "ascent": 1016, "lotus": 418, "fracture": 84, "split": 25, "abyss": 18, "bind": 12}
    def areas(found):
        return {a["name"]: len({tuple(r) for r in a["rounds"]}) for a in found["areas"]}
    haven, split = data["maps"]["haven"], data["maps"]["split"]
    assert (haven["defence"], split["defence"]) == (100, 90)
    # most checks read the finding for any time
    views = {v: {p: times[ANY_TIME] for p, times in people.items()} for v, people in haven["views"].items()}
    assert [views["turret"][p]["total"] for p in (EVERYONE, "Jazzyk1ns", "melya")] == [100, 88, 12]
    turret, alarmbot, nanoswarm = (areas(views[v][EVERYONE]) for v in KEEP)
    assert (turret["C Garage"], turret["C Site"], alarmbot["B Site"]) == (59, 29, 76)
    assert (nanoswarm["B Site"], nanoswarm["C Site"]) == (52, 39)
    hurt = lambda view: {tuple(h[:2]) for a in views[view][EVERYONE]["areas"] for h in a["hits"]}
    assert (len(hurt("turret")), len(hurt("nanoswarm"))) == (10, 11) and hurt("landing") == hurt("nanoswarm")
    placed = views["placed"][EVERYONE]
    assert not placed["unknown"] and areas(placed) == {"C Garage": 59, "C Site": 29, "B Site": 11, "A Site": 1}
    bot = views["alarmbotPlaced"][EVERYONE]
    assert not bot["unknown"] and bot["total"] == 100 and areas(bot)["B Site"] == 76
    assert "C Garage" in {u["room"] for u in placed["usual"]}  # seen on the VOD of 2934574 map 5, round 2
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
    assert sum(n for *_, n in views["start"]["edith"]["dots"]) == 34
    held, kills = (split["views"][v]["edith"][ANY_TIME] for v in ("start", "kills"))
    assert held["total"] == 29 and areas(held)["A Ramps"] == 6
    assert sum(len(a["rounds"]) for a in kills["areas"]) == 22
    all_setups = views["setup"][EVERYONE]
    assert all_setups["total"] == 100
    all_setup_counts = areas(all_setups)
    assert (all_setup_counts["C Garage turret, B Site alarmbot"],
            all_setup_counts["C Site turret, B Site alarmbot"],
            all_setup_counts["C Garage turret, no alarmbot"]) == (53, 23, 5)
    assert sum(n for name, n in areas(all_setups).items() if name.endswith(", no alarmbot")) == 9
    all_by_name = {a["name"]: a for a in all_setups["areas"]}
    assert {s["name"]: len({tuple(r) for r in s["rounds"]}) for s in all_by_name["C Garage turret, B Site alarmbot"]["swarms"]} == {
        "B Site": 40, "C Site": 25, "C Garage": 5, "A Long": 1, "C Cubby": 1, "C Long": 1, "Mid Doors": 1}
    assert {s["name"]: len({tuple(r) for r in s["rounds"]}) for s in all_by_name["C Site turret, B Site alarmbot"]["swarms"]} == {
        "C Site": 13, "B Site": 8, "C Garage": 4, "C Long": 1}
    assert {s["name"]: len({tuple(r) for r in s["rounds"]}) for s in all_by_name["C Garage turret, no alarmbot"]["swarms"]} == {"C Site": 2}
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
            full_setup_counts["C Garage turret, no alarmbot"]) == (44, 17, 2)
    assert sum(n for name, n in areas(full_setups).items() if name.endswith(", no alarmbot")) == 3
    full_by_name = {a["name"]: a for a in full_setups["areas"]}
    assert {s["name"]: len({tuple(r) for r in s["rounds"]}) for s in full_by_name["C Garage turret, B Site alarmbot"]["swarms"]} == {
        "B Site": 35, "C Site": 21, "C Garage": 5, "C Cubby": 1, "C Long": 1, "Mid Doors": 1}
    assert {s["name"]: len({tuple(r) for r in s["rounds"]}) for s in full_by_name["C Site turret, B Site alarmbot"]["swarms"]} == {
        "C Site": 12, "B Site": 5, "C Garage": 3, "C Long": 1}
    assert {s["name"]: len({tuple(r) for r in s["rounds"]}) for s in full_by_name["C Garage turret, no alarmbot"]["swarms"]} == {"C Site": 2}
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
    assert sum(full_buy_defence.values()) == 278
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


if __name__ == "__main__":
    full_buys, full_buy_defence = load_full_buys()
    (PATH.parent / "pros").mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(6) as pool:
        data = build(pool, full_buys, full_buy_defence)
    check(data, full_buy_defence)
    PATH.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    print("wrote", PATH)
