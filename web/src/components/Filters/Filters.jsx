import { killsIn, plural } from "../../lib/findings.js";
import { ANY_TIME, EVERYONE, TIMES, TOOLS } from "../../lib/tools.js";
import Choice from "../Choice/Choice.jsx";
import Menu from "../Choice/Menu.jsx";
import "./Filters.css";

// Always the same questions, left to right: rounds, what, which moment, who, when. A question with one answer is left out.
// Rounds, what and which moment change what the map means, so they stay in view. Who and when only narrow it, so they are menus.
export default function Filters({ now, onAsk, fullBuys }) {
  const { tools, tool, mode, people, player, times, time } = now;
  const missing = TOOLS.some((t) => t.agent === "Killjoy") && !tools.some((t) => t.agent === "Killjoy");
  const has = (list) => list.length > 1;
  const team = (id) => (id === EVERYONE ? 0 : 1);
  const who = Object.entries(people).sort(([a], [b]) => team(a) - team(b)).map(([id, t]) => ({ id, name: id === EVERYONE ? "Whole team" : id, detail: plural(t[ANY_TIME].total, "round") }));
  const when = Object.entries(times).map(([id, found]) => ({ id, name: TIMES[id], detail: plural(killsIn(found), "kill") }));
  return (
    <section className="filters" aria-label="Filters">
      <Choice label="Rounds" options={[{ id: "all", name: "All rounds" }, { id: "fullBuys", name: "Full buys only" }]}
        chosen={fullBuys ? "fullBuys" : "all"} onChoose={(id) => onAsk({ fullBuys: id === "fullBuys" })} />
      <Choice label="What" options={tools.map((t) => ({ id: t.id, name: t.name }))} chosen={tool.id} onChoose={(id) => onAsk({ tool: id, view: null, player: id === "operator" || tool.id === "operator" ? null : player, time: ANY_TIME })} />
      {has(tool.modes) && <Choice label="Show" options={tool.modes.map((m) => ({ id: m.view, name: m.name }))} chosen={mode.view} onChoose={(view) => onAsk({ view, player, time: ANY_TIME })} />}
      {has(who) && <Menu label="Player" options={who} chosen={player} onChoose={(id) => onAsk({ player: id })} />}
      {has(when) && <Menu label="Time after the barriers drop" options={when} chosen={time} onChoose={(id) => onAsk({ time: id })} />}
      {missing && <p className="soft">They played no Killjoy on this map, so only the Operator is shown.</p>}
    </section>
  );
}
