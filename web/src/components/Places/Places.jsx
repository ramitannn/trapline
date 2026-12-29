import { WEAK, distinct, percent } from "../../lib/findings.js";
import "./Places.css";

// The map's numbers as a list, most rounds first.
export default function Places({ mode, found, picked, onPick }) {
  if (!found.areas.length) return null;
  const share = (n) => `${(100 * n) / found.total}%`;
  return (
    <section className={mode.view === "setup" ? "places setup" : "places"}>
      <h2>{mode.view === "setup" ? "Setups, by where they stood" : mode.view === "landing" ? "Where it probably landed" : mode.view === "placed" || mode.view === "alarmbotPlaced" ? "Where it probably sits" : "Where they stood"}</h2>
      <ul>
        {found.areas.map((a) => {
          const n = distinct(a.rounds);
          return (
            <li key={a.name}>
              <button type="button" className={n < WEAK ? "weak" : undefined} aria-pressed={a.name === picked} onClick={() => onPick(a.name)}>
                <span>
                  {a.name}
                  {n < WEAK && <small> weak evidence</small>}
                </span>
                <span>
                  {n} of {found.total} <small className="share">{percent(n, found.total)}</small>
                </span>
                <i style={{ width: share(n) }} />
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
