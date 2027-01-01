import { useState } from "react";
import { NO_TURRET_DAMAGE, WEAK, day, distinct, evidence, plural, proofOf, targets, watched } from "../../lib/findings.js";
import { isKills } from "../../lib/tools.js";
import "./Evidence.css";

// The rounds behind the chosen place, so a coach can open the right video. Folded until asked for.
const FEW = 10; // matches shown before asking for the rest

export default function Evidence({ ref, start, view, found, group, spots, spot, matches, onReplay, playing }) {
  const [opened, setOpened] = useState(null);
  if (!group)
    return (
      <section className="evidence" ref={ref}>
        <p>No rounds to show.</p>
      </section>
    );
  const n = distinct(group.rounds);
  const hurt = group.hits && distinct(group.hits.map((h) => h.slice(0, 2)));
  const seen = distinct(watched(view, group.rounds, matches));
  const wire = spot?.wire && spot;
  const list = evidence(view, wire ? { rounds: wire.list } : group, matches, found.held).reverse(); // newest first. A wire has its own rounds
  const shown = opened === group ? list : list.slice(0, FEW);
  const damage = group.hits?.reduce((sum, h) => sum + h[3], 0);
  return (
    <details className="fold evidence" ref={ref} open={start}>
      <summary>
        <h2>Rounds to watch: {group.name}</h2>
        <small aria-live="polite">
          {wire ? `${plural(wire.rounds, "round")} with the outlined line` : `${n} of ${plural(found.total, "round")}`}
          {isKills(view) && `, ${plural(group.rounds.length, "kill")}`}
          {(wire ? wire.rounds : n) < WEAK && ". Weak evidence"}
        </small>
      </summary>
      {group.shots?.length > 0 && <p>Shot towards: {targets(group.shots)}.</p>}
      {group.hits && (
        <p>
          {hurt ? `Did damage in ${hurt} of ${seen < n ? `the ${plural(seen, "round")} that could show it` : `these ${plural(n, "round")}`}, ${damage} damage in all. Times are the round clock.` : seen > 0 && "No damage recorded in these rounds."}
          {seen < n && ` ${NO_TURRET_DAMAGE}.`}
        </p>
      )}
      {wire && (
        <p>
          Showing the outlined line: {plural(wire.rounds, "round")}, {plural(wire.players, "player")}{wire.rounds < WEAK && ". Weak evidence"}. Estimated, so check it on video.
          {spots.length > 1 && ` ${group.name} has ${spots.length} ways to put it. Point at another line for its rounds.`}
        </p>
      )}
      {spot && !wire && (
        <p>
          {view === "anchor" ? "In" : "Estimated: in"} {spot.rounds} of these rounds {view === "anchor" ? "the anchor was" : "it sits"} within about 1.5 metres of the outlined circle{spot.rounds < WEAK && " (weak evidence)"}.
          {spot.sees && (spot.sees.length ? ` Predicted: it can likely see ${spot.sees.join(", ")}.` : (spot.could ? ` It could face ${spot.could.join(" or ")}: both ways in are in plain sight, so no direction is shown.` : " Which way it faces cannot be predicted here, as no barrier is in sight."))}
          {spot.hits && ` ${proofOf(spot)}`}
          {spots.length > 1 && " Point at another circle for its own."}
        </p>
      )}
      {onReplay && <p>Choose a round to replay it on the map.</p>}
      <ul>
        {shown.map((m) => (
          <li key={`${m.series}${m.opponent}`}>
            <h3>{m.opponent}</h3>
            <small>
              {day(m.date)}, match {m.series}
            </small>
            <p>
              {m.rounds.length === 1 ? "Round" : "Rounds"}{" "}
              {m.rounds.map((r, i) => (
                <span key={r.number}>
                  {i > 0 && (onReplay ? " " : ", ")}
                  {onReplay ? (
                    <button type="button" className="round" aria-label={`Replay round ${r.number}`} aria-pressed={playing?.match === m.match && playing.number === r.number} onClick={() => onReplay({ match: m.match, number: r.number })}>
                      {r.number}
                    </button>
                  ) : (
                    r.number
                  )}
                  {r.note && ` (${r.note})`}
                </span>
              ))}
            </p>
          </li>
        ))}
      </ul>
      {shown.length < list.length && (
        <button type="button" className="more" onClick={() => setOpened(group)}>
          Show the other {list.length - shown.length} matches
        </button>
      )}
    </details>
  );
}
