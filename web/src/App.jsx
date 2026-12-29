import { useRef, useState } from "react";
import Counters from "./components/Counters/Counters.jsx";
import Evidence from "./components/Evidence/Evidence.jsx";
import Filters from "./components/Filters/Filters.jsx";
import Header from "./components/Header/Header.jsx";
import MapView from "./components/MapView/MapView.jsx";
import Notes from "./components/Notes/Notes.jsx";
import Places from "./components/Places/Places.jsx";
import Summary from "./components/Summary/Summary.jsx";
import { useScouting } from "./hooks/useScouting.js";
import { countersFor } from "./lib/counters.js";
import { resolve } from "./lib/tools.js";
import "./App.css";

// Every finding reads in the same order: the question, the answer, the map, the places, then the rounds that prove it.
// What the coach asked for lives here; resolve() turns it into something the chosen map has.
export default function App() {
  const { data, error } = useScouting();
  const [asked, setAsked] = useState({ map: "haven" });
  const proof = useRef(null);

  if (error)
    return (
      <main className="page">
        <h1>The scouting data did not load</h1>
        <p>Run python analysis/export_web.py in the project folder, then reload this page.</p>
      </main>
    );
  if (!data) return <main className="page" aria-busy="true">Loading the scouting data</main>;

  const sourceMap = data.maps[asked.map];
  const map = asked.fullBuys ? { ...sourceMap, ...sourceMap.fullBuys, fullBuysOnly: true } : sourceMap;
  const now = resolve(map.views, asked);
  const { mode, player, found } = now;
  const picked = found.areas.find((a) => a.name === asked.place) || found.areas[0];

  // A new question starts at its own top place, not at the last one read.
  const ask = (change) => setAsked((was) => ({ ...was, place: null, ...change }));
  const show = (change) => {
    setAsked((was) => ({ ...was, ...change }));
    const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
    proof.current?.scrollIntoView({ block: "nearest", behavior: calm ? "auto" : "smooth" });
  };
  const pick = (place) => show({ place });

  return (
    <main className="page">
      <Header team={data.team} maps={Object.keys(data.maps)} map={asked.map} onMap={(id) => setAsked((was) => ({ map: id, fullBuys: was.fullBuys }))} fullBuys={asked.fullBuys} onRounds={(fullBuys) => ask({ fullBuys })} />
      <div className="board">
        <Filters now={now} onAsk={ask} />
        <Summary view={mode.view} estimated={mode.estimated} margin={mode.margin} player={player} found={found} map={map} />
        <MapView key={asked.map} id={asked.map} plan={map.plan} grid={data.grid} view={mode.view} within={mode.within} found={found} picked={picked?.name} onPick={pick} />
        <Places mode={mode} found={found} picked={picked?.name} onPick={pick} />
        <Evidence ref={proof} view={mode.view} found={found} group={picked} matches={map.matches} />
      </div>
      <Counters cards={countersFor(asked.map, map.views)} onOpen={({ tool, view, player, place }) => show({ tool, view, player, place, time: null })} />
      <Notes tool={now.tool} view={mode.view} player={player} map={map} />
    </main>
  );
}
