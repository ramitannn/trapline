// Turns one finding into plain English. Rounds are counted, never casts, and small samples are called weak.
import { EVERYONE } from "./tools.js";

export const WEAK = 10;

export const distinct = (rounds) => new Set(rounds.map(String)).size;
export const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
export const percent = (n, total) => `${Math.round((100 * n) / total)}%`;
export const killsIn = (found) => found.areas.reduce((n, a) => n + a.rounds.length, 0);
export const day = (iso) => new Date(`${iso}T12:00`).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });

// The rounds that could show this gadget's damage. The feed records none for turrets before patch 12.05.
export const watched = (view, rounds, matches) => (["turret", "placed"].includes(view) ? rounds.filter(([m]) => matches[m].turretDamage !== false) : rounds);
export const NO_TURRET_DAMAGE = "The data has no turret damage before patch 12.05 (March 2026)";

// Seconds after the barriers drop, as the round clock shows them. Rounds run 1:40.
export function clock(at) {
  const left = Math.max(0, 100 - at);
  return `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`;
}

// The busiest place or places. Two may share the lead; more than two, or under 10 rounds, means no clear favourite.
export function lead(found) {
  const best = found.areas.length ? distinct(found.areas[0].rounds) : 0;
  return { best, places: found.areas.filter((a) => distinct(a.rounds) === best).map((a) => a.name) };
}

export function headline(view, player, found) {
  const team = player === EVERYONE;
  const { best, places } = lead(found);
  if (!best && view !== "kills") return "No rounds with this gadget here.";
  if (!best) return `No Operator kills by ${team ? "anyone" : player} in this time.`;
  if (places.length > 2) return `No favourite spot: ${plural(best, "round")} each from ${places.length} places.`;
  const at = places.join(" and ");
  if (best < WEAK) return `No clear favourite yet: ${at} ${places.length > 1 ? "lead" : "leads"} with ${best}${places.length > 1 ? " each" : ""} of ${plural(found.total, "round")}.`;
  if (view === "start") return `${team ? "The Operator" : player} starts most often at ${at}.`;
  if (view === "kills") return `${team ? "Operator kills" : `${player}'s Operator kills`} come most from ${at}.`;
  const who = team ? "Killjoy" : player;
  if (view === "setup") return `${who}'s most common ${places.length > 1 ? "setups" : "setup"}: ${at}.`;
  const often = best * 2 > found.total ? "most of the time" : "most often";
  if (view === "placed") return `${who}'s turret is in ${at} ${often}.`;
  if (view === "alarmbotPlaced") return `${who}'s alarmbot is in ${at} ${often}.`;
  if (view === "landing") return `${who}'s nanoswarm lands in ${at} ${often}.`;
  return `${who} places ${view === "nanoswarm" ? "a" : "the"} ${view} most often from ${at}.`;
}

// What the map draws for one setup: a mark per room. `part` is a turret or alarmbot room; the others only had a swarm land there.
export function setupMarks(setup) {
  if (!setup) return [];
  const total = distinct(setup.rounds);
  const rooms = new Map();
  const add = (name, line, count, setupPart = false) => {
    const mark = rooms.get(name) || { lines: [], count: 0, setupPart: false };
    mark.lines.push(line);
    mark.count = Math.max(mark.count, count);
    mark.setupPart = mark.setupPart || setupPart;
    rooms.set(name, mark);
  };
  if (setup.turret) add(setup.turret, "Turret", total, true);
  if (setup.alarmbot) add(setup.alarmbot, "Alarmbot", total, true);
  for (const swarm of setup.swarms) {
    const count = distinct(swarm.rounds);
    add(swarm.name, `Swarm ${count} of ${total}`, count);
  }
  return [...rooms].map(([name, mark]) => ({
    name,
    lines: mark.lines,
    part: mark.setupPart,
    n: mark.setupPart ? total : mark.count,
    weak: (mark.setupPart ? total : mark.count) < WEAK,
  }));
}

