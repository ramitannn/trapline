// Turns one finding into plain English. Rounds are counted, never casts, and small samples are called weak.
import { EVERYONE, agentOf, isKills, isSetup } from "./tools.js";

export const WEAK = 10;

const PLACES = { turret: "the turret", alarmbot: "the alarmbot", nanoswarm: "a nanoswarm", trapwire: "a trapwire", spycam: "the spycam", cage: "a cyber cage", trip: "the Trademark", shear: "the Shear", razorvine: "a Razorvine", screen: "the Toxic Screen", cloud: "the Poison Cloud" };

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
  if (!best && !isKills(view)) return "No rounds with this gadget here.";
  if (!best) return `No ${view === "ult" ? "ult" : "Operator"} kills by ${team ? "anyone" : player} in this time.`;
  if (places.length > 2) return `No favourite spot: ${plural(best, "round")} each from ${places.length} places.`;
  const at = places.join(" and ");
  if (best < WEAK) return `No clear favourite yet: ${at} ${places.length > 1 ? "lead" : "leads"} with ${best}${places.length > 1 ? " each" : ""} of ${plural(found.total, "round")}.`;
  if (view === "start") return `${team ? "The Operator" : player} starts most often at ${at}.`;
  if (view === "kills") return `${team ? "Operator kills" : `${player}'s Operator kills`} come most from ${at}.`;
  const who = team ? agentOf(view) : player;
  if (view === "ultStart") return `In rounds where the ult is used, ${who} starts most often at ${at}.`;
  if (view === "ult") return `${who}'s ult kills come most from ${at}.`;
  if (view === "anchor") return `When ${who} teleports, the anchor is most often in ${at}.`;
  if (isSetup(view)) return `${who}'s most common ${places.length > 1 ? "setups" : "setup"}: ${at}.`;
  const often = best * 2 > found.total ? "most of the time" : "most often";
  if (view === "placed") return `${who}'s turret is in ${at} ${often}.`;
  if (view === "alarmbotPlaced") return `${who}'s alarmbot is in ${at} ${often}.`;
  if (view === "tripPlaced") return `${who}'s Trademark is in ${at} ${often}.`;
  if (view === "wire") return `${who}'s trapwire is most often in ${at}.`;
  if (view === "shearPlaced") return `${who}'s Shear is most often in ${at}.`;
  if (view === "screenPlaced") return `${who}'s Toxic Screen starts most often from ${at}.`;
  if (view === "rose") return `${who} sets off Arc Rose most often from ${at}.`;
  if (view === "vines") return `${who}'s Razorvine lands in ${at} ${often}.`;
  if (view === "landing") return `${who}'s nanoswarm lands in ${at} ${often}.`;
  return `${who} places ${PLACES[view]} most often from ${at}.`;
}

// A setup room's label lines: the gadgets, then how often. Where the counts differ, each gadget gets its own line and count.
function gadgetLines(gadgets, total) {
  const counts = gadgets.map((g) => g.count);
  if (new Set(counts).size > 1) return gadgets.map((g) => `${g.name}: ${g.count === total ? "every round" : `${g.count} of ${plural(total, "round")}`}`);
  return [gadgets.map((g) => g.name).join(", "), `${counts[0]} of ${plural(total, "round")}`];
}

