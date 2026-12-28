import { context, facts, headline } from "../../lib/findings.js";
import "./Summary.css";

// The answer first, then the same three facts for every finding.
export default function Summary({ view, estimated, margin, player, found, map }) {
  const { often, sample, trust } = facts(found, map);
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
      <p className="soft">
        {estimated && <b>Estimated, not recorded. </b>}
        {context(view, player, found, map)}
      </p>
      {margin && (
        <p className="soft">
          <b>Margin of error:</b> {margin}.
        </p>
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
