"""Write out/index.html: FlyQuest Red's Killjoy setup and Operator use on Haven defence, with the rounds behind it.

Needs `python parse_match.py all` first. The page holds round lists, so host it behind a password.
"""
import base64
import json
import pathlib
from collections import Counter

from callouts import CALLOUTS, ROOMS
from haven_outline import BARRIERS, BOXES, OUTLINE, SITES, WALLS
from heatmap import GRID, KEEP, LANDING_BLUR, effects, haven_area, heat, last_casts, load as load_killjoy, open_floor, rounds_at, usual_spots
from operator_profile import BUCKETS, bucket, load as load_operator, rounds_by, spot
from parse_match import OUT
from pick import maps

EVERYONE = "Everyone"


def match_list():
    """Return the Haven matches, oldest first, dated by the first map of each series."""
    found = []
    for g in maps:
        if g["map"] == "haven":
            found.append({
                "series": g["series_id"], "game": g["game_id"],
                "opponent": g["team2_name"] if g["team1_name"] == "FlyQuest Red" else g["team1_name"],
                "date": min(m["started_at"] for m in maps if m["series_id"] == g["series_id"])[:10]})
    return sorted(found, key=lambda m: m["date"])


def group(total, areas):
    """One view for one player. Every round is [match index, round number]."""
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


def build():
    matches = match_list()
    by_game = {m["game"]: i for i, m in enumerate(matches)}
    by_series = {m["series"]: i for i, m in enumerate(matches)}
    casts, rounds, hits = load_killjoy()
    views = {}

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
    for ability in KEEP:
        views[ability] = {p: killjoy_group(ability, p) for p in [EVERYONE, *names]}
    views["placed"] = {p: killjoy_group("turret", p, landed=True) for p in [EVERYONE, *names]}
    views["landing"] = {p: killjoy_group("nanoswarm", p, landed=True) for p in [EVERYONE, *names]}

    haven = lambda kind: [r for r in load_operator(kind, "defender") if r["map"] == "haven"]
    held = haven("operators")
    kills = [k for k in haven("operator_kills") if k["after_round"] == "False"]

    def operator_group(rows):
        areas = {p: [(by_series[s], n) for s, _, n in r] for p, r in rounds_by(rows, spot).items()}
        # rounded to 50 cm, so the page holds no exact positions
        dots = Counter((round(float(r["x"]) / 50) * 50, round(float(r["y"]) / 50) * 50) for r in rows if r["x"])
        return group(len({(r["game_id"], r["round"]) for r in rows}), areas) | {"dots": [[*p, n] for p, n in dots.items()]}

    def players(rows):
        """The main holder comes first, so the page opens on them."""
        first, *rest = rounds_by(rows, lambda r: r["player"])
        return {p: [r for r in rows if p in (EVERYONE, r["player"])] for p in [first, EVERYONE, *rest]}

    views["start"] = {p: operator_group(rows) for p, rows in players(held).items()}
    views["kills"] = {p: {"times": {"Any time": operator_group(rows), **{
        b: operator_group([r for r in rows if bucket(r) == b]) for b in BUCKETS}}} for p, rows in players(kills).items()}
    return {"defence": len(haven("rounds")), "outline": OUTLINE, "sites": SITES,
            "boxes": BOXES, "walls": WALLS, "barriers": BARRIERS, "rooms": ROOMS["haven"], "grid": GRID,
            "labels": [{"name": n, "x": p[0][0], "y": p[0][1]} for n, p in CALLOUTS["haven"].items()],
            "matches": [{k: m[k] for k in ("series", "opponent", "date")} for m in matches], "views": views}


def check(data):
    def areas(found):
        return {a["name"]: len({tuple(r) for r in a["rounds"]}) for a in found["areas"]}
    views = data["views"]
    assert data["defence"] == 100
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
    times = views["kills"]["edith"]["times"]
    kill_count = {t: sum(len(a["rounds"]) for a in g["areas"]) for t, g in times.items()}
    assert (kill_count["Any time"], times["Any time"]["total"]) == (18, 15)
    assert sum(kill_count[b] for b in BUCKETS) == 18
    for view in ("turret", "start"):  # one spot per player per round, so the places add up to the total
        for player, found in views[view].items():
            if player != EVERYONE or view == "turret":
                assert sum(areas(found).values()) == found["total"]
    assert sum(n for *_, n in views["start"]["edith"]["dots"]) == 34


if __name__ == "__main__":
    data = build()
    check(data)
    template = pathlib.Path(__file__).with_name("page.html").read_text(encoding="utf-8")
    path = OUT / "index.html"
    # "<" is escaped so no name in the data can close the script tag
    path.write_text(template.replace("__DATA__", json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")), encoding="utf-8")
    print("wrote", path)
