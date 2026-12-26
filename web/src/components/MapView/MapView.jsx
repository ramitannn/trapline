import { useMemo, useState } from "react";
import { WEAK, distinct, plural } from "../../lib/findings.js";
import { paint } from "../../lib/heat.js";
import { LAYOUT, platePoint, viewBox } from "../../lib/mapLayout.js";
import MapKey from "./MapKey.jsx";
import Plate from "./Plate.jsx";
import "./MapView.css";

const line = (points, end = "") => `M${points.map((p) => p.join()).join(" ")}${end}`;
const lines = (list, end) => list.map((points) => line(points, end)).join("");

// Every map is drawn the same way up, defenders at the top, from the floor plan in scouting.json.
// Layers, bottom to top: floor, rooms (they take the clicks), heat, walls, names, dots, number plates.
export default function MapView({ id, plan, grid, view, found, picked, onPick }) {
  const [focused, setFocused] = useState(null);
  const heat = useMemo(() => found.heat && paint(found.heat), [found]);
  const floor = lines(plan.outline, "Z");
  const { dots = [], usual = [], total } = found;
  const rooms = found.areas.map((a) => ({ name: a.name, n: distinct(a.rounds) })).map((r) => ({ ...r, weak: r.n < WEAK }));
  const busy = new Set(rooms.map((r) => r.name));

  return (
    <section className="map" aria-label="Map, defenders at the top">
      <svg viewBox={viewBox(plan.outline)} role="group" aria-label="Rooms on the map. Choose one to see its rounds.">
        <defs>
          <clipPath id="floor">
            <path d={floor} clipRule="evenodd" />
          </clipPath>
        </defs>
        <path className="floor" d={floor} fillRule="evenodd" />
        <g clipPath="url(#floor)">
          {plan.sites.map(([a, b, c, d]) => (
            <rect key={a} className="site" x={a} y={b} width={c - a} height={d - b} />
          ))}
        </g>
        {rooms.map((r) => (
          <path
            key={r.name}
            className="area"
            clipPath="url(#floor)"
            d={(plan.rooms[r.name] || []).map(([a, b, c, d]) => `M${a},${b}H${c}V${d}H${a}Z`).join("")}
            role="button"
            tabIndex={0}
            aria-pressed={r.name === picked}
            aria-label={`${r.name}, ${r.n} of ${plural(total, "round")}${r.weak ? ", weak evidence" : ""}`}
            onClick={() => onPick(r.name)}
            onFocus={(e) => e.target.matches(":focus-visible") && setFocused(r.name)}
            onBlur={() => setFocused(null)}
            onKeyDown={(e) => {
              if (e.key !== "Enter" && e.key !== " ") return;
              e.preventDefault();
              onPick(r.name);
            }}
          />
        ))}
        <g className="quiet">
          <path className="box" d={lines(plan.boxes, "Z") + lines(plan.ledges)} />
          {heat && <image href={heat} x={found.heat.x} y={found.heat.y} width={found.heat.wide * grid} height={found.heat.high * grid} preserveAspectRatio="none" clipPath="url(#floor)" />}
          <path className="wall" d={floor + lines(plan.walls)} />
          <path className="barrier" d={lines(plan.barriers)} />
          {usual.map(({ room, at: [x, y] }) => (
            <path key={room} className="usual" d={`M${x},${y - 130}l130,130l-130,130l-130,-130Z`} />
          ))}
          {Object.entries(plan.labels)
            .filter(([name]) => !busy.has(name))
            .map(([name, at]) => {
              const [x, y] = LAYOUT[id].names[name] || at;
              return (
                <text key={name} className="name" x={x} y={y} dy=".35em">
                  {name}
                </text>
              );
            })}
          {dots.map(([x, y, n]) => (
            <circle key={`${x},${y}`} className="dot" cx={x} cy={y} r={95 * Math.sqrt(n)} />
          ))}
        </g>
        {rooms.map((r) => (
          <Plate key={`${id}${r.name}${r.weak}`} {...r} total={total} at={platePoint(id, r.name, r.weak, plan.labels)} picked={r.name === picked} focused={r.name === focused} onPick={onPick} />
        ))}
      </svg>
      <MapKey heat={!!heat} usual={usual.length > 0} barriers={plan.barriers.length > 0} kills={view === "kills"} />
    </section>
  );
}
