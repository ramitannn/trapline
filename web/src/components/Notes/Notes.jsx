import { notesFor } from "../../lib/notes.js";
import "./Notes.css";

// The limit that matters most is always in view. The rest opens on demand.
export default function Notes({ tool, view, player, map }) {
  const [first, ...rest] = notesFor(tool, view, player, map.fullBuysOnly);
  return (
    <section className="notes" aria-label="How to read this">
      <p>{first}</p>
      {!map.checked && <p>Places on this map have not been compared with match video yet.</p>}
      <details>
        <summary>How to read this</summary>
        <ul>
          {rest.map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
      </details>
    </section>
  );
}
