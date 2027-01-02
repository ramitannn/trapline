import { useEffect, useMemo, useState } from "react";
import { useZoom } from "../../hooks/useZoom.js";
import { WEAK, distinct, plural, setupMarks, targets } from "../../lib/findings.js";
import { paint } from "../../lib/heat.js";
import { joinDots, killDots, labelPoint, mapBox, onScreen, reach, routeName, siteLetters, startOn } from "../../lib/mapLayout.js";
import { isKills, isSetup, isStarts, utilityOf } from "../../lib/tools.js";
import { lasts, momentOf, whereAt } from "../../lib/playback.js";
import MapKey from "./MapKey.jsx";
import Playback from "./Playback.jsx";
import Replay from "./Replay.jsx";
import ZoomButtons from "./ZoomButtons.jsx";
import "./MapView.css";

const MOVED = 50; // cm. A shot line shifted by more than this to clear a wall is drawn dotted
const FLASH = 5; // seconds a kill's line stays while the rounds play
const JOIN = 300; // cm on the whole map. Closer start spots share one numbered circle, and zooming in parts them
const line = (points, end = "") => `M${points.map((p) => p.join()).join(" ")}${end}`;
const lines = (list, end) => list.map((points) => line(points, end)).join("");

const Rect = ({ sides: [a, b, c, d], className }) => <rect className={className} x={a} y={b} width={c - a} height={d - b} />;

