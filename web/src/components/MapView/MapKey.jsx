// What the marks mean. Only marks on this map are listed.
export default function MapKey({ start, empty, heat, usual, weakSpot, sight, barriers, kills, setup }) {
  return (
    <p className="key">
      {!setup && heat ? (
        <span>
          Fewer rounds <i className="key-ramp" /> More rounds
        </span>
      ) : !setup && !empty && (
        <span>
          <i className="key-dot" /> {kills ? "One Operator kill" : "One round start"}, bigger if repeated
        </span>
      )}
      {!empty && (
        <span>
          <i className="key-weak">A Link 3</i> Grey number: under 10 rounds, weak
        </span>
      )}
      {usual && (
        <span>
          <i className="key-usual" /> Most likely spot, estimated. Zoom in to see the largest measured error as a ring
        </span>
      )}
      {weakSpot && (
        <span>
          <i className="key-usual weak" /> The same, from under 10 rounds
        </span>
      )}
      {sight && (
        <span>
          <i className="key-sight" /> What the turret can likely see, predicted
        </span>
      )}
      {barriers && (
        <span>
          <i className="key-barrier" /> Defender barrier before the round
        </span>
      )}
      <span>{start}</span>
    </p>
  );
}