// What the map draws for one setup: a mark per room. `part` is the room of a gadget that stays; the others only had a nanoswarm, a cage, or a gadget placed after the start.
// `lines` name every gadget in the room, `rest` only those that stay, for the small labels shown at rest.
export function setupMarks(setup) {
  if (!setup) return [];
  const total = distinct(setup.rounds);
  const rooms = new Map();
  const add = (name, gadget, count, setupPart = false) => {
    const mark = rooms.get(name) || { gadgets: [], count: 0, setupPart: false };
    mark.gadgets.push({ name: gadget, count, stays: setupPart });
    mark.count = Math.max(mark.count, count);
    mark.setupPart = mark.setupPart || setupPart;
    rooms.set(name, mark);
  };
  if (setup.turret) add(setup.turret, "Turret", total, true);
  if (setup.alarmbot) add(setup.alarmbot, "Alarmbot", total, true);
  const wires = setup.wires || [];
  for (const room of new Set(wires)) add(room, wires.filter((w) => w === room).length > 1 ? "Two trapwires" : "Trapwire", total, true);
  if (setup.camera) add(setup.camera, "Spycam", total, true);
  for (const { gadget, name: room, rounds } of setup.late || []) add(room, `${gadget} after the start`, distinct(rounds));
  for (const [name, loose] of [["Nanoswarm", setup.swarms], ["Cyber Cage", setup.cages]])
    for (const { name: room, rounds } of loose || []) add(room, name, distinct(rounds));
  return [...rooms].map(([name, mark]) => ({
    name,
    lines: gadgetLines(mark.gadgets, total),
    rest: mark.setupPart ? gadgetLines(mark.gadgets.filter((g) => g.stays), total) : [],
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

export const agentName = (id) => (id === "kay/o" ? "KAY/O" : id[0].toUpperCase() + id.slice(1));

// Which agents held the Operator in these rounds, most first, and how many of them were saved. `held` is [match, round, player, agent, saved].
function holders(held = []) {
  const rounds = {};
  for (const [, , , agent] of held) rounds[agent] = (rounds[agent] || 0) + 1;
  const list = Object.entries(rounds).sort((a, b) => b[1] - a[1]).map(([agent, n]) => `${agentName(agent)} ${n}`);
  return list.length ? `Agent, by rounds: ${list.join(", ")}.` : "";
}

// Rounds where the gadget only came after the start. They are in no place's count, so the answer says so.
export function placedLater({ later = [] }) {
  const late = later.reduce((sum, [, n]) => sum + n, 0);
  return late ? `In ${plural(late, "more round")} it was only placed after the start, most often from ${later[0][0]} (${later[0][1]}).` : "";
}

const LATER = '"Placed later" means after the barriers dropped.';

export function context(view, player, found, map) {
  const who = player === EVERYONE ? `${map.team} have` : `${player} has`;
  if (!found.areas.length) return "Choose another time or player.";
  if (view === "start") return `${who} an Operator at the start of ${found.total} of ${map.defence} ${map.only ? `${map.only} defence` : "defence"} rounds here. ${holders(found.held)}${found.held ? ` Saved from the round before in ${found.held.filter((h) => h[4]).length} of ${found.held.length}.` : ""}`.trim();
  if (view === "kills") return `${plural(killsIn(found), "kill")} in ${plural(found.total, "round")}. One round can hold more than one kill. ${holders(found.held)}`.trim();
  if (view === "ultStart") return `The ult was used in ${found.total} of ${plural(found.of, "round")} with Chamber on defence. This is where Chamber stood as the barriers dropped in those rounds, not where the ult was drawn.`;
  if (view === "ult") return `${plural(killsIn(found), "kill")} in ${plural(found.total, "round")}, out of ${found.of} with Chamber on defence. One round can hold more than one kill. These are not in the Operator's numbers.`;
  if (view === "anchor") return `The data shows the anchor only when Chamber teleports to it. That was the first use after the barriers dropped in ${found.total} of ${plural(found.of, "round")} with Chamber. In the others its place is not known.`;
  if (view === "rose") return `Used in ${distinct(found.areas.flatMap((a) => a.rounds))} of ${plural(found.total, "round")} with Vyse on defence. This is where the player stood when it flashed, not where the rose was.`;
  if (view === "cypherSetup") return `Set up before the round starts. ${LATER} Rooms are where the player stood.`;
  if (view === "setup") return `Set up before the round starts. ${LATER} Nanoswarm spots are estimated.`;
  const lines = [view === "cloud" ? "Placed before the round starts or in its first 2 seconds." : "Set up before the round starts."];
  if (view === "screenPlaced") lines.push("Places are where the player stood, and the colour shows the floor the wall runs over.");
  if (map.of && player === EVERYONE) lines.unshift(`${plural(map.teams, "team")}, ${plural(map.players, `${agentOf(view)} player`)}.`);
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

const BUYS = [["p", "Pistol"], ["l", "Low buy"], ["f", "Full buy"]];

// How often a place is used on each kind of buy, out of all the rounds this player had the agent. `setups` holds each of those rounds once.
export function byBuy(group, setups, matches) {
  const kind = ([m, r]) => matches[m].buys?.[r - 1];
  const of = (rounds, k) => distinct(rounds.filter((r) => kind(r) === k));
  const all = setups.areas.flatMap((a) => a.rounds);
  return BUYS.map(([k, name]) => ({ name, n: of(group.rounds, k), of: of(all, k) }))
    .filter((b) => b.of)
    .map((b) => ({ name: b.name, value: percent(b.n, b.of), detail: `${b.n} of ${b.of}${b.of < WEAK ? ", weak" : ""}` }));
}

// The whole setups a place was part of, round by round, most first: what else stood on the map in those same rounds.
export function setupsWith(group, setups) {
  const here = new Set(group.rounds.map(String));
  return setups.areas
    .map((a) => ({ name: a.name, n: distinct(a.rounds.filter((r) => here.has(String(r)))) }))
    .filter((s) => s.n)
    .sort((a, b) => b.n - a.n);
}

// One place's rounds, grouped by match, with what happened in each round.
export function evidence(view, group, matches, held = []) {
  const extra = new Map();
  const several = new Set(held.map((h) => h[2])).size > 1;
  const who = new Map();
  for (const [m, r, player, agent, saved] of held) who.set(`${m},${r}`, [...(who.get(`${m},${r}`) || []), [several && player, agentName(agent), saved && "saved"].filter(Boolean).join(", ")]);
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
    match: m,
    rounds: [...rounds].map(([number, times]) => ({
      number,
      note: [who.get(`${m},${number}`)?.join(" and "), extra.get(`${m},${number}`)?.join(" and "), isKills(view) && times > 1 && `${times} kills`].filter(Boolean).join(", "),
    })),
  }));
}

// Where the people killed from one place stood, busiest room first: "C Long (4), C Cubby (1)".
export function targets(shots) {
  const rooms = {};
  for (const [, , , , room] of shots) rooms[room] = (rooms[room] || 0) + 1;
  return Object.entries(rooms).sort((a, b) => b[1] - a[1]).map(([room, n]) => `${room} (${n})`).join(", ");
}

// How the players a turret really hit agree with its predicted view: [inside it, all, the room most of the others were in].
export function proofOf({ hits: [inside, all, elsewhere] }) {
  if (!all) return "No recorded hits from here can check this view.";
  return `Of ${plural(all, "player")} hit from here, ${inside} ${inside === 1 ? "was" : "were"} in that view${all < WEAK ? " (weak evidence)" : ""}.${elsewhere ? ` The rest were most often in ${elsewhere}.` : ""}`;
}

// The likely spots in one room, and the one to explain: the marker pointed at, else the busiest.
export function spotsIn(found, room, aimed) {
  const spots = (found.usual || []).filter((u) => u.room === room);
  return { spots, spot: spots.includes(aimed) ? aimed : spots.reduce((best, u) => (best?.rounds >= u.rounds ? best : u), null) };
}
