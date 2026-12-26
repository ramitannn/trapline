"""Write web/public/data/scouting.json: every finding the website shows, with the rounds behind it.

Needs `python analysis/parse_match.py all` first. The file holds round lists, so git ignores it, and the website
must sit behind a password when hosted.
"""
import base64
import json
import pathlib
from collections import Counter

import haven_outline
import split_outline
from callouts import CALLOUTS, ROOMS
from heatmap import GRID, KEEP, LANDING_BLUR, effects, haven_area, heat, last_casts, load as load_killjoy, open_floor, rounds_at, usual_spots
from operator_profile import BUCKETS, bucket, load as load_operator, rounds_by, spot
from pick import maps

EVERYONE, ANY_TIME = "Everyone", "Any time"
PLANS = {"haven": haven_outline, "split": split_outline}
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


def group(total, areas):
    """One finding. Every round is [match index, round number]."""
    return {"total": total, "areas": [{"name": name, "rounds": sorted(r)}
                                      for name, r in sorted(areas.items(), key=lambda a: (-len(set(a[1])), a[0]))]}


def picture(cells):
    """Pack heat into one byte per cell, 255 at the hottest. The square root keeps lesser spots visible."""
    # one cell of padding takes its neighbour's heat, so the colour runs right up to the walls
    padded = {(c + i, r + j): 0 for c, r in cells for i in (-1, 0, 1) for j in (-1, 0, 1)}
    for c, r in padded:
        padded[c, r] = cells.get((c, r)) or max(cells.get((c + i, r + j), 0) for i in (-1, 0, 1) for j in (-1, 0, 1))
    left, top = min(c for c, _ in padded), min(r for _, r in padded)
    wide, high = max(c for c, _ in padded) - left + 1, max(r for _, r in padded) - top + 1
    peak = max(padded.values())
    levels = bytes(round(255 * (padded.get((left + c, top + r), 0) / peak) ** .5) for r in range(high) for c in range(wide))
    return {"x": left * GRID, "y": top * GRID, "wide": wide, "high": high, "levels": base64.b64encode(levels).decode()}


def killjoy_views(matches):
    """Haven only: FlyQuest Red ran no Killjoy on Split."""
    by_game = {m["game"]: i for i, m in enumerate(matches)}
    casts, rounds, hits = load_killjoy()
    floor = open_floor()

    def killjoy_group(ability, player, landed=False):
        kept = {k for k, (name, _) in rounds.items() if player in (EVERYONE, name)}
        rows = [c for c in casts if (c["game_id"], c["round"]) in kept]
        at = ("land_x", "land_y") if landed else ("x", "y")
        areas = {p: [(by_game[g], int(n)) for g, n in r] for p, r in rounds_at(rows, ability, haven_area, at).items()}
        spots = rounds_at(rows, ability, lambda x, y: (x, y), at)
        wide = [LANDING_BLUR] if landed and ability == "nanoswarm" else []
        found = group(len(kept), areas) | {"heat": picture(heat(spots, floor, *wide))}
        if landed and ability == "turret":
            found["usual"] = usual_spots(spots)
            known = {r for spot in spots.values() for r in spot}
            found["unknown"] = Counter(haven_area(float(c["x"]), float(c["y"]))
                                       for r, (c,) in last_casts(rows, ability).items() if r not in known).most_common()
        if ability != "alarmbot":  # it does no damage, so the feed shows nothing of what it did
            for a in found["areas"]:
                a["hits"] = [[by_game[c["game_id"]], int(c["round"]), round(live), damage]
                             for c, live, damage, _ in effects(rows, hits, ability)
                             if at[0] in c and haven_area(float(c[at[0]]), float(c[at[1]])) == a["name"]]
        return found

    names = sorted({name for name, _ in rounds.values()}, key=lambda n: -sum(n == v[0] for v in rounds.values()))
    views = {}
    for view, ability, landed in (("turret", "turret", False), ("placed", "turret", True), ("alarmbot", "alarmbot", False),
                                  ("nanoswarm", "nanoswarm", False), ("landing", "nanoswarm", True)):
        views[view] = {p: {ANY_TIME: killjoy_group(ability, p, landed)} for p in [EVERYONE, *names]}
    return views


def operator_views(map_name, matches):
    by_series = {m["series"]: i for i, m in enumerate(matches)}
    assert len(by_series) == len(matches)  # a team plays a map once per series
    on_map = lambda kind: [r for r in load_operator(kind, "defender") if r["map"] == map_name]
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


def build():
    """Every finding has the same address: maps[map]["views"][view][player][time]."""
    found = {}
    for name, plan in PLANS.items():
        matches = match_list(name)
        found[name] = {
            "defence": sum(r["map"] == name for r in load_operator("rounds", "defender")),
            "plan": {"outline": plan.OUTLINE, "sites": plan.SITES, "boxes": plan.BOXES, "walls": plan.WALLS,
                     "ledges": getattr(plan, "LEDGES", []), "barriers": plan.BARRIERS, "rooms": ROOMS[name], "labels": {n: p[0] for n, p in CALLOUTS[name].items()}},
            "checked": name == "haven",  # places compared with match video
            "matches": [{k: m[k] for k in ("series", "opponent", "date")} for m in matches],
            "views": (killjoy_views(matches) if name == "haven" else {}) | operator_views(name, matches)}
    return {"team": "FlyQuest Red", "grid": GRID, "maps": found}


def check(data):
    def areas(found):
        return {a["name"]: len({tuple(r) for r in a["rounds"]}) for a in found["areas"]}
    haven, split = data["maps"]["haven"], data["maps"]["split"]
    assert (haven["defence"], split["defence"]) == (100, 90)
    # most checks read the finding for any time
    views = {v: {p: times[ANY_TIME] for p, times in people.items()} for v, people in haven["views"].items()}
    assert [views["turret"][p]["total"] for p in (EVERYONE, "Jazzyk1ns", "melya")] == [100, 88, 12]
    turret, alarmbot, nanoswarm = (areas(views[v][EVERYONE]) for v in KEEP)
    assert (turret["C Garage"], turret["C Site"], alarmbot["B Site"]) == (59, 29, 76)
    assert (nanoswarm["B Site"], nanoswarm["C Site"]) == (52, 38)
    hurt = lambda view: {tuple(h[:2]) for a in views[view][EVERYONE]["areas"] for h in a["hits"]}
    assert (len(hurt("turret")), len(hurt("nanoswarm"))) == (10, 11) and hurt("landing") == hurt("nanoswarm")
    placed = views["placed"][EVERYONE]
    assert not placed["unknown"] and areas(placed) == {"C Garage": 59, "C Site": 29, "B Site": 11, "A Site": 1}
    assert "C Garage" in {u["room"] for u in placed["usual"]}  # seen on the VOD of 2934574 map 5, round 2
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


if __name__ == "__main__":
    data = build()
    check(data)
    PATH.parent.mkdir(parents=True, exist_ok=True)
    PATH.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    print("wrote", PATH)
