// What a coach can look at. `view` is the key in scouting.json; a map without that view hides it.
// `margin` is the error of an estimate, measured where the true spot is known. `within` is the largest one in cm, drawn as a ring.
// The full statistics are in notes.js.
// `agent` puts a tool under Agents as that agent's ability. `weapon` puts it under Weapons.
// To add an ability or a weapon: export its views in analysis/export_web.py, then add one entry here
// and its drawing in components/Icon/Icon.jsx.
export const TOOLS = [
  { id: "setup", name: "Whole setup", agent: "Killjoy", modes: [{ view: "setup", name: "Whole setup" }] },
  {
    id: "turret",
    name: "Turret",
    agent: "Killjoy",
    modes: [
      { view: "placed", name: "Where it sits", estimated: true, within: 110, margin: "about 0.4 metres. 10 of 11 turrets checked on video were that close" },
      { view: "turret", name: "Where they stood" },
    ],
  },
  {
    id: "alarmbot",
    name: "Alarmbot",
    agent: "Killjoy",
    modes: [
      { view: "alarmbotPlaced", name: "Where it sits", estimated: true, within: 100, margin: "about 0.7 metres. 9 of 10 alarmbots checked on video were that close" },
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

export const EVERYONE = "Everyone";
export const ANY_TIME = "Any time";
export const TIMES = { [ANY_TIME]: "Any time", "0-20s": "0 to 20s", "20-40s": "20 to 40s", "40-60s": "40 to 60s", "60s+": "After 60s" };

export const toolsOn = (views) => TOOLS.filter((t) => t.modes.some((m) => views[m.view]));

// Turn what was asked for into something this map has. A player or time that does not exist here falls back
// to the first one, so switching map or tool never leaves the page empty.
export function resolve(views, asked) {
  const tools = toolsOn(views);
  const tool = tools.find((t) => t.id === asked.tool) || tools[0];
  const mode = tool.modes.find((m) => m.view === asked.view) || tool.modes[0];
  const people = views[mode.view];
  const player = people[asked.player] ? asked.player : Object.keys(people)[0];
  const times = people[player];
  const time = times[asked.time] ? asked.time : ANY_TIME;
  return { tools, tool, mode, people, player, times, time, found: times[time] };
}
