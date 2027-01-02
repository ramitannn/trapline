"""Parse one series, or `all`, into casts, operators, operator_kills and rounds CSVs in out/.

Cast x/y/z is where the player stood, not where the ability landed.
"""
import csv, json, math, os, pathlib, sys
from collections import Counter
from compression import zstd
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime

DATA = pathlib.Path(os.environ.get("STL_DATA_DIR", "../stl-hackathon-2026-grid-starter"))
OUT = pathlib.Path("out")
DEFAULT_SERIES = "2934574"
FLYQUEST_RED = "52324"
# Split in series 2934546: the lobby was remade at half time. The feed cancels the first half, then restarts
# with a fake round 1, so its rounds 2 to 12 are really 13 to 23. Checked against vlr.gg/669914.
WEAPONS = ("operator", "odin", "marshal", "ares", "outlaw")  # the guns that hold an angle
GADGETS = {"turret", "nanoswarm", "trapwire", "razorvine", "snake-bite"}  # the gadgets that do damage, as the feed names them
# Chamber's ultimate. The feed gives its damage this name and its kills no weapon at all. Headhunter's damage gets the same name, but every
# Headhunter shot is also logged as an ability used: in 41 series, all 330 such hits by a Chamber without the ultimate had one within 0.1 seconds.
ULT_GUN = "tour-de-force"
REMADE_MAP = "047b135b-e4a5-471f-911b-ff5195017a2d"
# Two Bind games run on into the next map, with nearly everyone off Bind's floor from this round on. The supplement's README names both.
MERGED = {"57913a09-aff7-4a6f-a32a-875a4ca6944e": 23, "0337622c-fe72-4e25-89c9-e6eebba026fc": 19}


def envelopes(path):
    with zstd.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)


