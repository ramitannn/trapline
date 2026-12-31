import Menu from "../Choice/Menu.jsx";
import Icon from "../Icon/Icon.jsx";
import { ROUNDS } from "../../lib/tools.js";
import "./Header.css";

const title = (id) => id[0].toUpperCase() + id.slice(1);

const size = (id, { defence, views, pros }, team) => {
  if (team && team !== "pros") return team.maps[id] ? `${team.maps[id]} rounds` : "no rounds";
  return Object.keys(views).length && !(team && pros) ? `${defence} rounds` : pros ? `${pros} pro rounds` : "floor plan only";
};

// The bar above the board: what is being read, and the choices that apply to all of it.
// `team` is one of `teams`, "pros", or null for the team the tool was made for, which is `own`.
export default function Header({ own, teams, maps, map, onMap, team, onTeam, rounds, onRounds }) {
  const { views, pros, defence } = maps[map];
  const here = (t) => ({ id: t.id, name: t.name, detail: `${t.maps[map] ? `${t.maps[map]} rounds` : "none here"}, ${t.year}` });
  const choices = [
    ...(Object.keys(views).length ? [{ id: "own", name: own, detail: `${defence} rounds` }] : []),
    ...(pros ? [{ id: "pros", name: "All pro teams", detail: `${pros} rounds` }] : []),
    ...teams.filter((t) => t.maps[map]).map(here),
    ...teams.filter((t) => !t.maps[map]).map(here),
  ];
  return (
    <header className="header">
      <div className="brand">
        <Icon />
        <div>
          <p>Trapline</p>
          <h1>
            {team === "pros" ? "All pro teams" : team?.name || own} on {title(map)}, defence{team?.year && `, ${team.year}`}
          </h1>
        </div>
      </div>
      <div className="bar">
        <Menu label="Map" options={Object.entries(maps).map(([id, m]) => ({ id, name: title(id), detail: size(id, m, team) }))} chosen={map} onChoose={onMap} />
        <Menu label="Opponent" search="Search teams" options={choices} chosen={team?.id || team || "own"} onChoose={(id) => onTeam(id === "own" ? null : id)} />
        <Menu label="Rounds" options={ROUNDS} chosen={rounds || "all"} onChoose={onRounds} />
      </div>
    </header>
  );
}
