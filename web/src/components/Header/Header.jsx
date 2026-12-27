import Choice from "../Choice/Choice.jsx";
import "./Header.css";

const title = (id) => id[0].toUpperCase() + id.slice(1);
const ROUNDS = [{ id: "all", name: "All rounds" }, { id: "fullBuys", name: "Full buys only" }];

// The bar above the board: what is being read, and the two choices that apply to all of it.
export default function Header({ team, maps, map, onMap, fullBuys, onRounds }) {
  return (
    <header className="header">
      <div>
        <p className="brand">Trapline</p>
        <h1>
          {team} on {title(map)}, defence
        </h1>
      </div>
      <Choice label="Map" options={maps.map((id) => ({ id, name: title(id) }))} chosen={map} onChoose={onMap} />
      <Choice label="Rounds" options={ROUNDS} chosen={fullBuys ? "fullBuys" : "all"} onChoose={(id) => onRounds(id === "fullBuys")} />
    </header>
  );
}
