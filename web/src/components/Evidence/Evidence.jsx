import { WEAK, day, distinct, evidence, plural } from "../../lib/findings.js";
import "./Evidence.css";

// The rounds behind the chosen place, so a coach can open the right video.
export default function Evidence({ ref, view, found, group, matches }) {
  if (!group)
    return (
      <section className="evidence" ref={ref}>
        <p>No rounds to show.</p>
      </section>
    );
  const n = distinct(group.rounds);
  const usual = (found.usual || []).filter((u) => u.room === group.name);
  const hurt = group.hits && distinct(group.hits.map((h) => h.slice(0, 2)));
  const damage = group.hits?.reduce((sum, h) => sum + h[3], 0);
  return (
    <section className="evidence" ref={ref} aria-live="polite">
      <h2>Rounds to watch: {group.name}</h2>
      <p>
        {n} of {plural(found.total, "round")}
        {view === "kills" && `, ${plural(group.rounds.length, "kill")}`}
        {n < WEAK && ". Weak evidence."}
      </p>
      {group.hits && <p>{hurt ? `Did damage in ${hurt} of these ${plural(n, "round")}, ${damage} damage in all. Times are the round clock.` : "No damage recorded in these rounds."}</p>}
      {usual.map((u) => (
        <p key={u.at}>
          Estimated: in {u.rounds} of these rounds it sits within about 1.5 metres of a {u.rounds < WEAK ? "white marker (weak evidence)" : "blue marker"}.
          {u.sees && ` Predicted: it faces the nearest barrier and can see ${u.sees.join(", ")}.`}
        </p>
      ))}
      <ul>
        {evidence(view, group, matches).map((m) => (
          <li key={m.series}>
            <h3>
              {m.opponent}, {day(m.date)} <small>match {m.series}</small>
            </h3>
            <p>
              {m.rounds.length === 1 ? "Round" : "Rounds"} {m.rounds.map((r) => (r.note ? `${r.number} (${r.note})` : r.number)).join(", ")}
            </p>
          </li>
        ))}
      </ul>
    </section>
  );
}
