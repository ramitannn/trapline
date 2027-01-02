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
import { day, spotsIn } from "./lib/findings.js";
import { countersFor } from "./lib/counters.js";
import { ANY_TIME, ROUNDS, SETUP_OF, resolve, toolsOn } from "./lib/tools.js";
import "./App.css";

const NOTHING = { total: 0, areas: [] };

// Every finding reads in the same order: the question, the answer, the map, the places, then the rounds that prove it.
// What the coach asked for lives here; resolve() turns it into something the chosen map has.
export default function App() {
  const [asked, setAsked] = useState({ map: "haven" });
  const [tab, setTab] = useState("answer"); // the part of the right panel in view on a wide screen; narrow ones show all of it
  const proof = useRef(null);
  const board = useRef(null);
  const { data, error: noData } = useData("scouting");
  const sourceMap = data?.maps[asked.map];
  const team = data?.teams.find((t) => t.id === asked.team);
  const own = sourceMap && !team && toolsOn(sourceMap.views).length > 0;
  const pros = !team && sourceMap?.pros > 0 && (asked.team === "pros" || !own);
  const { data: more, error: noMore } = useData(team ? `teams/${team.id}` : pros && `pros/${asked.map}`);

  const played = asked.replay && sourceMap?.matches[asked.replay.match];
  const { data: rounds, error: noReplay } = useData(played && `replays/${played.series}-${asked.map}`);

  if (noData || noMore)
    return (
      <main className="page">
        <h1>The scouting data did not load</h1>
        <p>Run python analysis/export_web.py in the project folder, then reload this page.</p>
      </main>
    );
  if (!data) return <main className="page" aria-busy="true">Loading the scouting data</main>;

  const all = { ...sourceMap, ...(team ? { views: {}, ...Object.fromEntries(ROUNDS.map((r) => [r.id, null])), ...more?.maps[asked.map] } : more), team: team?.name || data.team, year: team?.year };
  const only = ROUNDS.find((r) => r.id === asked.rounds)?.one;
  const chosen = only ? { ...all, ...(all[asked.rounds] || { views: {} }), only } : all;
  // A new question starts at its own top place, not at the last one read.
  const ask = (change) => setAsked((was) => ({ ...was, place: null, more: false, replay: null, ...change }));
  const header = <Header own={data.team} teams={data.teams} maps={data.maps} map={asked.map} onMap={(id) => setAsked((was) => ({ map: id, rounds: was.rounds, team: was.team }))}
    team={team || (pros ? "pros" : null)} onTeam={(id) => ask({ team: id, player: null })} rounds={asked.rounds} onRounds={(rounds) => ask({ rounds })} />;
  const waiting = (team || pros) && !more;
  if (waiting || !toolsOn(chosen.views).length)
    return (
      <main className="page">
        {header}
        <div className="board">
          <section className="summary" aria-busy={waiting}>
            <p className="headline" role="status">{waiting ? `Loading ${team ? team.name : "every pro team"}'s rounds` : only && toolsOn(all.views).length ? `No ${only} rounds to show here.` : "No rounds to show on this map."}</p>
            {!waiting && team && !toolsOn(all.views).length && <p className="soft">{team.name} had no defence rounds with Killjoy, Cypher, Chamber, Vyse, Viper or an Operator here in {team.year}. Choose another map: the Map menu shows how many rounds each one has.</p>}
            {!waiting && !team && !own && !pros && <p className="soft">{data.team} have no Operator rounds here, and no pro team in the data defended with Killjoy, Cypher, Chamber, Vyse or Viper. The floor plan is ready for when they do.{!chosen.plan.barriers.length && " Its barriers are not drawn yet: too few matches were played here to find them."}</p>}
          </section>
          <MapView key={asked.map} id={asked.map} plan={chosen.plan} grid={data.grid} found={NOTHING} />
        </div>
      </main>
    );
  const now = resolve(chosen.views, asked);
  const { mode, player, found } = now;
  const map = { ...chosen, ...chosen.agents?.[now.tool.agent] }; // each agent of the pro teams has its own matches and players
  const picked = found.areas.find((a) => a.name === asked.place) || found.areas[0];
  const setups = chosen.views[SETUP_OF[now.tool.agent]]?.[player]?.[ANY_TIME];
  const { spots, spot } = spotsIn(asked.more ? found : {}, picked?.name, asked.aimed);

  const show = (change) => {
    setAsked((was) => ({ ...was, replay: null, ...change }));
    const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
    proof.current?.scrollIntoView({ block: "nearest", behavior: calm ? "auto" : "smooth" });
  };
  const cards = pros || team ? [] : countersFor(asked.map, map.views);
  const tabs = [["answer", "Answer"], ...(cards.length ? [["ideas", "Ideas"]] : []), ["rounds", "Rounds"]];
  const openTab = (id) => {
    setTab(id);
    if (id === "rounds" && proof.current) proof.current.open = true;
  };
  const replay = rounds?.[asked.replay?.number] && { round: rounds[asked.replay.number], title: `Round ${asked.replay.number} v ${played.opponent}, ${day(played.date)}` };
  const onReplay = own && !pros ? (replay) => {
    setAsked((was) => ({ ...was, replay }));
    board.current?.querySelector(".map").scrollIntoView({ block: "nearest" });
  } : null;
  const pick = (place) => show({ place, more: false });

  return (
    <main className="page">
      {header}
      <div className="board" ref={board} data-tab={tabs.some(([id]) => id === tab) ? tab : "answer"}>
        <Filters now={now} of={map.of} onAsk={ask} />
        <div className="tabs" role="group" aria-label="Right panel">
          {tabs.map(([id, name]) => (
            <button key={id} type="button" aria-pressed={id === tab || (id === "answer" && !tabs.some(([t]) => t === tab))} onClick={() => openTab(id)}>
              {name}
            </button>
          ))}
        </div>
        <Summary view={mode.view} estimated={mode.estimated} margin={mode.margin} player={player} found={found} map={map} group={picked} setups={setups} played={found.every ? { areas: [{ rounds: found.every }] } : setups} />
        <MapView key={`${asked.map}${team?.id || pros}`} id={asked.map} plan={map.plan} grid={data.grid} view={replay ? null : mode.view} within={mode.within} many={pros} found={replay ? NOTHING : found} replay={replay} onClose={() => setAsked((was) => ({ ...was, replay: null }))} picked={replay ? null : picked?.name} chosen={!!asked.place} onPick={pick} open={!!asked.more} onOpen={(place, more) => setAsked((was) => ({ ...was, place, more }))} spots={replay ? [] : spots} spot={replay ? null : spot} onAim={(aimed) => setAsked((was) => ({ ...was, aimed }))} />
        <Counters tool={now.tool.id} cards={cards} onOpen={({ tool, view, player, place }) => {
          openTab("rounds");
          show({ tool, view, player, place, time: null, more: false });
        }} />
        <div className="rounds">
          <Places mode={mode} found={found} picked={picked?.name} onPick={pick} />
          <Evidence ref={proof} start={tab === "rounds"} view={mode.view} found={found} group={picked} spots={spots} spot={spot} matches={map.matches} onReplay={onReplay} playing={asked.replay} />
          {rounds && asked.replay && !replay && <p role="alert">Round {asked.replay.number} cannot be replayed. The match data has a wrong start time for it.</p>}
          {noReplay && <p role="alert">This replay did not load. Run python analysis/replay.py in the project folder.</p>}
        </div>
      </div>
      <Notes id={asked.map} tool={now.tool} view={mode.view} player={player} map={map} replay={!!replay} />
    </main>
  );
}
