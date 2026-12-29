import { useEffect, useMemo, useState } from "react";
import { useZoom } from "../../hooks/useZoom.js";
import { WEAK, distinct, plural, setupMarks } from "../../lib/findings.js";
import { paint } from "../../lib/heat.js";
import { LAYOUT, mapBox, platePoint, plateSize, reach, settle, startOn } from "../../lib/mapLayout.js";
import MapKey from "./MapKey.jsx";
import Plate from "./Plate.jsx";
import ZoomButtons from "./ZoomButtons.jsx";
import "./MapView.css";

const line = (points, end = "") => `M${points.map((p) => p.join()).join(" ")}${end}`;
const lines = (list, end) => list.map((points) => line(points, end)).join("");

// Every map is drawn the same way up, defenders at the top, from the floor plan in scouting.json.
// Layers, bottom to top: floor, rooms (except in setup view), heat, turret view, boxes and ledges, walls, names, dots, number plates.
// Zooming in enlarges the floor and the heat. Text, dots and lines keep their size on screen, so close spots come apart.
export default function MapView({ id, plan, grid, view, within, many, found, picked, onPick, open, onOpen, spots = [], spot, onAim }) {
  const [focused, setFocused] = useState(null);
  const [near, setNear] = useState(null); // the room whose heat the pointer or the keyboard is on
  const heat = useMemo(() => found.heat && paint(found.heat), [found]);
  const box = useMemo(() => mapBox(plan.outline), [plan]);
  const { svg, view: at, viewBox, handlers, show, ...zoom } = useZoom(box);
  const still = ([x, y]) => `translate(${x} ${y}) scale(${1 / at.k})`;
  const plate = (name, weak) => platePoint(id, name, weak, plan.labels, frames.find((f) => f.name === name));
  const floor = lines(plan.outline, "Z");
  // The heat comes first. Markers wait behind "See more", one room at a time, and one turret view at a time.
  const frames = reach(found.usual || []);
  const setupMode = view === "setup";
  const { dots = [], total } = found;
  const selected = found.areas.find((a) => a.name === picked) || found.areas[0];
  // With every pro team together nearly every room has a round, so the map keeps to the picked room and those with 2% or more.
  const all = setupMode ? setupMarks(selected) : found.areas.map((a) => ({ name: a.name, n: distinct(a.rounds) })).map((r) => ({ ...r, weak: r.n < WEAK }));
  const rooms = many ? all.filter((r) => r.part || r.name === picked || r.n >= 0.02 * (setupMode ? distinct(selected.rounds) : total)) : all;
  const busy = new Set(rooms.map((r) => r.name));
  const textOf = (r) => (setupMode && (r.part || !r.weak) ? [r.name, ...r.lines] : null);
  const plates = settle(rooms.map((r) => ({
    at: plate(r.name, r.weak),
    size: plateSize(textOf(r) || [`${r.name} ${r.n}`], r.weak).map((s) => s / at.k),
  })));

  // A place chosen in the list may be outside a zoomed map.
  useEffect(() => {
    const room = rooms.find((r) => r.name === picked) || (setupMode && rooms.find((r) => r.lines.includes("Turret")));
    if (room && !open) show(plate(room.name, room.weak));
  }, [picked, view]);

  return (
    <section className="map" aria-label={`Map. ${startOn(id)}`}>
      <div className="canvas">
        <svg ref={svg} viewBox={viewBox} className={zoom.canOut ? "zoomed" : undefined} style={{ "--k": at.k }} {...handlers} role="group" aria-label={setupMode ? `${selected?.name}. ${rooms.map((r) => `${r.name}: ${r.lines.join(", ")}`).join(". ")}.` : "Rooms on the map. Choose one to see its rounds."}>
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
          {rooms.map((r) => setupMode ? (
            <path key={r.name} className={r.part || !r.weak ? "setup-area" : "swarm-area"} clipPath="url(#floor)"
              d={lines(plan.rooms[r.name] || [], "Z")} fillRule="evenodd" />
          ) : (
            <path
              key={r.name}
              className={heat ? "area under-heat" : "area"}
              clipPath="url(#floor)"
              d={lines(plan.rooms[r.name] || [], "Z")} fillRule="evenodd"
              role="button"
              tabIndex={0}
              aria-pressed={r.name === picked}
              aria-label={`${r.name}, ${r.n} of ${plural(total, "round")}${r.weak ? ", weak evidence" : ""}`}
              onClick={() => onPick(r.name)}
              onFocus={(e) => {
                if (!e.target.matches(":focus-visible")) return;
                setFocused(r.name);
                show(plate(r.name, r.weak));
              }}
              onBlur={() => setFocused(null)}
              onKeyDown={(e) => {
                if (e.key !== "Enter" && e.key !== " ") return;
                e.preventDefault();
                onPick(r.name);
              }}
            />
          ))}
          <g className="quiet">
            {heat && <image href={heat} x={found.heat.x} y={found.heat.y} width={found.heat.wide * grid} height={found.heat.high * grid} preserveAspectRatio="none" clipPath="url(#floor)" />}
            {spot?.sees?.length > 0 && <path className="sight" d={lines([spot.view], "Z")} />}
            <path className="box" d={lines(plan.boxes, "Z") + lines(plan.ledges)} />
            <path className="wall" d={floor + lines(plan.walls)} />
            <path className="barrier" d={lines(plan.barriers)} />
            {Object.entries(plan.labels)
              .filter(([name]) => !busy.has(name))
              .map(([name, point]) => (
                <text key={name} className="name" transform={still(LAYOUT[id]?.names[name] || point)} dy=".35em">
                  {name}
                </text>
              ))}
            {dots.map(([x, y, n]) => (
              <circle key={`${x},${y}`} className="dot" transform={still([x, y])} r={95 * Math.sqrt(n)} />
            ))}
          </g>
          {frames.map(({ name, x, y, width, height }) => (
            <rect
              key={name}
              className="more"
              x={x}
              y={y}
              width={width}
              height={height}
              role="button"
              tabIndex={0}
              aria-expanded={open && name === picked}
              aria-label={`See ${open && name === picked ? "less" : "more"}: likely spots in ${name}`}
              onPointerEnter={() => setNear(name)}
              onPointerLeave={() => setNear(null)}
              onFocus={(e) => e.target.matches(":focus-visible") && setNear(name)}
              onBlur={() => setNear(null)}
              onClick={() => onOpen(name, !(open && name === picked))}
              onKeyDown={(e) => {
                if (e.key !== "Enter" && e.key !== " ") return;
                e.preventDefault();
                onOpen(name, !(open && name === picked));
              }}
            />
          ))}
          {spots.map((u) => (
            <g key={u.at} className={u === spot ? "spot aimed" : "spot"} role="button" tabIndex={0} aria-pressed={u === spot} aria-label={`Likely spot in ${u.room}, ${u.rounds} rounds`} onPointerEnter={() => onAim(u)} onFocus={() => onAim(u)} onClick={() => onAim(u)}>
              <circle className="margin" cx={u.at[0]} cy={u.at[1]} r={within} />
              <path className={u.rounds < WEAK ? "usual weak" : "usual"} transform={still(u.at)} d="M0,-130l130,130l-130,130l-130,-130Z" />
            </g>
          ))}
          {rooms.map((r, i) => (
            <g key={`${id}${r.name}${r.weak}`} transform={still(plates[i])}>
              <Plate {...r} textLines={textOf(r)} interactive={!setupMode}
                picked={setupMode ? !r.weak : r.name === picked} focused={r.name === focused} onPick={onPick} />
            </g>
          ))}
          {frames.filter((f) => f.name === near || f.name === picked).map(({ name, x, y, width, height }) => (
            <g key={name} className={name === near ? "tag" : "tag waiting"} aria-hidden="true" transform={still([x + width / 2, y + height])}
              onPointerEnter={() => setNear(name)} onPointerLeave={() => setNear(null)} onClick={() => onOpen(name, !(open && name === picked))}>
              <rect />
              <text dy="1.1em">{open && name === picked ? "See less" : "See more"}</text>
            </g>
          ))}
        </svg>
        <p className="hint">Scroll to zoom, drag to move{frames.length > 0 && ", point at the heat to see more"}</p>
        <ZoomButtons k={at.k} {...zoom} />
      </div>
      <MapKey start={startOn(id)} empty={!found.areas.length} heat={!!heat} usual={spots.length > 0} weakSpot={spots.some((u) => u.rounds < WEAK)} sight={spot?.sees?.length > 0} barriers={plan.barriers.length > 0} kills={view === "kills"} setup={setupMode} />
    </section>
  );
}
