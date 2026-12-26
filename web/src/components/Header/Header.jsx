import Choice from "../Choice/Choice.jsx";
import "./Header.css";

const title = (id) => id[0].toUpperCase() + id.slice(1);

export default function Header({ team, maps, map, onMap }) {
  return (
    <header className="header">
      <div>
        <p className="soft">Trapline scouting</p>
        <h1>
          {team} on {title(map)}, defence
        </h1>
      </div>
      <Choice label="Map" options={maps.map((id) => ({ id, name: title(id) }))} chosen={map} onChoose={onMap} />
    </header>
  );
}
