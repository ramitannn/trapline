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

// Every map is drawn with the defenders at the top. Fracture has no such side.
export const startOn = (mapId) => (mapId === "fracture" ? "Defenders start in the middle, attackers at both ends" : "Defenders start at the top");

// A room with likely spots has its plate just above them (their box), so the plate never hides a marker.
export function platePoint(mapId, name, weak, labels, box) {
  const { plates = {}, thin = {} } = LAYOUT[mapId] || {};
  return (weak && thin[name]) || plates[name] || (box && [box.x + box.width / 2, box.y - 100]) || labels[name];
}

// About how big a plate is drawn, half the width and half the height. The letter sizes are those in MapView.css.
export function plateSize(lines, weak) {
  const letter = lines.length > 1 ? 240 : weak ? 235 : 280;
  return [Math.max(...lines.map((l) => l.length)) * letter * 0.28 + 80, lines.length * letter * 0.55 + 45];
}

// Push plates that cover each other apart, each by half and the shorter way. plates: [{ at: [x, y], size: [half width, half height] }]
export function settle(plates) {
  const at = plates.map((p) => [...p.at]);
  for (let turn = 0, moved = true; moved && turn < 60; turn++) {
    moved = false;
    for (let i = 0; i < at.length; i++)
      for (let j = i + 1; j < at.length; j++) {
        const gap = [0, 1].map((a) => plates[i].size[a] + plates[j].size[a] - Math.abs(at[i][a] - at[j][a]));
        if (Math.min(...gap) <= 1) continue;
        const axis = gap[0] < gap[1] ? 0 : 1;
        const side = at[i][axis] <= at[j][axis] ? 1 : -1;
        at[i][axis] -= (side * gap[axis]) / 2;
        at[j][axis] += (side * gap[axis]) / 2;
        moved = true;
      }
  }
  return at;
}

// One box per room round its likely spots, the part of the map that answers to See more. It is not drawn. [{ name, x, y, width, height }]
export function reach(usual, margin = 250, least = 900) {
  return [...new Set(usual.map((u) => u.room))].map((name) => {
    const at = usual.filter((u) => u.room === name).map((u) => u.at);
    const [[left, right], [top, bottom]] = [0, 1].map((i) => [Math.min(...at.map((p) => p[i])), Math.max(...at.map((p) => p[i]))]);
    const [width, height] = [right - left, bottom - top].map((s) => Math.max(s + 2 * margin, least));
    return { name, x: (left + right - width) / 2, y: (top + bottom - height) / 2, width, height };
  });
}

// A box around the floor with room for the walls: left, top, width, height.
export function mapBox(outline, margin = 250) {
  const points = outline.flat();
  const [xs, ys] = [0, 1].map((i) => points.map((p) => p[i]));
  const [left, top] = [Math.min(...xs) - margin, Math.min(...ys) - margin];
  return [left, top, Math.max(...xs) + margin - left, Math.max(...ys) + margin - top];
}
