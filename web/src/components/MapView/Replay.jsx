import { momentOf } from "../../lib/playback.js";
import { agentName } from "../../lib/findings.js";

// One round's ten players at a moment: circles for the team being read, squares for the other, so the sides do not hang on colour.
export default function Replay({ round, time, still }) {
  const { players, kills, plant } = momentOf(round, time);
  return (
    <g className="replay quiet">
      {plant && (
        <g transform={still(plant)}>
          <path className="plant" d="M0-150L150 0L0 150L-150 0Z" />
          <text dy="-190">Bomb</text>
        </g>
      )}
      {kills.map(({ from, to, fresh, own }, i) => (
        <g key={i} className={["fallen", own ? "ours" : "theirs", fresh && "fresh"].filter(Boolean).join(" ")}>
          {fresh && <path d={`M${from.join()}L${to.join()}`} />}
          <path className="cross" transform={still(to)} d="M-75-75L75 75M75-75L-75 75" />
        </g>
      ))}
      {players.map(({ at, sure, trail, own, agent, used }, i) => (
        <g key={i} className={["person", own ? "ours" : "theirs", !sure && "lost"].filter(Boolean).join(" ")}>
          <path d={`M${trail.map((p) => p.join()).join(" ")}`} />
          <g transform={still(at)}>
            {used && <circle className="used" r="190" />}
            {own ? <circle r="100" /> : <rect x="-90" y="-90" width="180" height="180" />}
            <text dy="-160">{used ? `${agentName(agent)}: ${used}` : agentName(agent)}</text>
          </g>
        </g>
      ))}
    </g>
  );
}