def read_rounds(series):
    """Return {game_id: [round, ...]} in time order. Rolled-back rounds stay in, marked void."""
    games, ult_hits, pistol_shots = {}, set(), {}
    for env in envelopes(DATA / "val" / f"events_{series}_grid.jsonl.zst"):
        at = datetime.fromisoformat(env["occurredAt"])
        for event in env["events"]:
            kind = event["type"]
            for g in (event.get("seriesState") or {}).get("games") or []:  # every event carries where everyone was, so follow the Operators
                now = games.get(g["id"], [{}])[-1]
                if now and kind != "game-started-round":
                    spend(now, points(g))
                if now.get("live") and not now["won"] and at > now["live"]:
                    holding = {p["player_id"] for p in now["operators"]}
                    for p in (p for t in g.get("teams", []) for p in t.get("players", []) if p["id"] in holding and p.get("position")):
                        now["tracks"].setdefault(p["id"], []).append((at, p["position"]["x"], p["position"]["y"]))
            if kind == "series-!started-game":
                games.pop(event["target"]["id"], None)
            elif kind == "game-started-round":
                game = next(g for g in event["seriesState"]["games"] if g["id"] == event["actor"]["id"])
                before = games.get(game["id"], [None])[-1]
                games.setdefault(game["id"], []).append(
                    {"id": event["target"]["id"], "start": at, "live": None, "won": None, "planted": None,
                     "void": False, "operators": [], "tracks": {}, "kills": [], "hits": [], "points": points(game), "ult_used": set()}
                    | snapshot(event, event["actor"]["id"], event["target"]["id"]))
                now = games[game["id"]][-1]["players"]
                if before:  # someone who lived shows it only now. A change of sides empties everyone's points, so it says nothing
                    spend(before, {i: n for i, n in points(game).items() if i in now and i in before["players"] and now[i]["side"] == before["players"][i]["side"]})
            elif kind == "game-!started-round":
                attempts = [r for r in games[event["actor"]["id"]] if r["id"] == event["target"]["id"]]
                attempts[-1]["void"] = True
            elif kind == "round-ended-freezetime":
                game_id = event["seriesStateDelta"]["games"][0]["id"]
                current = [r for r in games[game_id] if r["id"] == event["actor"]["id"]][-1]
                kept = {i: p["weapons"] for i, p in current["players"].items()}  # as the buy phase opened, so saved from the round before
                current |= {"live": at} | snapshot(event, game_id, current["id"])
                for i, p in current["players"].items():
                    p["saved"] = [w for w in p["weapons"] if w in kept.get(i, [])]
                current["operators"] = [p for p in current["players"].values() if p["operator"]]
            elif kind in ("team-won-round", "team-!won-round"):
                game_id = event["seriesStateDelta"]["games"][0]["id"]
                current = [r for r in games[game_id] if r["id"] == event["target"]["id"]][-1]
                current["won"] = at if kind == "team-won-round" else None
            elif kind == "player-completed-plantBomb":
                games[event["seriesStateDelta"]["games"][0]["id"]][-1]["planted"] = at
            elif kind == "player-used-ability" and event["target"]["id"] == "headhunter":
                pistol_shots.setdefault(event["actor"]["id"], []).append(at)
            elif kind == "player-damaged-player":
                sources = event["actor"]["stateDelta"].get("round", {}).get("damageDealtSources") or []
                if any(s["source"]["name"] == ULT_GUN for s in sources):
                    ult_hits.add((at, event["actor"]["id"], event["target"]["id"], games[event["seriesStateDelta"]["games"][0]["id"]][-1]["id"]))
                for name, damage in ((s["source"]["name"], s["damageAmount"]) for s in sources):
                    if name in GADGETS:
                        games[event["seriesStateDelta"]["games"][0]["id"]][-1]["hits"].append({
                            "at": at, "gadget": name, "damage": damage, "by": event["actor"]["id"],
                            "victim": event["target"]["id"], "to": event["target"]["state"]["game"].get("position") or {}})
            elif kind == "player-killed-player":
                killer, victim = event["actor"], event["target"]
                games[event["seriesStateDelta"]["games"][0]["id"]][-1]["kills"].append({
                    "at": at, "occurred_at": env["occurredAt"], "killer": killer["id"], "victim": victim["id"],
                    "operator": "operator" in (killer["stateDelta"].get("round", {}).get("weaponKills") or {}),
                    "weapon": next((w for w in WEAPONS if w in (killer["stateDelta"].get("round", {}).get("weaponKills") or {})), None),
                    "ult": not killer["stateDelta"].get("round", {}).get("weaponKills"),
                    "from": killer["state"]["game"].get("position") or {},
                    "to": victim["state"]["game"].get("position") or {}})
    ult_hits = {h for h in ult_hits if not any(abs((h[0] - at).total_seconds()) < .1 for at in pistol_shots.get(h[1], []))}
    for r in (r for rounds in games.values() for r in rounds):
        for k in r["kills"]:
            k["ult"] = k["ult"] and (k["at"], k["killer"], k["victim"], r["id"]) in ult_hits
        r["ult_used"] |= {by for at, by, _, round_id in ult_hits if round_id == r["id"] and r["live"] and r["live"] < at and not (r["won"] and at > r["won"])}
    for game, wrong in MERGED.items():
        for r in games.get(game, []):
            r["void"] = r["void"] or r["number"] >= wrong
    for r in games.get(REMADE_MAP, []):
        if r["number"] == 1:
            r["void"] = True
        elif not r["void"]:
            r["number"] += 11
    return games


def points(game):
    """Return {player_id: ultimate points} of the Chamber players in a full state."""
    return {p["id"]: p["ultimatePoints"] for t in game["teams"] for p in t["players"]
            if (p.get("character") or {}).get("id") == "chamber" and p.get("ultimatePoints") is not None}


def spend(r, now):
    """Points only fall when the ultimate is used, so note who used it in the round and keep the new points."""
    r["ult_used"] |= {i for i, n in now.items() if n < r["points"].get(i, 0)}
    r["points"] |= now


