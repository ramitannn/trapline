// What a coach can look at. `view` is the key in scouting.json; a map without that view hides it.
// `margin` says how far an estimate can be out, and `within` is that distance in cm, drawn as a ring round the marker.
// To add a gadget: export its views in analysis/export_web.py, then add one entry here.
export const TOOLS = [
  { id: "setup", name: "Whole setup", agent: "Killjoy", modes: [{ view: "setup", name: "Whole setup" }] },
  {
    id: "turret",
    name: "Turret",
    agent: "Killjoy",
    modes: [
      { view: "placed", name: "Where it sits", estimated: true, within: 100, margin: "usually 0.2 metres, up to 1 metre, from 11 turrets on a Haven video" },
      { view: "turret", name: "Where they stood" },
    ],
  },
  {
    id: "alarmbot",
    name: "Alarmbot",
    agent: "Killjoy",
    modes: [
      { view: "alarmbotPlaced", name: "Where it sits", estimated: true, within: 100, margin: "usually 0.5 metres, up to 1 metre, from 10 alarmbots on a Haven video" },
      { view: "alarmbot", name: "Where they stood" },
    ],
  },
  {
    id: "nanoswarm",
    name: "Nanoswarm",
    agent: "Killjoy",
    modes: [
      { view: "landing", name: "Where it lands", estimated: true, margin: "about half are within 5 metres, from 25 swarms that hurt someone" },
      { view: "nanoswarm", name: "Where they stood" },
    ],
  },
  {
    id: "operator",
    name: "Operator",
    agent: "Weapon",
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
