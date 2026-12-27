import { percent, plural } from "../../lib/findings.js";
import "./Counters.css";

// What to do about the clearest habits on this map. Each card opens the rounds behind it.
export default function Counters({ cards, onOpen }) {
  if (!cards.length) return null;
  return (
    <section className="counters" aria-labelledby="counters">
      <h2 id="counters">Ideas to try against them</h2>
      <p className="soft">The rounds show the habit. They do not show that the idea works, so test it in practice first.</p>
      <ul>
        {cards.map((c) => (
          <li key={c.habit}>
            <h3>{c.habit}</h3>
            <p>
              <b>
                {c.count} of {plural(c.total, "round")}
              </b>{" "}
              ({percent(c.count, c.total)}){c.weak && ". Weak evidence."}
            </p>
            <p>{c.idea}</p>
            <button type="button" aria-label={`See the rounds: ${c.habit}`} onClick={() => onOpen(c)}>
              See the rounds
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
