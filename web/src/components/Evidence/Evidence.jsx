import { useState } from "react";
import { NO_TURRET_DAMAGE, WEAK, day, distinct, evidence, plural, targets, watched } from "../../lib/findings.js";
import "./Evidence.css";

// The rounds behind the chosen place, so a coach can open the right video.
const FEW = 10; // matches shown before asking for the rest

export default function Evidence({ ref, view, found, group, spots, spot, matches }) {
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
  const list = evidence(view, group, matches).reverse(); // newest first
  const shown = opened === group ? list : list.slice(0, FEW);
  const damage = group.hits?.reduce((sum, h) => sum + h[3], 0);
  return (
    <section className="evidence" ref={ref} aria-live="polite">
      <h2>Rounds to watch: {group.name}</h2>
      <p>
        {n} of {plural(found.total, "round")}
        {view === "kills" && `, ${plural(group.rounds.length, "kill")}`}
        {n < WEAK && ". Weak evidence."}
      </p>
      {group.shots?.length > 0 && <p>Shot towards: {targets(group.shots)}.</p>}
      {group.hits && (
        <p>
          {hurt ? `Did damage in ${hurt} of ${seen < n ? `the ${plural(seen, "round")} that could show it` : `these ${plural(n, "round")}`}, ${damage} damage in all. Times are the round clock.` : seen > 0 && "No damage recorded in these rounds."}
          {seen < n && ` ${NO_TURRET_DAMAGE}.`}
        </p>
      )}
      {spot && (
        <p>
          Estimated: in {spot.rounds} of these rounds it sits within about 1.5 metres of the outlined marker{spot.rounds < WEAK && " (weak evidence)"}.
          {spot.sees && (spot.sees.length ? ` Predicted: it faces the nearest barrier and can see ${spot.sees.join(", ")}.` : (spot.could ? ` It could face ${spot.could.join(" or ")}: both ways in are in plain sight, so no direction is shown.` : " Which way it faces cannot be predicted here, as no barrier is in sight."))}
          {spots.length > 1 && " Point at another marker for its own."}
        </p>
      )}
      <ul>
        {shown.map((m) => (
          <li key={`${m.series}${m.opponent}`}>
            <h3>
              {m.opponent}, {day(m.date)} <small>match {m.series}</small>
            </h3>
            <p>
              {m.rounds.length === 1 ? "Round" : "Rounds"} {m.rounds.map((r) => (r.note ? `${r.number} (${r.note})` : r.number)).join(", ")}
            </p>
          </li>
        ))}
      </ul>
      {shown.length < list.length && (
        <button type="button" className="more" onClick={() => setOpened(group)}>
          Show the other {list.length - shown.length} matches
        </button>
      )}
    </section>
  );
}
