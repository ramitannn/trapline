import { percent, plural } from "../../lib/findings.js";
import "./Counters.css";

// What to do about the clearest habits on this map, beside the answer. The idea about what is being read comes first and open.
export default function Counters({ cards, tool, onOpen }) {
  if (!cards.length) return null;
  const list = [...cards].sort((a, b) => (b.tool === tool) - (a.tool === tool));
  return (
    <section className="counters" aria-labelledby="counters">
      <h2 id="counters">Ideas to try against them</h2>
      {list.map((c, i) => (
        <details key={`${tool} ${c.habit}`} name="idea" open={i === 0}>
          <summary>
            <h3>{c.habit}</h3>
          </summary>
          <p>{c.idea}</p>
          <p className="soft">
            Seen in {c.count} of {plural(c.total, "round")} ({percent(c.count, c.total)}){c.weak && ", weak evidence"}. The idea itself is not tested.{" "}
            <button type="button" aria-label={`See the rounds: ${c.habit}`} onClick={() => onOpen(c)}>
              See the rounds
            </button>
          </p>
        </details>
      ))}
    </section>
  );
}
