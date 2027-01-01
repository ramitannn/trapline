import { WEAK, distinct, percent } from "../../lib/findings.js";
import { isSetup } from "../../lib/tools.js";
import "./Places.css";

// The map's numbers as a list, most rounds first. Folded until a coach asks for it.
export default function Places({ mode, found, picked, onPick }) {
  if (!found.areas.length) return null;
  const share = (n) => `${(100 * n) / found.total}%`;
  return (
    <details className={isSetup(mode.view) ? "fold places setup" : "fold places"}>
      <summary>
        <h2>{isSetup(mode.view) ? "Setups, by where they stood" : ["landing", "vines"].includes(mode.view) ? "Where it probably landed" : ["placed", "alarmbotPlaced", "wire", "tripPlaced", "shearPlaced"].includes(mode.view) ? "Where it probably sits" : mode.view === "anchor" ? "Where the anchor was" : "Where they stood"}</h2>
        <small>See all {found.areas.length}</small>
      </summary>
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
    </details>
  );
}
