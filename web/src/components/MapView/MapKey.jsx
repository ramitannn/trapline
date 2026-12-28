// What the marks mean. Only marks on this map are listed.
export default function MapKey({ heat, usual, barriers, kills, setup }) {
  return (
    <p className="key">
      {!setup && heat ? (
        <span>
          Fewer rounds <i className="key-ramp" /> More rounds
        </span>
      ) : !setup && (
        <span>
          <i className="key-dot" /> {kills ? "One Operator kill" : "One round start"}, bigger if repeated
        </span>
      )}
      <span>
        <i className="key-weak">3</i> Weak: under 10 rounds
      </span>
      {usual && (
        <span>
          <i className="key-usual" /> Most likely spot, estimated. Zoom in to see its margin of error as a ring
        </span>
      )}
      {barriers && (
        <span>
          <i className="key-barrier" /> Defender barrier before the round
        </span>
      )}
      <span>Defenders start at the top</span>
    </p>
  );
}
