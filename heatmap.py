"""Draw FlyQuest Red's Killjoy setup on Haven defence: rounds per spot, never single casts.

Needs `python parse_match.py all` first.
"""
import csv
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import partial

from callouts import CALLOUTS, area
from haven_outline import OUTLINE, SITES
from parse_match import FLYQUEST_RED, OUT, read_rounds
from pick import maps

haven_area = partial(area, "haven")
CELL = 500  # 5 m, in cm
KEEP = {"turret": 1, "alarmbot": 1, "nanoswarm": 2}  # how many can be out at once
LABELS = {"A Site": -26, "B Site": -26, "C Site": -26, "C Garage": 34, "Mid Courtyard": 32,
          "Defender Spawn": 4, "Attacker Spawn": 4}  # shown on the chart, with a nudge in px to clear the squares
PANEL, TOP, SCALE = 400, 130, 0.031  # px, px, px per cm
MIN_X, MIN_Y = -4800, -13900


def cell(x, y):
    return round(x / CELL), round(y / CELL)


def rounds_per_place(casts, ability, place):
    """Count rounds per place, using the last placements of each buy phase."""
    by_round = {}
    for c in sorted(casts, key=lambda c: c["occurred_at"]):
        if c["ability"] == ability and float(c["seconds"]) < 0 and c["x"]:
            by_round.setdefault((c["game_id"], c["round"]), []).append(place(float(c["x"]), float(c["y"])))
    return Counter(p for spots in by_round.values() for p in set(spots[-KEEP[ability]:]))


def load():
    """Return FlyQuest Red's Killjoy defence casts on Haven, and the rounds those cover."""
    casts, rounds = [], {}
    haven = [g for g in maps if g["map"] == "haven"]
    with ProcessPoolExecutor(4) as pool:
        parsed = list(pool.map(read_rounds, [g["series_id"] for g in haven]))
    for g, games in zip(haven, parsed):
        with open(OUT / f"casts_{g['series_id']}.csv", newline="", encoding="utf-8") as f:
            casts += [c for c in csv.DictReader(f) if c["game_id"] == g["game_id"] and c["x"]]
        for r in games[g["game_id"]]:
            for p in r["players"].values():
                if not r["void"] and (p["team_id"], p["side"], p["agent"]) == (FLYQUEST_RED, "defender", "killjoy"):
                    rounds[g["game_id"], str(r["number"])] = (p["player"], g["session_valid"])
    killjoy = [c for c in casts if (c["team_id"], c["agent"]) == (FLYQUEST_RED, "killjoy")
               and (c["game_id"], c["round"]) in rounds and c["after_round"] == "False"]
    return killjoy, rounds


def svg(killjoy, rounds):
    total, games = len(rounds), len({g for g, _ in rounds})
    size = CELL * SCALE
    # Haven seen from above with defenders at the top: feed x runs right, y runs down.
    px = lambda x: (x - MIN_X) * SCALE
    py = lambda y: TOP + (y - MIN_Y) * SCALE
    walls = " ".join("M" + " ".join(f"{px(x):.1f},{py(y):.1f}" for x, y in loop) + "Z" for loop in OUTLINE)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {PANEL * 3} 660" font-family="Segoe UI, Arial, sans-serif" fill="#1b2430">',
           '<rect width="100%" height="100%" fill="#fff"/>',
           '<text x="20" y="38" font-size="24" font-weight="600">FlyQuest Red: Killjoy setup on Haven, defence</text>',
           f'<text x="20" y="64" font-size="15">Buy phase, {total} defence rounds on {games} maps in 2026. '
           'Numbers are rounds. Darker means more often.</text>']
    for i, ability in enumerate(KEEP):
        cells = rounds_per_place(killjoy, ability, cell)
        areas = rounds_per_place(killjoy, ability, haven_area)
        out.append(f'<g transform="translate({i * PANEL} 0)">'
                   f'<text x="20" y="104" font-size="19" font-weight="600">{ability.capitalize()}</text>')
        out.append(f'<path d="{walls}" fill="#e6e9ed" fill-rule="evenodd" stroke="#8a94a3" stroke-linejoin="round"/>')
        for x0, y0, x1, y1 in SITES:
            out.append(f'<rect x="{px(x0):.1f}" y="{py(y0):.1f}" width="{(x1 - x0) * SCALE:.1f}" '
                       f'height="{(y1 - y0) * SCALE:.1f}" fill="#c9cfd8"/>')
        for (x, y), n in cells.items():
            left, top = px(x * CELL) - size / 2, py(y * CELL) - size / 2
            out.append(f'<rect x="{left:.1f}" y="{top:.1f}" width="{size:.1f}" height="{size:.1f}" '
                       f'fill="#b3261e" fill-opacity="{0.15 + 0.85 * n / max(cells.values()):.2f}"/>')
            if n >= 5:
                ink = "#fff" if n > max(cells.values()) / 2 else "#1b2430"
                out.append(f'<text x="{left + size / 2:.1f}" y="{top + size / 2 + 4:.1f}" font-size="11" '
                           f'text-anchor="middle" fill="{ink}">{n}</text>')
        for name, nudge in LABELS.items():
            x, y = CALLOUTS["haven"][name][0]
            out.append(f'<text x="{px(x):.1f}" y="{py(y) + nudge:.1f}" font-size="13" '
                       f'text-anchor="middle" font-weight="600" stroke="#fff" stroke-width="3" paint-order="stroke">{name}</text>')
        for j, (name, n) in enumerate(areas.most_common(3)):
            out.append(f'<text x="20" y="{536 + j * 21}" font-size="15">{name}: {n} of {total} rounds ({n / total:.0%})</text>')
        out.append("</g>")
    out += ['<text x="20" y="622" font-size="13">Spots show where the player stood, not where the ability landed. '
            'If a gadget was moved, only its last spot counts. A round can count in two areas for nanoswarms.</text>',
            '<text x="20" y="642" font-size="13">Defenders start at the top. Simplified floor plan; darker grey is a plant site. '
            'Each spot takes the name of the nearest callout, so edges are approximate.</text>', "</svg>"]
    return "\n".join(out)


def check():
    def c(rnd, at, x, ability="turret", seconds=-5):
        return {"game_id": "g", "round": rnd, "occurred_at": at, "x": x, "y": 0, "ability": ability, "seconds": seconds}
    casts = [c("1", "a", 0), c("1", "b", 5000), c("2", "a", 5000), c("2", "c", 0, seconds=3)]
    assert rounds_per_place(casts, "turret", cell) == {(10, 0): 2}  # last placement wins, live casts ignored
    swarms = [c("1", t, x, "nanoswarm") for t, x in (("a", 0), ("b", 5000), ("c", 5000))]
    assert rounds_per_place(swarms, "nanoswarm", cell) == {(10, 0): 1}  # a round counts once per place


if __name__ == "__main__":
    check()
    killjoy, rounds = load()
    path = OUT / "heatmap_haven_killjoy_defence.svg"
    path.write_text(svg(killjoy, rounds), encoding="utf-8")
    print("wrote", path)
    groups = {"all": rounds, "valid only": {k: v for k, v in rounds.items() if v[1] == "True"}}
    groups |= {name: {k: v for k, v in rounds.items() if v[0] == name} for name in sorted({v[0] for v in rounds.values()})}
    for label, group in groups.items():
        print(f"{label}: {len(group)} defence rounds, {len({g for g, _ in group})} maps")
        casts = [c for c in killjoy if (c["game_id"], c["round"]) in group]
        for ability in KEEP:
            print("  ", ability, dict(rounds_per_place(casts, ability, haven_area).most_common()))