// Every map is drawn the same way up, defenders at the top, from the floor plan in scouting.json.
// Layers, bottom to top: teleporters and ziplines, floor, rooms, plant sites, blocks, site letters, heat, turret view, tunnels, boxes and ledges, walls, shots, dots, pointers, markers, label.
// At rest the map names only the sites. A room shows its shape and its label while it is pointed at, or once chosen.
// Zooming in enlarges the floor and the heat. Text, dots and lines keep their size on screen, so close spots come apart.
export default function MapView({ id, plan, grid, view, within, many, found, picked, chosen, onPick, open, onOpen, spots = [], spot, onAim, replay, onClose }) {
  const [near, setNear] = useState(null); // the room the pointer or the keyboard is on
  const [shown, setShown] = useState(null); // the kill dot whose lines show
  const [time, setTime] = useState(null); // seconds after the barriers drop, or null for every kill at once
  useEffect(() => setTime(replay ? 0 : null), [found, replay?.round]);
  const now = replay && momentOf(replay.round, time ?? 0);
  const alive = (own) => now.players.filter((p) => p.own === own).length;
  const heat = useMemo(() => found.heat && paint(found.heat), [found]);
  const box = useMemo(() => mapBox([...plan.outline, ...(plan.routes || [])]), [plan]);
  const { svg, view: at, viewBox, handlers, show, ...zoom } = useZoom(box);
  const still = ([x, y]) => `translate(${x} ${y}) scale(${1 / at.k})`;
  const big = matchMedia("(max-width: 600px)").matches ? 1.7 : 1; // the map is small on a phone, so its numbers grow
  const floor = lines(plan.outline, "Z");
  // Markers wait behind a click on their room, one room at a time, and one turret view at a time.
  const boxes = reach(found.usual || []);
  const setupMode = isSetup(view);
  const { dots = [], total } = found;
  const selected = found.areas.find((a) => a.name === picked) || found.areas[0];
  // With every pro team together nearly every room has a swarm or a cage, so a setup tints only those in 2% of its rounds or more.
  const marks = setupMode ? setupMarks(selected).filter((r) => r.part || !many || r.n >= 0.02 * distinct(selected.rounds)) : [];
  const counts = setupMode ? {} : Object.fromEntries(found.areas.map((a) => [a.name, distinct(a.rounds)]));

  // The label's lines: the room, the utility, how often it was there, and what a click does. A weapon's label has no utility line.
  const textOf = (name) => {
    const n = counts[name];
    const mark = marks.find((r) => r.name === name);
    if (mark) return [name, ...mark.lines];
    if (!n) return [name];
    if (watcher && name === near) return [name, `Started here ${plural(watcher[2], "time")}`, watcher[3].to && `Likely watching ${watcher[3].to}`, watcher[3].to && `${watcher[3].shots} of ${watcher[3].of} pro ${view === "ultStart" ? "Operator " : ""}shots${watcher[3].of < WEAK ? ", weak" : ""}`].filter(Boolean);
    const more = boxes.some((b) => b.name === name) && (open && name === picked ? "See less" : "See more");
    const hits = open && name === picked && spot?.hits?.[1] > 0 && `${spot.hits[0]} of ${spot.hits[1]} hits in view${spot.hits[1] < WEAK ? ", weak" : ""}`;
    const way = long && open && name === picked && spot && `This wall: ${plural(spot.rounds, "round")}${spot.rounds < WEAK ? ", weak" : ""}`;
    return [name, utilityOf(view), `${n} of ${plural(total, "round")}${n < WEAK ? ", weak" : ""}`, hits, way, more].filter(Boolean);
  };
  // Start spots, close ones joined. The likely view shows only for the one pointed at.
  const starts = isStarts(view) ? joinDots(dots, (JOIN * big) / at.k) : [];
  const watcher = starts.find((d) => `${d.slice(0, 2)}` === shown);
  const named = near || (chosen && !setupMode ? picked : null);
  // A setup's own two rooms keep their labels: which gadget is where is the answer.
  const seen = [at.x, at.y, at.x + box[2] / at.k, at.y + box[3] / at.k];
  const labels = (named ? [named] : marks.filter((r) => r.part).map((r) => r.name)).filter((name) => onScreen(plan.rooms[name], seen));
  const wires = spots.filter((u) => u.wire).reverse(); // the busiest is drawn on top
  const busiest = wires.at(-1)?.rounds;
  const long = view === "screenPlaced"; // a Toxic Screen runs on past walls, so only its part over floor is drawn, only its start is marked, and one shows at a time
  // A kill's view and the line to its victim show only for the dot pointed at, or just after it happens while the rounds play.
  const all = useMemo(() => killDots(found), [found]);
  const kills = time === null ? all : all.map((k) => ({ ...k, shots: k.shots.filter((s) => s[6] <= time) })).filter((k) => k.shots.length);
  const aimed = kills.find((k) => k.dot === shown);
  const whole = kills.flatMap((k) => k.shots.filter((s) => k.dot === shown || (time !== null && time - s[6] < FLASH)));
  const players = time === null ? [] : (found.tracks || []).map((t) => whereAt(t, time)).filter(Boolean);
  const choose = (name) => (boxes.some((b) => b.name === name) ? onOpen(name, !(open && name === picked)) : onPick(name));

  // A place chosen in the list may be outside a zoomed map.
  useEffect(() => {
    if (plan.labels[picked] && !open) show(plan.labels[picked]);
  }, [picked, view]);

  return (
    <section className="map" aria-label={`Map. ${startOn(id)}`}>
      <div className="canvas">
        <svg ref={svg} viewBox={viewBox} className={zoom.canOut ? "zoomed" : undefined} style={{ "--k": at.k }} {...handlers} role="group" aria-label={setupMode ? `${selected?.name}. ${marks.map((r) => `${r.name}, ${r.lines.join(", ")}`).join(". ")}.` : "Rooms on the map. Choose one to see its rounds."}>
          <defs>
            <clipPath id="floor">
              <path d={floor} clipRule="evenodd" />
            </clipPath>
            <marker id="arrow" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="4" markerHeight="4" orient="auto">
              <path d="M0 0L10 5L0 10Z" />
            </marker>
          </defs>
          {plan.routes?.map((r) => <path key={r} className="route" d={line(r)} markerEnd="url(#arrow)" />)}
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
            {plan.sites.map((r) => <Rect key={r} className="site" sides={r} />)}
            {plan.blocks?.length > 0 && <path className="block" d={lines(plan.blocks, "Z")} />}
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
            {plan.windows?.map((r) => <Rect key={r} className="window" sides={r} />)}
            <path className="barrier" d={lines(plan.barriers)} />
            {whole.map(([x, y, toX, toY, , moved], i) => (
              <g key={i} className={moved === null || moved > MOVED ? "shot moved" : "shot"}>
                <path d={`M${x} ${y}L${toX} ${toY}`} />
                <path className="cross" transform={still([toX, toY])} d="M-75-75L75 75M75-75L-75 75" />
              </g>
            ))}
            {[watcher?.[3].view, ...(aimed?.shots || []).map((s) => s[7])].filter(Boolean).map((view, i) => (
              <path key={i} className="sight" d={lines([view], "Z")} />
            ))}
            {(time === null ? dots : kills.map((k) => [k.dot[0], k.dot[1], k.shots.length])).map(([x, y, n]) => isKills(view) && (
              <circle key={`${x},${y}`} className="dot" transform={still([x, y])} r={95 * Math.sqrt(n)} />
            ))}
            {players.map(({ at, sure, trail }, i) => (
              <g key={i} className={sure ? "player" : "player lost"}>
                <path d={line(trail)} />
                <circle transform={still(at)} r="95" />
              </g>
            ))}
          </g>
          {replay && <Replay round={replay.round} time={time ?? 0} still={still} />}
          {starts.map(([x, y, n, { room, to }]) => {
            const on = () => (setShown(`${[x, y]}`), setNear(room));
            const off = () => (setShown(null), setNear(null));
            return (
              <g key={`${x},${y}`} className="count" transform={`${still([x, y])} scale(${big})`} role="button" tabIndex={0} aria-label={`${room}, started here ${plural(n, "time")}${to ? `, likely watching ${to}` : ""}`} onPointerEnter={on} onPointerLeave={(e) => e.pointerType === "mouse" && off()} onFocus={on} onBlur={off} onClick={() => choose(room)} onKeyDown={(e) => {
                if (e.key !== "Enter" && e.key !== " ") return;
                e.preventDefault();
                choose(room);
              }}>
                <circle r="165" />
                <text dy=".35em">{n}</text>
              </g>
            );
          })}
          {kills.map(({ dot, room, shots }) => {
            const on = () => (setShown(dot), setNear(room));
            const off = () => (setShown(null), setNear(null));
            return (
              <g key={dot} className="kill" role="button" tabIndex={0} aria-label={`${plural(shots.length, "kill")} from ${room}, shot towards ${targets(shots)}`} onPointerEnter={on} onPointerLeave={(e) => e.pointerType === "mouse" && off()} onFocus={on} onBlur={off} onClick={() => choose(room)} onKeyDown={(e) => {
                if (e.key !== "Enter" && e.key !== " ") return;
                e.preventDefault();
                choose(room);
              }}>
                <circle className="hit" transform={still(dot)} r={110 * Math.sqrt(dot[2])} />
              </g>
            );
          })}
          {wires.map((u) => (
            <g key={u.wire} className={["spot wire", long && "gas", u === spot && "aimed", u.rounds < WEAK && "weak"].filter(Boolean).join(" ")} style={{ "--wide": 38 + 37 * Math.sqrt(u.rounds / busiest) }} role="button" tabIndex={0} aria-pressed={u === spot} aria-label={`Likely ${utilityOf(view)} in ${u.room}, ${u.rounds} rounds`} onPointerEnter={() => onAim(u)} onFocus={() => onAim(u)} onClick={() => onAim(u)}>
              {["hit", "edge", "thread"].map((part) => <path key={part} className={part} d={line(u.wire)} clipPath={long ? "url(#floor)" : undefined} />)}
              {(long ? [u.at] : u.wire).map((end) => <circle key={end} transform={still(end)} r={long ? 105 : 70} />)}
            </g>
          ))}
          {spots.filter((u) => !u.wire).map((u) => (
            <g key={u.at} className={u === spot ? "spot aimed" : "spot"} role="button" tabIndex={0} aria-pressed={u === spot} aria-label={`${view === "anchor" ? "Common" : "Likely"} spot in ${u.room}, ${u.rounds} rounds`} onPointerEnter={() => onAim(u)} onFocus={() => onAim(u)} onClick={() => onAim(u)}>
              <circle className="margin" cx={u.at[0]} cy={u.at[1]} r={within} />
              <circle className={u.rounds < WEAK ? "usual weak" : "usual"} transform={still(u.at)} r="105" />
            </g>
          ))}
          {labels.map((name) => {
            // on a phone two resting labels of three lines run into each other, and the panel gives their count
            const text = named ? textOf(name) : [name, ...marks.find((r) => r.name === name).rest].slice(0, big > 1 ? 2 : 3);
            const grown = big > 1 ? 440 / 280 : 1; // MapView.css sets both text sizes
            const wide = Math.max(...text.map((l) => l.length)) * 90 * grown / at.k;
            const on = aimed?.dot || watcher; // the label sits above the spot pointed at, as most shots go down the map
            const spotBox = setupMode ? null : on && name === near ? { x: on[0], y: on[1] - 250 / at.k, width: 0 } : boxes.find((b) => b.name === name);
            return (
              <text key={name} className="label" aria-hidden="true" transform={still(labelPoint(plan.labels[name], spotBox, seen, wide, (text.length * 170 * grown) / at.k))}>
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
      {replay && <Playback time={time ?? 0} end={Math.ceil(replay.round.end)} title={replay.title} speed={2} going={`${alive(true)} against ${alive(false)} alive${now.plant ? ", bomb planted" : ""}.`} last={{ name: "Close replay", act: onClose }} onTime={setTime} />}
      {found.tracks?.length > 0 && <Playback time={time} end={lasts(found)} speed={4} last={{ name: "All kills", on: time === null, act: () => setTime(null) }} going={`${players.length} of ${found.tracks.length} Operator players still alive in their round.`} onTime={setTime} />}
      <MapKey replay={!!replay} start={startOn(id)} empty={!found.areas.length} heat={!!heat} usual={spots.some((u) => !u.wire)} gas={long && wires.length > 0} wires={!long && wires.some((u) => u.rounds >= WEAK)} wireName={utilityOf(view)} weakWire={!long && wires.some((u) => u.rounds < WEAK)} weakSpot={spots.some((u) => !u.wire && u.rounds < WEAK)} sight={spot?.sees?.length > 0} watch={starts.some((d) => d[3].view)} playing={players.length > 0} tunnels={plan.tunnels?.length > 0} windows={plan.windows?.length > 0} route={plan.routes?.length > 0 && routeName(id)} barriers={plan.barriers.length > 0} kills={isKills(view) && (view === "ult" ? "Kill with Chamber's ult" : "Operator kill")} shots={kills.length > 0} movedShot={whole.some((s) => s[5] === null || s[5] > MOVED)} setup={setupMode} />
    </section>
  );
}
