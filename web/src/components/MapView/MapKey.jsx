// What the marks mean. Only marks on this map are listed.
export default function MapKey({ start, empty, heat, usual, weakSpot, sight, tunnels, barriers, kills, shots, movedShot, setup }) {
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
      {shots && (
        <span>
          <i className="key-pointer" /> Which way the shot went. Point at a room for the whole line
        </span>
      )}
      {movedShot && (
        <span>
          <i className="key-moved" /> Less exact: a wall is close to this line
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
      {tunnels && (
        <span>
          <i className="key-tunnel" /> Tunnel below this floor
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