def snapshot(event, game_id, round_id):
    """Map, round number and players from a full state, with sides as of this round."""
    game = next(g for g in event["seriesState"]["games"] if g["id"] == game_id)
    segment = next(s for s in game["segments"] if s["id"] == round_id)
    sides = {t["id"]: t["side"] for t in segment["teams"]}
    players = {
        p["id"]: {
            "team_id": t["id"], "team": t["name"], "side": sides[t["id"]], "loadout": t["loadoutValue"],
            "player_id": p["id"], "player": p["name"], "agent": p["character"]["id"],
            "operator": any(i["id"] == "operator" for i in p["inventory"]["items"]),
            "weapons": [w for w in WEAPONS if any(i["id"] == w for i in p["inventory"]["items"])],
            "position": p.get("position") or {},
        }
        for t in game["teams"] for p in t["players"]}
    return {"map": game["map"]["name"], "number": segment["sequenceNumber"], "players": players}


def teleported(before, after):
    """More than 3 m at over 12 m/s, which no player can run: Chamber, Omen, Waylay or a respawn."""
    moved = math.dist(*[(f["position"]["x"], f["position"]["y"]) for f in (before, after)])
    return moved > 300 and moved > 1.2 * (after["offset_ms"] - before["offset_ms"])


def cast_frame(cast):
    frames = [f for f in (cast["frame_before"], cast["frame_after"]) if f]
    if cast["quality"] == "gap_exceeded":
        return min(frames, key=lambda f: abs(f["offset_ms"]))
    if len(frames) == 2 and teleported(*frames):
        return frames[0]  # halfway between the two would be inside a wall
    return cast["interpolated"] or {"position": {}, "view": {}}


def arrived(cast):
    """Return where a teleport ended, or {} if the cast moved nobody."""
    frames = [f for f in (cast["frame_before"], cast["frame_after"]) if f]
    return frames[1]["position"] if cast["quality"] == "ok" and len(frames) == 2 and teleported(*frames) else {}


def who(player):
    return {k: player[k] for k in ("team_id", "team", "side", "player_id", "player", "agent")}


def cast_rows(series, games, dropped):
    for cast in envelopes(DATA / "val-ability-supplements" / f"{series}.jsonl.zst"):
        at = datetime.fromisoformat(cast["occurred_at"])
        started = [r for r in games.get(cast["game_id"], []) if r["start"] <= at]
        if not started or started[-1]["void"]:
            dropped["abandoned map, or before round 1" if not started else "rolled-back round"] += 1
            continue
        rnd = started[-1]
        frame = cast_frame(cast)
        yield {
            "series": series, "game_id": cast["game_id"], "map": rnd["map"], "round": rnd["number"],
            "seconds": round((at - rnd["live"]).total_seconds(), 3) if rnd["live"] else None,
            "after_round": bool(rnd["won"] and at >= rnd["won"]),
            **who(rnd["players"][cast["player_id"]]),
            "ability": cast["ability"], "slot": cast["slot"],
            **{a: frame["position"].get(a) for a in "xyz"},
            **{f"view_{a}": frame["view"].get(a) for a in "xyz"},
            **{f"to_{a}": arrived(cast).get(a) for a in "xy"},
            "quality": cast["quality"], "in_grid": cast["in_grid"],
            "grid_event_id": cast["grid_event_id"], "occurred_at": cast["occurred_at"],
        }


def operator_rows(series, games):
    for game_id, rounds in games.items():
        for rnd in rounds:
            for player in rnd["operators"] if not rnd["void"] else []:
                yield {"series": series, "game_id": game_id, "map": rnd["map"], "round": rnd["number"],
                       **who(player), "saved": "operator" in player["saved"], "x": player["position"].get("x"), "y": player["position"].get("y")}


def operator_kill_rows(series, games):
    for game_id, rounds in games.items():
        for rnd in rounds:
            for i, kill in enumerate(rnd["kills"] if not rnd["void"] else []):
                if not kill["operator"]:
                    continue
                killer = rnd["players"][kill["killer"]]
                yield {"series": series, "game_id": game_id, "map": rnd["map"], "round": rnd["number"],
                       "seconds": round((kill["at"] - rnd["live"]).total_seconds(), 3), **who(killer),
                       "victim": rnd["players"][kill["victim"]]["player"],
                       "x": kill["from"].get("x"), "y": kill["from"].get("y"),
                       "victim_x": kill["to"].get("x"), "victim_y": kill["to"].get("y"),
                       "held_at_start": killer["operator"], "first_kill": i == 0,
                       "after_plant": bool(rnd["planted"] and kill["at"] > rnd["planted"]),
                       "after_round": bool(rnd["won"] and kill["at"] > rnd["won"]),
                       "occurred_at": kill["occurred_at"]}


