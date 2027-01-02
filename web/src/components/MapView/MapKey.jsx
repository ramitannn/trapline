const spot = <circle cy="-180" r="105" />;
// Marks drawn with the map's own shapes and colours; the rest are plain CSS.
const DRAWN = {
  count: (
    <g transform="translate(0 -180)">
      <circle r="165" />
      <text dy=".35em">3</text>
    </g>
  ),
  usual: spot,
  "usual weak": spot,
  sight: <path d="M0 0L-190-300Q0-390 190-300Z" />,
};

// What the marks mean, one per line. Only marks on this map are listed.
export default function MapKey({ start, empty, heat, usual, gas, wires, weakWire, wireName, weakSpot, sight, watch, tunnels, windows, route, barriers, kills, shots, movedShot, playing, setup, replay }) {
  const marks = [
    [!setup && heat, "key-ramp", "Darker: more rounds"],
    [kills && !empty, "key-dot", `${kills}. Bigger: more than one`],
    [!setup && !heat && !kills && !empty, "count", "How many times they started here"],
    [shots, "key-shot", "Point at a kill for the view and the shot. The X is who they hit"],
    [movedShot, "key-moved", "Dotted: this line is less exact"],
    [playing, "key-player", "Operator player, one for each round"],
    [playing, "key-player lost", "Last known spot, not seen for 3 seconds"],
    [replay, "key-ours", "Defenders, the team you are reading"],
    [replay, "key-theirs", "Attackers"],
    [replay, "key-player lost", "White: last known spot, not seen for 3 seconds"],
    [replay, "key-shot", "Kill, from the killer to the X"],
    [gas, "key-wire gas", "Likely wall, most common first. Point around it to see others. Dashed: under 10 rounds"],
    [wires, "key-wire", `Likely ${wireName}. Thicker: more rounds`],
    [weakWire, "key-wire weak", `Rare ${wireName}, under 10 rounds`],
    [usual, "usual", "Common spot"],
    [weakSpot, "usual weak", "Rare spot, under 10 rounds"],
    [sight, "sight", "Turret's likely view"],
    [watch, "sight", "Point at a circle: what they likely watch"],
    [tunnels, "key-tunnel", "Low floor under a higher one"],
    [windows, "key-window", "Window"],
    [route, "key-route", route],
    [barriers, "key-barrier", "Barrier until the round starts"],
  ];
  return (
    <ul className="key" aria-label="What the marks on the map mean">
      <li>{start}</li>
      {marks.filter(([shown]) => shown).map(([, mark, text]) => (
        <li key={mark}>
          <i>
            {DRAWN[mark] ? (
              <svg viewBox="-200 -385 400 410" aria-hidden="true">
                <g className={mark}>{DRAWN[mark]}</g>
              </svg>
            ) : (
              <b className={mark} />
            )}
          </i>{" "}
          {text}
        </li>
      ))}
    </ul>
  );
}
