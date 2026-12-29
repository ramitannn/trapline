import { killsIn, plural } from "../../lib/findings.js";
import { ANY_TIME, EVERYONE, TIMES } from "../../lib/tools.js";
import Choice from "../Choice/Choice.jsx";
import Menu from "../Choice/Menu.jsx";
import Icon from "../Icon/Icon.jsx";
import "./Filters.css";

// Agents and weapons are two separate groups, one row each, folded until a coach opens it. Opening a row changes nothing on
// the map, picking inside it does. The shared name lets the browser keep only one row open.
// Who comes first, as a coach prepares for a player. When only narrows kills, so it comes last. A question with one answer is left out.
export default function Filters({ now, of, onAsk }) {
  const { tools, tool, mode, people, player, times, time } = now;
  const has = (list) => list.length > 1;
  const team = (id) => (id === EVERYONE ? 0 : 1);
  const who = Object.entries(people).sort(([a], [b]) => team(a) - team(b)).map(([id, t]) => ({ id, name: id === EVERYONE ? (of ? "Every player" : "Whole team") : id, detail: `${of?.[id] ? `${of[id]}, ` : ""}${plural(t[ANY_TIME].total, "round")}` }));
  const when = Object.entries(times).map(([id, found]) => ({ id, name: TIMES[id], detail: plural(killsIn(found), "kill") }));
  const agents = [...new Set(tools.map((t) => t.agent).filter(Boolean))];
  const weapons = tools.filter((t) => t.weapon);
  // another agent or a weapon is a new question, so it starts with everyone again
  const open = (next, view = null) => onAsk({ tool: next.id, view, player: next.agent === tool.agent ? player : null, time: ANY_TIME });
  const show = (t) => <Choice label="Show" options={t.modes.map((m) => ({ id: m.view, name: m.name }))} chosen={t === tool ? mode.view : null} onChoose={(view) => open(t, view)} />;
  const row = (id, name, reading, detail, inside) => (
    <details key={id} name="tool">
      <summary className={reading ? "reading" : undefined}>
        <Icon name={id} />
        <span>
          {name} {reading && <small>{detail}</small>}
        </span>
      </summary>
      {inside}
    </details>
  );
  return (
    <section className="filters" aria-label="Filters">
      {has(who) && <Menu label="Player" options={who} chosen={player} onChoose={(id) => onAsk({ player: id })} />}
      <div className="kind">
        <h2>
          <Icon name="Agents" />
          Agents
        </h2>
        {!agents.length && <p className="soft">No Killjoy rounds here.</p>}
        {agents.map((agent) => row(agent, agent, agent === tool.agent, tool.name, (
          <>
            <Choice icons label="Ability" options={tools.filter((t) => t.agent === agent)} chosen={tool.id} onChoose={(id) => open(tools.find((t) => t.id === id))} />
            {agent === tool.agent && has(tool.modes) && show(tool)}
          </>
        )))}
      </div>
      <div className="kind">
        <h2>
          <Icon name="Weapons" />
          Weapons
        </h2>
        {!weapons.length && <p className="soft">{of ? "Not counted for all pro teams yet." : "No Operator rounds here."}</p>}
        {weapons.map((t) => row(t.id, t.name, t === tool, mode.name, show(t)))}
      </div>
      {has(when) && <Menu label="Time after the barriers drop" options={when} chosen={time} onChoose={(id) => onAsk({ time: id })} />}
    </section>
  );
}
