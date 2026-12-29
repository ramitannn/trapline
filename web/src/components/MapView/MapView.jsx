import { useEffect, useMemo, useState } from "react";
import { useZoom } from "../../hooks/useZoom.js";
import { WEAK, distinct, plural, setupMarks } from "../../lib/findings.js";
import { paint } from "../../lib/heat.js";
import { labelPoint, mapBox, reach, siteLetters, startOn } from "../../lib/mapLayout.js";
import MapKey from "./MapKey.jsx";
import ZoomButtons from "./ZoomButtons.jsx";
import "./MapView.css";

const MOVED = 50; // cm. A shot line shifted by more than this to clear a wall is drawn dashed
const line = (points, end = "") => `M${points.map((p) => p.join()).join(" ")}${end}`;
const lines = (list, end) => list.map((points) => line(points, end)).join("");

// Every map is drawn the same way up, defenders at the top, from the floor plan in scouting.json.
// Layers, bottom to top: floor, rooms, plant sites and their letters, heat, turret view, tunnels, boxes and ledges, walls, shots, dots, markers, label.
// At rest the map names only the sites. A room shows its shape and its label while it is pointed at, or once chosen.
// Zooming in enlarges the floor and the heat. Text, dots and lines keep their size on screen, so close spots come apart.
export default function MapView({ id, plan, grid, view, within, many, found, picked, chosen, onPick, open, onOpen, spots = [], spot, onAim }) {
  const [near, setNear] = useState(null); // the room the pointer or the keyboard is on
  const heat = useMemo(() => found.heat && paint(found.heat), [found]);
  const box = useMemo(() => mapBox(plan.outline), [plan]);
  const { svg, view: at, viewBox, handlers, show, ...zoom } = useZoom(box);
  const still = ([x, y]) => `translate(${x} ${y}) scale(${1 / at.k})`;
  const floor = lines(plan.outline, "Z");
  // Markers wait behind a click on their room, one room at a time, and one turret view at a time.
  const boxes = reach(found.usual || []);
  const setupMode = view === "setup";
  const { dots = [], total } = found;
  const selected = found.areas.find((a) => a.name === picked) || found.areas[0];
  // With every pro team together nearly every room has a swarm, so a setup tints only those in 2% of its rounds or more.
  const marks = setupMode ? setupMarks(selected).filter((r) => r.part || !many || r.n >= 0.02 * distinct(selected.rounds)) : [];
  const counts = setupMode ? {} : Object.fromEntries(found.areas.map((a) => [a.name, distinct(a.rounds)]));

  // The label's lines: the room, what was found in it, and what a click does.
  const textOf = (name) => {
    const n = counts[name];
    const mark = marks.find((r) => r.name === name);
    if (mark) return [name, ...mark.lines];
    if (!n) return [name];
    const more = boxes.some((b) => b.name === name) && (open && name === picked ? "See less" : "See more");
    return [name, `${n} of ${plural(total, "round")}${n < WEAK ? ", weak" : ""}`, more].filter(Boolean);
  };
  const named = near || (chosen && !setupMode ? picked : null);
  // A setup's own two rooms keep their labels: which gadget is where is the answer.
  const labels = named ? [named] : marks.filter((r) => r.part).map((r) => r.name);
  // Every kill gets a pointer. The whole line to the victim shows for one room at a time.
  const shots = found.areas.flatMap((a) => (a.shots || []).map((s) => ({ s, whole: a.name === named })));
  const choose = (name) => (boxes.some((b) => b.name === name) ? onOpen(name, !(open && name === picked)) : onPick(name));

  // A place chosen in the list may be outside a zoomed map.
  useEffect(() => {
    if (plan.labels[picked] && !open) show(plan.labels[picked]);
  }, [picked, view]);

  return (
    <section className="map" aria-label={`Map. ${startOn(id)}`}>
      <div className="canvas">
        <svg ref={svg} viewBox={viewBox} className={zoom.canOut ? "zoomed" : undefined} style={{ "--k": at.k }} {...handlers} role="group" aria-label={setupMode ? `${selected?.name}. ${marks.map((r) => `${r.name}: ${r.lines.join(", ")}`).join(". ")}.` : "Rooms on the map. Choose one to see its rounds."}>
          <defs>
            <clipPath id="floor">
              <path d={floor} clipRule="evenodd" />
            </clipPath>
          </defs>
          <path className="floor" d={floor} fillRule="evenodd" />
          {Object.entries(plan.rooms).map(([name, shape]) => {
            const mark = marks.find((r) => r.name === name);
            const state = ["area", heat && "under-heat", mark && (mark.part || !mark.weak) && "setup-area", name === near && "near"].filter(Boolean).join(" ");
            const act = counts[name] && {
              role: "button",
              tabIndex: 0,
              "aria-pressed": name === picked,
              "aria-label": textOf(name).join(", "),
              onClick: () => choose(name),
              onFocus: (e) => {
                if (!e.target.matches(":focus-visible")) return;
                setNear(name);
                show(plan.labels[name]);
              },
              onBlur: () => setNear(null),
              onKeyDown: (e) => {
                if (e.key !== "Enter" && e.key !== " ") return;
                e.preventDefault();
                choose(name);
              },
            };
            return <path key={name} className={state} clipPath="url(#floor)" d={lines(shape, "Z")} fillRule="evenodd" onPointerEnter={() => setNear(name)} onPointerLeave={() => setNear(null)} {...act} />;
          })}
          <g className="quiet" clipPath="url(#floor)">
            {plan.sites.map(([a, b, c, d]) => (
              <rect key={a} className="site" x={a} y={b} width={c - a} height={d - b} />
            ))}
          </g>
          {siteLetters(plan).map(({ letter, at }) => (
            <text key={letter} className="letter" transform={still(at)} dy=".35em">
              {letter}
            </text>
          ))}
          <g className="quiet">
            {heat && <image href={heat} x={found.heat.x} y={found.heat.y} width={found.heat.wide * grid} height={found.heat.high * grid} preserveAspectRatio="none" clipPath="url(#floor)" />}
            {spot?.sees?.length > 0 && <path className="sight" d={lines([spot.view], "Z")} />}
            {plan.tunnels?.length > 0 && <path className="tunnel" d={lines(plan.tunnels, "Z")} />}
            <path className="box" d={lines(plan.boxes, "Z") + lines(plan.ledges)} />
            <path className="wall" d={floor + lines(plan.walls)} />
            <path className="barrier" d={lines(plan.barriers)} />
            {shots.filter((shot) => shot.whole).map(({ s: [x, y, toX, toY, , moved] }, i) => (
              <g key={i} className={moved === null || moved > MOVED ? "shot moved" : "shot"}>
                <path d={`M${x} ${y}L${toX} ${toY}`} />
                <circle transform={still([toX, toY])} r="60" />
              </g>
            ))}
            {shots.map(({ s: [x, y, toX, toY] }, i) => (
              <path key={i} className="pointer" transform={`${still([x, y])} rotate(${(Math.atan2(toY - y, toX - x) * 180) / Math.PI})`} d="M60-85L290 0L60 85Z" />
            ))}
            {dots.map(([x, y, n]) => (
              <circle key={`${x},${y}`} className="dot" transform={still([x, y])} r={95 * Math.sqrt(n)} />
            ))}
          </g>
          {spots.map((u) => (
            <g key={u.at} className={u === spot ? "spot aimed" : "spot"} role="button" tabIndex={0} aria-pressed={u === spot} aria-label={`Likely spot in ${u.room}, ${u.rounds} rounds`} onPointerEnter={() => onAim(u)} onFocus={() => onAim(u)} onClick={() => onAim(u)}>
              <circle className="margin" cx={u.at[0]} cy={u.at[1]} r={within} />
              <path className={u.rounds < WEAK ? "usual weak" : "usual"} transform={still(u.at)} d="M0,-130l130,130l-130,130l-130,-130Z" />
            </g>
          ))}
          {labels.map((name) => {
            const text = named ? textOf(name) : textOf(name).filter((l) => !l.startsWith("Swarm"));
            const wide = Math.max(...text.map((l) => l.length)) * 80 / at.k;
            const spotBox = setupMode ? null : boxes.find((b) => b.name === name);
            const seen = [at.x, at.y, at.x + box[2] / at.k, at.y + box[3] / at.k];
            return (
              <text key={name} className="label" aria-hidden="true" transform={still(labelPoint(plan.labels[name], spotBox, seen, wide, (text.length * 170) / at.k))}>
                {text.map((l, i) => (
                  <tspan key={l} x="0" dy={i ? "1.15em" : `${0.35 - 0.575 * (text.length - 1)}em`} className={l.startsWith("See ") ? "act" : undefined}>
                    {l}
                  </tspan>
                ))}
              </text>
            );
          })}
        </svg>
        <p className="hint">Scroll to zoom, drag to move, point at a room to see its name</p>
        <ZoomButtons k={at.k} {...zoom} />
      </div>
      <MapKey start={startOn(id)} empty={!found.areas.length} heat={!!heat} usual={spots.length > 0} weakSpot={spots.some((u) => u.rounds < WEAK)} sight={spot?.sees?.length > 0} tunnels={plan.tunnels?.length > 0} barriers={plan.barriers.length > 0} kills={view === "kills"} shots={shots.length > 0} movedShot={shots.some(({ s, whole }) => whole && (s[5] === null || s[5] > MOVED))} setup={setupMode} />
    </section>
  );
}