// The same three facts for every finding: how often, out of what, and how far to trust it.
export function facts(found, map) {
  const { best, places } = lead(found);
  const games = new Set(found.areas.flatMap((a) => a.rounds.map((r) => map.matches[r[0]].series))); // both teams of a match can be in it
  const dates = map.matches.filter((m) => games.has(m.series)).map((m) => m.date).sort();
  const span = dates.length > 1 ? `${day(dates[0])} to ${day(dates.at(-1))}` : dates.map(day).join("");
  const weak = best < WEAK;
  return {
    often: best ? { value: percent(best, found.total), detail: `${best} of ${plural(found.total, "round")}${places.length > 1 ? ", each place" : ""}` } : { value: "0%", detail: "No rounds" },
    sample: { value: plural(found.total, "round"), detail: games.size ? `${plural(games.size, "match").replace(/matchs$/, "matches")}, ${span}` : "No matches" },
    trust: { value: weak ? "Weak" : "Enough", weak, detail: weak ? (found.total < WEAK ? "Under 10 rounds in all" : "No place reaches 10 rounds") : "Top place has 10 or more" },
  };
}

export function context(view, player, found, map) {
  const who = player === EVERYONE ? "FlyQuest Red have" : `${player} has`;
  if (!found.areas.length) return "Choose another time or player.";
  if (view === "start") return `${who} an Operator at the start of ${found.total} of ${map.defence} ${map.fullBuysOnly ? "full buy defence" : "defence"} rounds here.`;
  if (view === "kills") return `${plural(killsIn(found), "kill")} in ${plural(found.total, "round")}. One round can hold more than one kill.`;
  if (view === "setup") return "Set up before the round starts. Nanoswarm spots are estimated.";
  const lines = ["Set up before the round starts."];
  if (map.of && player === EVERYONE) lines.unshift(`${plural(map.teams, "team")}, ${plural(map.players, "Killjoy player")}.`);
  if (found.areas[0].hits) {
    const hurt = distinct(found.areas.flatMap((a) => a.hits.map((h) => h.slice(0, 2))));
    const all = found.areas.flatMap((a) => a.rounds);
    const seen = distinct(watched(view, all, map.matches));
    const whole = seen === distinct(all);
    lines.push(seen ? `It did damage in ${hurt} of ${plural(whole ? found.total : seen, "round")}${whole ? "" : " that could show it"}.` : "");
    if (!whole) lines.push(`${NO_TURRET_DAMAGE}.`);
  }
  if (found.unknown?.length) {
    const lost = found.unknown.reduce((sum, u) => sum + u[1], 0);
    lines.push(map.of ? `${plural(lost, "round")} could not be placed.` : `${plural(lost, "round")} could not be placed: ${found.unknown.map(([room, n]) => `${n} cast from ${room}`).join(", ")}.`);
  }
  return lines.filter(Boolean).join(" ");
}

// One place's rounds, grouped by match, with what happened in each round.
export function evidence(view, group, matches) {
  const extra = new Map();
  for (const [m, r, at, damage] of group.hits || []) {
    const key = `${m},${r}`;
    extra.set(key, [...(extra.get(key) || []), `${damage} damage at ${clock(at)}`]);
  }
  const byMatch = new Map();
  for (const [m, r] of group.rounds) {
    if (!byMatch.has(m)) byMatch.set(m, new Map());
    byMatch.get(m).set(r, (byMatch.get(m).get(r) || 0) + 1);
  }
  return [...byMatch].map(([m, rounds]) => ({
    ...matches[m],
    rounds: [...rounds].map(([number, times]) => ({
      number,
      note: extra.get(`${m},${number}`)?.join(" and ") || (view === "kills" && times > 1 ? `${times} kills` : ""),
    })),
  }));
}

// Where the people killed from one place stood, busiest room first: "C Long (4), C Cubby (1)".
export function targets(shots) {
  const rooms = {};
  for (const [, , , , room] of shots) rooms[room] = (rooms[room] || 0) + 1;
  return Object.entries(rooms).sort((a, b) => b[1] - a[1]).map(([room, n]) => `${room} (${n})`).join(", ");
}

// The likely spots in one room, and the one to explain: the marker pointed at, else the busiest.
export function spotsIn(found, room, aimed) {
  const spots = (found.usual || []).filter((u) => u.room === room);
  return { spots, spot: spots.includes(aimed) ? aimed : spots.reduce((best, u) => (best?.rounds >= u.rounds ? best : u), null) };
}
