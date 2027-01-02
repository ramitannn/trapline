import { killsIn, plural } from "../../lib/findings.js";
import { ANY_TIME, EVERYONE, TIMES } from "../../lib/tools.js";
import Choice from "../Choice/Choice.jsx";
import Menu from "../Choice/Menu.jsx";
import "./Filters.css";

// Two buttons at the top choose between agents and weapons, and only that side shows. Each agent or weapon folds;
// the one on the map starts open, and the shared name lets the browser keep only one open.
// Who comes first, as a coach prepares for a player. When only narrows kills, so it comes last. A question with one answer is left out.
export default function Filters({ now, of, onAsk }) {
  const { tools, tool, mode, people, player, times, time } = now;
  const has = (list) => list.length > 1;
  const team = (id) => (id === EVERYONE ? 0 : 1);
  const who = Object.entries(people).sort(([a], [b]) => team(a) - team(b)).map(([id, t]) => ({ id, also: of?.[id], name: id === EVERYONE ? (of ? "Every player" : "Whole team") : id, detail: `${of?.[id] ? `${of[id]}, ` : ""}${plural(t[ANY_TIME].total, "round")}` }));
  const when = Object.entries(times).map(([id, found]) => ({ id, name: TIMES[id], detail: plural(killsIn(found), "kill") }));
  const agents = [...new Set(tools.map((t) => t.agent).filter(Boolean))];
  const weapons = tools.filter((t) => t.weapon);
  // another agent or a weapon is a new question, so it starts with everyone again
  const open = (next, view = null) => onAsk({ tool: next.id, view, player: next.agent === tool.agent ? player : null, time: ANY_TIME });
  const views = (t) => t.modes.map((m) => ({ id: m.view, name: m.name }));
  const kinds = [{ id: "Agents", name: "Agents", off: !agents.length }, { id: "Weapons", name: "Weapons", off: !weapons.length }];
  const kind = tool.weapon ? "Weapons" : "Agents";
  const fold = (name, reading, choice) => (
    <details key={name} name="tool" open={reading}>
      <summary>{name}</summary>
      {choice}
    </details>
  );
  return (
    <section className="filters" aria-label="Filters">
      <Choice label="Look at" options={kinds} chosen={kind} onChoose={(id) => id !== kind && open(id === "Weapons" ? weapons[0] : tools.find((t) => t.agent))} />
      {!agents.length && <p className="soft">No Killjoy, Cypher, Chamber, Vyse or Viper rounds here.</p>}
      {!weapons.length && <p className="soft">{of ? "Weapons are not counted for all pro teams yet." : "No Operator rounds here."}</p>}
      {has(who) && <Menu label="Player" search={of && "Search players or teams"} options={who} chosen={player} onChoose={(id) => onAsk({ player: id })} />}
      <div className="kind">
        {tool.weapon
          ? weapons.map((t) => fold(t.name, t === tool, <Choice label={t.name} options={views(t)} chosen={t === tool ? mode.view : null} onChoose={(view) => open(t, view)} />))
          : agents.map((agent) => fold(agent, agent === tool.agent, <Choice label={agent} options={tools.filter((t) => t.agent === agent)} chosen={tool.id} onChoose={(id) => open(tools.find((t) => t.id === id))} />))}
      </div>
      {tool.agent && has(tool.modes) && <Menu label="Show" options={views(tool)} chosen={mode.view} onChoose={(view) => open(tool, view)} />}
      {/* the map has a time slider once the export holds the players' tracks */}
      {has(when) && !times[ANY_TIME].tracks?.length && <Menu label="Time after the barriers drop" options={when} chosen={time} onChoose={(id) => onAsk({ time: id })} />}
    </section>
  );
}
