// Where text goes on each map, in feed coordinates (cm). Only places that would collide are listed;
// the rest use the room's own name point.
//   plates: the number of a strong place, beside the heat and not on it
//   thin:   the same for a weak place
//   names:  the plain name of a place with no rounds
export const LAYOUT = {
  haven: {
    plates: { "C Site": [-2700, -10950], "C Garage": [180, -6750], "B Site": [1920, -9780], "A Site": [6660, -9700], "C Link": [130, -10090], "C Window": [70, -9150], "B Back": [1920, -10640] },
    thin: { "A Tower": [6550, -10700], "A Garden": [3300, -4950], "A Site": [6500, -9500], "C Garage": [-150, -6800], "Mid Doors": [350, -5600] },
    names: { "Mid Doors": [350, -5700], "C Garage": [180, -7480] },
  },
  split: { plates: {}, thin: {}, names: { "Mid Top": [2150, -4330], "Mid Mail": [1160, -5070] } },
  ascent: {
    plates: { "Mid Plaza": [1700, -8310], "B Site": [-2970, -7580], "A Site": [6490, -7440] },
    thin: { "Mid Plaza": [1700, -8310], "A Site": [6490, -7440] },
    names: { "A Rafters": [5960, -8140] },
  },
};

export function platePoint(mapId, name, weak, labels) {
  const { plates, thin } = LAYOUT[mapId];
  return (weak && thin[name]) || plates[name] || labels[name];
}

// A box around the floor with room for the walls: left, top, width, height.
export function mapBox(outline, margin = 250) {
  const points = outline.flat();
  const [xs, ys] = [0, 1].map((i) => points.map((p) => p[i]));
  const [left, top] = [Math.min(...xs) - margin, Math.min(...ys) - margin];
  return [left, top, Math.max(...xs) + margin - left, Math.max(...ys) + margin - top];
}
