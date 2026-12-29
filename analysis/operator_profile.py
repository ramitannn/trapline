"""Print who holds FlyQuest Red's Operator, when it kills and from where. Add --rounds to list the rounds behind it.

Needs `python analysis/parse_match.py all` first. Positions are known only when a player acts, so quiet holds are not seen.
"""
import csv, sys

from callouts import CALLOUTS, area, turned
from parse_match import FLYQUEST_RED, OUT

BUCKETS = ["0-20s", "20-40s", "40-60s", "60s+"]
SIDES = {"defender": "Defence", "attacker": "Attack"}


def load(kind, side):
    """Return FlyQuest Red's rows of one kind of CSV, for one side."""
    rows = []
    for path in sorted(OUT.glob(f"{kind}_[0-9]*.csv")):
        with open(path, newline="", encoding="utf-8") as f:
            rows += [turned(r["map"], r, ("x", "y"), ("victim_x", "victim_y")) for r in csv.DictReader(f) if (r["team_id"], r["side"]) == (FLYQUEST_RED, side)]
    return rows


def bucket(row):
    return BUCKETS[min(int(float(row["seconds"]) // 20), 3)]


def spot(row):
    return area(row["map"], float(row["x"]), float(row["y"])) if row["x"] else "Unknown"


def rounds_by(rows, label):
    """Return {label: [(series, map, round), ...]}, most first. A round repeats if it has several rows."""
    groups = {}
    for r in rows:
        groups.setdefault(label(r), []).append((r["series"], r["map"], int(r["round"])))
    return dict(sorted(groups.items(), key=lambda g: -len(g[1])))


def profile(side):
    """Return every finding as the rounds behind it. Kills made after the round was won are left out."""
    held = load("operators", side)
    kills = [k for k in load("operator_kills", side) if k["after_round"] == "False"]

    def per_player(rows, label):
        return {p: rounds_by([r for r in rows if r["player"] == p], label) for p in rounds_by(rows, lambda r: r["player"])}

    return {
        "rounds": rounds_by(load("rounds", side), lambda r: "all")["all"],
        "holders": rounds_by(held, lambda r: r["player"]),
        "kills": {"Team": rounds_by(kills, bucket), **per_player(kills, bucket)},
        "spots": {m: {"at barrier drop": per_player([r for r in held if r["map"] == m], spot),
                      "at kills": per_player([r for r in kills if r["map"] == m], spot)} for m in CALLOUTS}}


def show(found, list_rounds):
    def evidence(rounds):
        if list_rounds:
            print("       ", ", ".join(f"{s} {m} {n}" for s, m, n in sorted(set(rounds))))

    def weak(rounds):
        return " (weak)" if len(rounds) < 10 else ""

    total = len(found["rounds"])
    print(f"  Team starts with an Operator in {len({r for g in found['holders'].values() for r in g})} of {total} rounds")
    for player, rounds in found["holders"].items():
        print(f"    {player}: {len(rounds)} of {total} rounds")
        evidence(rounds)
    print("  Operator kills by time after barrier drop")
    for player, times in found["kills"].items():
        everything = [r for g in times.values() for r in g]
        print(f"    {player}: {len(everything)} kills in {len(set(everything))} rounds{weak(set(everything))}")
        for name in BUCKETS:
            rounds = times.get(name, [])
            print(f"      {name}: {len(rounds)} kills in {len(set(rounds))} rounds{weak(set(rounds))}")
            evidence(rounds)
    for map_name, moments in found["spots"].items():
        for moment, players in moments.items():
            print(f"  {map_name.capitalize()}, spots {moment}")
            for player, places in players.items():
                seen = {r for g in places.values() for r in g}
                print(f"    {player}, {len(seen)} rounds{weak(seen)}")
                for place, rounds in places.items():
                    kills = f", {len(rounds)} kills" if moment == "at kills" else ""
                    print(f"      {place}: {len(set(rounds))} rounds{kills}{weak(set(rounds))}")
                    evidence(rounds)


def check():
    assert [bucket({"seconds": s}) for s in ("0", "19.999", "20", "59.9", "60", "140")] == [
        "0-20s", "0-20s", "20-40s", "40-60s", "60s+", "60s+"]
    twice = [{"series": "1", "map": "haven", "round": "3"}] * 2
    assert len(rounds_by(twice, lambda r: "x")["x"]) == 2 and len(set(rounds_by(twice, lambda r: "x")["x"])) == 1


if __name__ == "__main__":
    check()
    for side, name in SIDES.items():
        print(f"FlyQuest Red, {name} (weak = under 10 rounds)")
        show(profile(side), "--rounds" in sys.argv)
