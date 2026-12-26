import { notesFor } from "../../lib/notes.js";
import "./Notes.css";

export default function Notes({ tool, view, player, map }) {
  return (
    <section className="notes">
      <h2>How to read this</h2>
      <ul>
        {notesFor(tool, view, player, map).map((n) => (
          <li key={n}>{n}</li>
        ))}
      </ul>
    </section>
  );
}
