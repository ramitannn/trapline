import Menu from "../Choice/Menu.jsx";
import Icon from "../Icon/Icon.jsx";
import "./Header.css";

const title = (id) => id[0].toUpperCase() + id.slice(1);
const ROUNDS = [{ id: "all", name: "All rounds" }, { id: "fullBuys", name: "Full buys only" }];

const size = ({ defence, views, pros }, asPros) => (Object.keys(views).length && !(asPros && pros) ? `${defence} rounds` : pros ? `${pros} pro rounds` : "floor plan only");

// The bar above the board: what is being read, and the choices that apply to all of it.
export default function Header({ team, maps, map, onMap, pros, canPick, onTeam, fullBuys, onRounds }) {
  return (
    <header className="header">
      <div className="brand">
        <Icon name="Trapline" />
        <div>
          <p>Trapline</p>
          <h1>
            {pros ? "All pro teams" : team} on {title(map)}, defence
          </h1>
        </div>
      </div>
      <div className="bar">
        <Menu label="Map" options={Object.entries(maps).map(([id, m]) => ({ id, name: title(id), detail: size(m, pros) }))} chosen={map} onChoose={onMap} />
        {canPick && <Menu label="Team" options={[{ id: "own", name: team }, { id: "pros", name: "All pro teams" }]} chosen={pros ? "pros" : "own"} onChoose={(id) => onTeam(id === "pros")} />}
        <Menu label="Rounds" options={ROUNDS} chosen={fullBuys ? "fullBuys" : "all"} onChoose={(id) => onRounds(id === "fullBuys")} />
      </div>
    </header>
  );
}
