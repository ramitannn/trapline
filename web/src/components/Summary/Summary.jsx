import { byBuy, context, distinct, facts, headline, placedLater, setupsWith } from "../../lib/findings.js";
import { isKills, isSetup, isStarts } from "../../lib/tools.js";
import "./Summary.css";

// The answer first, then the same three facts for every finding. The two lines on buys and setups follow the chosen place.
export default function Summary({ view, estimated, margin, player, found, map, group, setups, played = setups }) {
  const buys = group && played && !map.only && byBuy(group, played, map.matches);
  const [top, next] = group && setups && !isSetup(view) ? setupsWith(group, setups) : [];
  const { often, sample, trust } = facts(found, map);
  const fold = found.areas.length > 0 && !isSetup(view) && !isStarts(view) && !isKills(view); // one gadget's fine print is long, the rest is one line
  return (
    <section className="summary" aria-label="Answer">
      <p className="headline" role="status">
        {headline(view, player, found)}
      </p>
      <dl>
        <Fact name="How often" {...often} />
        <Fact name="Out of" {...sample} />
        <Fact name="Evidence" {...trust} />
      </dl>
      {buys?.length > 0 && (
        <div className="soft">
          <b>{group.name}, by buy</b>
          <ul className="buys">
            {buys.map((b) => (
              <li key={b.name}>
                {b.name} <b>{b.value}</b> <span>{b.detail}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
      {top && (
        <p className="soft">
          <b>Same rounds, whole setup:</b> {top.name} in {top.n} of {distinct(group.rounds)}{next ? `, then ${next.name} in ${next.n}` : ""}.
        </p>
      )}
      {placedLater(found) && <p className="soft">{placedLater(found)}</p>}
      {estimated && <p className="soft"><b>Estimated, not recorded.</b></p>}
      {fold ? (
        <details className="soft">
          <summary>How sure are we?</summary>
          <p>{context(view, player, found, map)}</p>
          {margin && (
            <p>
              <b>Margin of error:</b> {margin}.
            </p>
          )}
        </details>
      ) : (
        <p className="soft">{context(view, player, found, map)}</p>
      )}
    </section>
  );
}

function Fact({ name, value, detail, weak }) {
  return (
    <div className={weak ? "weak" : undefined}>
      <dt>{name}</dt>
      <dd>
        <strong>{value}</strong>
        <span>{detail}</span>
      </dd>
    </div>
  );
}