def round_rows(series, games):
    """One row per team per round, so totals include rounds with no casts or Operators."""
    for game_id, rounds in games.items():
        for rnd in rounds:
            teams = {p["team_id"]: (p["team"], p["side"], p["loadout"]) for p in rnd["players"].values()}
            for team_id, (team, side, loadout) in teams.items() if not rnd["void"] else []:
                yield {"series": series, "game_id": game_id, "map": rnd["map"], "round": rnd["number"],
                       "team_id": team_id, "team": team, "side": side, "loadout": loadout}


def write(name, rows):
    if not rows:
        print("no rows for", name)
        return
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, rows[0])
        writer.writeheader()
        writer.writerows(rows)


def official_rounds(series):
    with open(DATA / "meta" / "games.csv", newline="", encoding="utf-8") as f:
        return {g["game_id"]: int(g["team1_score"]) + int(g["team2_score"])
                for g in csv.DictReader(f) if g["title"] == "val" and g["series_id"] == series}


def main(series):
    games, dropped = read_rounds(series), Counter()
    casts = list(cast_rows(series, games, dropped))
    operators = list(operator_rows(series, games))
    kills = list(operator_kill_rows(series, games))
    OUT.mkdir(exist_ok=True)
    write(f"casts_{series}.csv", casts)
    write(f"operators_{series}.csv", operators)
    write(f"operator_kills_{series}.csv", kills)
    write(f"rounds_{series}.csv", list(round_rows(series, games)))

    counts = {g: sum(not r["void"] for r in rounds) for g, rounds in games.items()}
    in_grid = sum(c["in_grid"] for c in casts)
    flyquest = sum(o["team_id"] == FLYQUEST_RED for o in operators)
    print(f"{series}: {len(counts)} maps, {sum(counts.values())} rounds, {len(casts)} casts "
          f"({in_grid} in GRID), {flyquest} FlyQuest Red Operator entries")
    if dropped:
        print(series, "dropped casts:", dict(dropped))
    official = official_rounds(series)
    if REMADE_MAP in official:
        official[REMADE_MAP] -= 1  # games.csv counts the fake round
        assert [r["number"] for r in games[REMADE_MAP] if not r["void"]] == list(range(13, 24))
    for game_id in counts.keys() | official.keys():
        if counts.get(game_id) != official.get(game_id):
            print(f"WARNING {game_id}: {counts.get(game_id)} rounds parsed, {official.get(game_id)} in games.csv")
    if series == DEFAULT_SERIES:
        assert counts == official
        assert (len(counts), sum(counts.values()), in_grid, flyquest, len(kills)) == (5, 103, 3002, 19, 35)


def check():
    frame = lambda x, ms: {"position": {"x": x, "y": 0}, "offset_ms": ms}
    assert teleported(frame(0, -100), frame(1500, 100))
    assert not teleported(frame(0, -100), frame(200, 100))  # a dash or a run
    assert not teleported(frame(0, -500), frame(600, 500))  # far, but over a full second
    assert arrived({"quality": "ok", "frame_before": frame(0, -100), "frame_after": frame(1500, 100)})["x"] == 1500
    assert arrived({"quality": "ok", "frame_before": frame(0, -100), "frame_after": frame(200, 100)}) == {}
    r = {"points": {"a": 7, "b": 8}, "ult_used": set()}
    spend(r, {"a": 8, "b": 8})
    assert r["ult_used"] == set()
    spend(r, {"a": 0, "b": 8})
    spend(r, {"a": 2, "b": 8})
    assert r["ult_used"] == {"a"}


if __name__ == "__main__":
    check()
    arg = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_SERIES
    if arg == "all":
        from pick import maps
        with ProcessPoolExecutor(4) as pool:
            list(pool.map(main, sorted({g["series_id"] for g in maps})))
    else:
        main(arg)
