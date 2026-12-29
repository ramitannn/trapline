"""Write web/public/data/scouting.json: every finding the website shows, with the rounds behind it.

Needs `python analysis/parse_match.py all` first. The file holds round lists, so git ignores it, and the website
must sit behind a password when hosted.
"""
import base64
import csv
import json
import pathlib
from collections import Counter
from functools import partial

from callouts import CALLOUTS, PLANS, ROOMS, area as area_on
from facing import facing, places, view as turret_view
from heatmap import GRID, KEEP, LANDING_BLUR, effects, heat, last_casts, load as load_killjoy, open_floor, rounds_at, usual_spots
from operator_profile import BUCKETS, bucket, load as load_operator, rounds_by, spot
from parse_match import FLYQUEST_RED, OUT
from pick import maps

EVERYONE, ANY_TIME = "Everyone", "Any time"
FULL_BUY = 20_000  # team gear value at barrier drop
KILLJOY_MAPS = ("haven", "ascent")  # FlyQuest Red ran no Killjoy on Split
PATH = pathlib.Path("web/public/data/scouting.json")


def match_list(map_name):
    """Return the matches on one map, oldest first, dated by the first map of each series."""
    found = []
    for g in maps:
        if g["map"] == map_name:
            found.append({
                "series": g["series_id"], "game": g["game_id"],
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


def picture(cells):
    """Pack heat into one byte per cell, 255 at the hottest. The power keeps lesser spots visible but faint."""
    # one cell of padding takes its neighbour's heat, so the colour runs right up to the walls
    padded = {(c + i, r + j): 0 for c, r in cells for i in (-1, 0, 1) for j in (-1, 0, 1)}
    for c, r in padded:
        padded[c, r] = cells.get((c, r)) or max(cells.get((c + i, r + j), 0) for i in (-1, 0, 1) for j in (-1, 0, 1))
    left, top = min(c for c, _ in padded), min(r for _, r in padded)
    wide, high = max(c for c, _ in padded) - left + 1, max(r for _, r in padded) - top + 1
    peak = max(padded.values())
    levels = bytes(round(255 * (padded.get((left + c, top + r), 0) / peak) ** .6) for r in range(high) for c in range(wide))
    return {"x": left * GRID, "y": top * GRID, "wide": wide, "high": high, "levels": base64.b64encode(levels).decode()}


def killjoy_views(map_name, matches, data, full_buys=None):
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
        wide = [LANDING_BLUR] if landed and ability == "nanoswarm" else []
        found = group(len(kept), areas) | {"heat": picture(heat(spots, floor, *wide))}
        if landed and ability != "nanoswarm":
            found["usual"] = usual_spots(spots, room_at)
            for u in found["usual"] if ability == "turret" else []:
                u["view"] = turret_view(map_name, u["at"], facing(map_name, u["at"]))
                u["sees"] = places(map_name, u["view"])
            known = {r for spot in spots.values() for r in spot}
            found["unknown"] = Counter(room_at(float(c["x"]), float(c["y"]))
                                       for r, (c,) in last_casts(rows, ability).items() if r not in known).most_common()
        if ability != "alarmbot":  # it does no damage, so the feed shows nothing of what it did
            for a in found["areas"]:
                a["hits"] = [[by_game[c["game_id"]], int(c["round"]), round(live), damage]
                             for c, live, damage, _ in effects(rows, hits, ability)
                             if at[0] in c and room_at(float(c[at[0]]), float(c[at[1]])) == a["name"]]
        return found

    names = sorted({name for name, _ in rounds.values()}, key=lambda n: -sum(n == v[0] for v in rounds.values()))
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
        assert placed, f"Killjoy round {key} has no buy-phase turret"
        turret_room = room_at(float(placed[-1]["x"]), float(placed[-1]["y"]))
        placed = alarmbots.get(key, [])
        alarmbot_room = room_at(float(placed[-1]["x"]), float(placed[-1]["y"])) if placed else None
        name = f"{turret_room} turret, {alarmbot_room + ' alarmbot' if alarmbot_room else 'no alarmbot'}"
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
        return group(len({(r["game_id"], r["round"]) for r in rows}), areas) | {"dots": [[*p, n] for p, n in dots.items()]}

    def players(rows):
        """The main holder comes first, so the page opens on them."""
        first, *rest = rounds_by(rows, lambda r: r["player"])
        return {p: [r for r in rows if p in (EVERYONE, r["player"])] for p in [first, EVERYONE, *rest]}

    return {
        "start": {p: {ANY_TIME: operator_group(rows)} for p, rows in players(on_map("operators")).items()},
        "kills": {p: {ANY_TIME: operator_group(rows), **{b: operator_group([r for r in rows if bucket(r) == b]) for b in BUCKETS}}
                  for p, rows in players(kills).items()}}


def build(full_buys, full_buy_defence):
    """Every finding lives in maps[map]["views"][view][player][time] or maps[map]["fullBuys"]["views"][view][player][time]."""
    killjoy = {name: load_killjoy(name) for name in KILLJOY_MAPS}
    found = {}
    for name, plan in PLANS.items():
        matches = match_list(name)
        found[name] = {
            "defence": sum(r["map"] == name for r in load_operator("rounds", "defender")),
            "fullBuys": {
                "defence": full_buy_defence[name],
                "views": (killjoy_views(name, matches, killjoy[name], full_buys) if name in KILLJOY_MAPS else {})
                         | operator_views(name, matches, full_buys)},
            "plan": {"outline": plan.OUTLINE, "sites": plan.SITES, "boxes": plan.BOXES, "walls": plan.WALLS,
                     "ledges": plan.LEDGES, "barriers": plan.BARRIERS, "rooms": ROOMS[name], "labels": {n: p[0] for n, p in CALLOUTS[name].items()}},
            "checked": name == "haven",  # places compared with match video
            "matches": [{k: m[k] for k in ("series", "opponent", "date")} for m in matches],
            "views": (killjoy_views(name, matches, killjoy[name]) if name in KILLJOY_MAPS else {}) | operator_views(name, matches)}
    return {"team": "FlyQuest Red", "grid": GRID, "maps": found}


def check(data, full_buy_defence):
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
    data = build(full_buys, full_buy_defence)
    check(data, full_buy_defence)
    PATH.parent.mkdir(parents=True, exist_ok=True)
    PATH.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    print("wrote", PATH)
