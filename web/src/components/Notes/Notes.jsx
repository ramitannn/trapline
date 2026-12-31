import { notesFor } from "../../lib/notes.js";
import "./Notes.css";

// The limit that matters most is always in view. The rest opens on demand.
export default function Notes({ id, tool, view, player, map, replay }) {
  const [first, ...rest] = notesFor(tool, view, player, map, id);
  return (
    <section className="notes" aria-label="How to read this">
      <p>{replay ? "The replay is not full movement. A white mark is the last known spot, and the player may have moved since." : first}{!map.checked && " Places on this map have not been compared with match video yet."}</p>
      <details>
        <summary>How to read this</summary>
        <ul>
          {replay && <li>The data records where players are only when something happens in the match. Names of abilities show where the player stood, not where the ability landed. Gadgets placed before the barriers dropped are not drawn.</li>}
          {replay && <li>{first}</li>}
          {rest.map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
      </details>
    </section>
  );
}
