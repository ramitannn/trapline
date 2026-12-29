import { killsIn, plural } from "../../lib/findings.js";
import { ANY_TIME, EVERYONE, TIMES } from "../../lib/tools.js";
import Choice from "../Choice/Choice.jsx";
import Menu from "../Choice/Menu.jsx";
import "./Filters.css";

// Agents and weapons are two separate groups, both always in view. Only the one being read opens its own questions.
// Who comes first, as a coach prepares for a player. When only narrows kills, so it comes last. A question with one answer is left out.
export default function Filters({ now, of, onAsk }) {
  const { tools, tool, mode, people, player, times, time } = now;
  const agents = [...new Set(tools.map((t) => t.agent).filter(Boolean))].map((name) => ({ id: name, name }));
  const abilities = tools.filter((t) => t.agent && t.agent === tool.agent);
  const weapons = tools.filter((t) => t.weapon);
  const has = (list) => list.length > 1;
  const team = (id) => (id === EVERYONE ? 0 : 1);
  const who = Object.entries(people).sort(([a], [b]) => team(a) - team(b)).map(([id, t]) => ({ id, name: id === EVERYONE ? (of ? "Every player" : "Whole team") : id, detail: `${of?.[id] ? `${of[id]}, ` : ""}${plural(t[ANY_TIME].total, "round")}` }));
  const when = Object.entries(times).map(([id, found]) => ({ id, name: TIMES[id], detail: plural(killsIn(found), "kill") }));
  // another agent or a weapon is a new question, so it starts with everyone again
  const open = (next) => onAsk({ tool: next.id, view: null, player: next.agent === tool.agent ? player : null, time: ANY_TIME });
  const openId = (id) => open(tools.find((t) => t.id === id));
  const show = has(tool.modes) && <Choice label="Show" options={tool.modes.map((m) => ({ id: m.view, name: m.name }))} chosen={mode.view} onChoose={(view) => onAsk({ view, player, time: ANY_TIME })} />;
  return (
    <section className="filters" aria-label="Filters">
      {has(who) && <Menu label="Player" options={who} chosen={player} onChoose={(id) => onAsk({ player: id })} />}
      <div className="kind">
        <Choice icons label="Agents" options={agents} chosen={tool.agent} onChoose={(name) => name !== tool.agent && open(tools.find((t) => t.agent === name))} />
        {!agents.length && <p className="soft">No Killjoy rounds here.</p>}
        {has(abilities) && <Choice icons label="Ability" options={abilities} chosen={tool.id} onChoose={openId} />}
        {tool.agent && show}
      </div>
      <div className="kind">
        <Choice icons label="Weapons" options={weapons} chosen={tool.id} onChoose={openId} />
        {!weapons.length && <p className="soft">{of ? "Not counted for all pro teams yet." : "No Operator rounds here."}</p>}
        {tool.weapon && show}
      </div>
      {has(when) && <Menu label="Time after the barriers drop" options={when} chosen={time} onChoose={(id) => onAsk({ time: id })} />}
    </section>
  );
}
