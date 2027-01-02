// What a coach can look at. `view` is the key in scouting.json; a map without that view hides it.
// `margin` is the error of an estimate, measured where the true spot is known. `within` is the largest one in cm, drawn as a ring.
// The full statistics are in notes.js.
// `agent` puts a tool under Agents as that agent's ability. `weapon` puts it under Weapons.
// To add an ability or a weapon: export its views in analysis/export_web.py, then add one entry here.
export const TOOLS = [
  { id: "setup", name: "Whole setup", agent: "Killjoy", modes: [{ view: "setup", name: "Whole setup" }] },
  {
    id: "turret",
    name: "Turret",
    agent: "Killjoy",
    modes: [
      { view: "placed", name: "Where it sits", estimated: true, within: 110, margin: "about 0.4 metres. 10 of 11 turrets tested were that close" },
      { view: "turret", name: "Where they stood" },
    ],
  },
  {
    id: "alarmbot",
    name: "Alarmbot",
    agent: "Killjoy",
    modes: [
      { view: "alarmbotPlaced", name: "Where it sits", estimated: true, within: 100, margin: "about 0.7 metres. 9 of 10 alarmbots tested were that close" },
      { view: "alarmbot", name: "Where they stood" },
    ],
  },
  {
    id: "nanoswarm",
    name: "Nanoswarm",
    agent: "Killjoy",
    modes: [
      { view: "landing", name: "Where it lands", estimated: true, margin: "about 6 metres. 20 of 25 swarms that hurt someone were that close" },
      { view: "nanoswarm", name: "Where they stood" },
    ],
  },
  { id: "cypherSetup", name: "Whole setup", agent: "Cypher", modes: [{ view: "cypherSetup", name: "Whole setup" }] },
  {
    id: "trapwire",
    name: "Trapwire",
    agent: "Cypher",
    modes: [
      { view: "wire", name: "Where it sits", estimated: true, margin: "about 2 metres in the middle case, but 3 in 10 are over 5 metres off or not found. Tested on 294 rounds where a wire hurt someone" },
      { view: "trapwire", name: "Where they stood" },
    ],
  },
  { id: "spycam", name: "Spycam", agent: "Cypher", modes: [{ view: "spycam", name: "Where they stood" }] },
  { id: "cage", name: "Cyber Cage", agent: "Cypher", modes: [{ view: "cage", name: "Where they stood" }] },
  {
    id: "trip",
    name: "Trademark",
    agent: "Chamber",
    modes: [
      { view: "tripPlaced", name: "Where it sits", estimated: true },
      { view: "trip", name: "Where they stood" },
    ],
  },
  { id: "anchor", name: "Rendezvous", agent: "Chamber", modes: [{ view: "anchor", name: "Where the anchor was" }] },
  {
    id: "ult",
    name: "Tour De Force",
    agent: "Chamber",
    modes: [
      { view: "ultStart", name: "At round start" },
      { view: "ult", name: "When they get a kill" },
    ],
  },
  {
    id: "shear",
    name: "Shear",
    agent: "Vyse",
    modes: [
      { view: "shearPlaced", name: "Where it sits", estimated: true },
      { view: "shear", name: "Where they stood" },
    ],
  },
  {
    id: "razorvine",
    name: "Razorvine",
    agent: "Vyse",
    modes: [
      { view: "vines", name: "Where it lands", estimated: true, margin: "about 8 metres. 456 of 523 that hurt someone were that close" },
      { view: "razorvine", name: "Where they stood" },
    ],
  },
  { id: "rose", name: "Arc Rose", agent: "Vyse", modes: [{ view: "rose", name: "Where they stood" }] },
  {
    id: "screen",
    name: "Toxic Screen",
    agent: "Viper",
    modes: [
      { view: "screenPlaced", name: "Where the wall goes", estimated: true, margin: "about 0.3 metres sideways in the middle case. 74 of 79 walls read off match video were within 2 metres" },
      { view: "screen", name: "Where they stood" },
    ],
  },
  { id: "cloud", name: "Poison Cloud", agent: "Viper", modes: [{ view: "cloud", name: "Where they stood" }] },
  {
    id: "operator",
    name: "Operator",
    weapon: true,
    modes: [
      { view: "start", name: "At round start" },
      { view: "kills", name: "When they get a kill" },
    ],
  },
];

// The kinds of round in the Rounds menu. `id` is the key in the data, `one` how a sentence names it.
export const ROUNDS = [
  { id: "all", name: "All rounds" },
  { id: "pistols", name: "Pistols only", one: "pistol" },
  { id: "lowBuys", name: "Low buys only", one: "low buy" },
  { id: "fullBuys", name: "Full buys only", one: "full buy" },
];

export const EVERYONE = "Everyone";
export const ANY_TIME = "Any time";
export const TIMES = { [ANY_TIME]: "Any time", "0-20s": "0 to 20s", "20-40s": "20 to 40s", "40-60s": "40 to 60s", "60s+": "After 60s" };

// A whole setup is read by its rooms and has no heat.
export const SETUP_OF = { Killjoy: "setup", Cypher: "cypherSetup" }; // Chamber, Vyse and Viper have none
export const isSetup = (view) => view === "setup" || view === "cypherSetup";
// Kills with a gun: dots with a line to each victim. Chamber's ult is its own view, so it never adds to the Operator's numbers.
export const isKills = (view) => view === "kills" || view === "ult";
// Where a player stood as the barriers dropped: numbered circles.
export const isStarts = (view) => view === "start" || view === "ultStart";
export const agentOf = (view) => TOOLS.find((t) => t.modes.some((m) => m.view === view))?.agent;

// The utility a map label names. A weapon has none.
export const utilityOf = (view) => TOOLS.find((t) => t.agent && t.modes.some((m) => m.view === view))?.name;

// Only what there is something to show for: a team can use the ult and never kill with it.
export const toolsOn = (views) => TOOLS.map((t) => ({ ...t, modes: t.modes.filter((m) => views[m.view]) })).filter((t) => t.modes.length);

// Turn what was asked for into something this map has. A player or time that does not exist here falls back
// to everyone or the first one, so switching map or tool never leaves the page empty. Everyone is asked for by name,
// as JavaScript lists a player called "332" before any other key.
export function resolve(views, asked) {
  const tools = toolsOn(views);
  const tool = tools.find((t) => t.id === asked.tool) || tools[0];
  const mode = tool.modes.find((m) => m.view === asked.view) || tool.modes[0];
  const people = views[mode.view];
  const player = [asked.player, EVERYONE].find((p) => people[p]) || Object.keys(people)[0];
  const times = people[player];
  const time = times[asked.time] ? asked.time : ANY_TIME;
  return { tools, tool, mode, people, player, times, time, found: times[time] };
}
