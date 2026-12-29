import { useRef, useState } from "react";
import Counters from "./components/Counters/Counters.jsx";
import Evidence from "./components/Evidence/Evidence.jsx";
import Filters from "./components/Filters/Filters.jsx";
import Header from "./components/Header/Header.jsx";
import MapView from "./components/MapView/MapView.jsx";
import Notes from "./components/Notes/Notes.jsx";
import Places from "./components/Places/Places.jsx";
import Summary from "./components/Summary/Summary.jsx";
import { useData } from "./hooks/useData.js";
import { spotsIn } from "./lib/findings.js";
import { countersFor } from "./lib/counters.js";
import { resolve, toolsOn } from "./lib/tools.js";
import "./App.css";

const NOTHING = { total: 0, areas: [] };

// Every finding reads in the same order: the question, the answer, the map, the places, then the rounds that prove it.
// What the coach asked for lives here; resolve() turns it into something the chosen map has.
export default function App() {
  const [asked, setAsked] = useState({ map: "haven" });
  const proof = useRef(null);
  const { data, error: noData } = useData("scouting");
  const sourceMap = data?.maps[asked.map];
  const own = sourceMap && toolsOn(sourceMap.views).length > 0;
  const pros = sourceMap?.pros > 0 && (asked.pros || !own);
  const { data: proMap, error: noPros } = useData(pros && `pros/${asked.map}`);

  if (noData || noPros)
    return (
      <main className="page">
        <h1>The scouting data did not load</h1>
        <p>Run python analysis/export_web.py in the project folder, then reload this page.</p>
      </main>
    );
  if (!data) return <main className="page" aria-busy="true">Loading the scouting data</main>;

  const all = pros ? { ...sourceMap, ...proMap } : sourceMap;
  const map = asked.fullBuys ? { ...all, ...all.fullBuys, fullBuysOnly: true } : all;
  // A new question starts at its own top place, not at the last one read.
  const ask = (change) => setAsked((was) => ({ ...was, place: null, more: false, ...change }));
  const header = <Header team={data.team} maps={data.maps} map={asked.map} onMap={(id) => setAsked((was) => ({ map: id, fullBuys: was.fullBuys, pros: was.pros }))}
    pros={pros} canPick={own && sourceMap.pros > 0} onTeam={(id) => ask({ pros: id, player: null })} fullBuys={asked.fullBuys} onRounds={(fullBuys) => ask({ fullBuys })} />;
  const waiting = pros && !proMap;
  if (waiting || !toolsOn(map.views).length)
    return (
      <main className="page">
        {header}
        <div className="board">
          <section className="summary" aria-busy={waiting}>
            <p className="headline" role="status">{waiting ? "Loading every pro team's rounds" : asked.fullBuys && (own || pros) ? "No full buy rounds to show here." : "No rounds to show on this map."}</p>
            {!waiting && !own && !pros && <p className="soft">{data.team} have no Operator rounds here, and no pro team in the data defended with Killjoy. The floor plan is ready for when they do.{!map.plan.barriers.length && " Its barriers are not drawn yet: too few matches were played here to find them."}</p>}
          </section>
          <MapView key={asked.map} id={asked.map} plan={map.plan} grid={data.grid} found={NOTHING} />
        </div>
      </main>
    );
  const now = resolve(map.views, asked);
  const { mode, player, found } = now;
  const picked = found.areas.find((a) => a.name === asked.place) || found.areas[0];
  const { spots, spot } = spotsIn(asked.more ? found : {}, picked?.name, asked.aimed);

  const show = (change) => {
    setAsked((was) => ({ ...was, ...change }));
    const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
    proof.current?.scrollIntoView({ block: "nearest", behavior: calm ? "auto" : "smooth" });
  };
  const pick = (place) => show({ place, more: false });

  return (
    <main className="page">
      {header}
      <div className="board">
        <Filters now={now} of={map.of} onAsk={ask} />
        <Summary view={mode.view} estimated={mode.estimated} margin={mode.margin} player={player} found={found} map={map} />
        <MapView key={`${asked.map}${pros}`} id={asked.map} plan={map.plan} grid={data.grid} view={mode.view} within={mode.within} many={pros} found={found} picked={picked?.name} chosen={!!asked.place} onPick={pick} open={!!asked.more} onOpen={(place, more) => setAsked((was) => ({ ...was, place, more }))} spots={spots} spot={spot} onAim={(aimed) => setAsked((was) => ({ ...was, aimed }))} />
        <Places mode={mode} found={found} picked={picked?.name} onPick={pick} />
        <Evidence ref={proof} view={mode.view} found={found} group={picked} spots={spots} spot={spot} matches={map.matches} />
      </div>
      <Counters cards={pros ? [] : countersFor(asked.map, map.views)} onOpen={({ tool, view, player, place }) => show({ tool, view, player, place, time: null, more: false })} />
      <Notes id={asked.map} tool={now.tool} view={mode.view} player={player} map={map} />
    </main>
  );
}
