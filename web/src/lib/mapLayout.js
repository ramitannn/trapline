// Every map is drawn with the defenders at the top. Fracture has no such side.
export const startOn = (mapId) => (mapId === "fracture" ? "Defenders start in the middle, attackers at both ends" : "Defenders start at the top");

// What the one-way lines on a map are.
export const routeName = (mapId) => (mapId === "bind" ? "Teleporter, one way" : "Zipline, one way");

// The letter of each plant site, in the middle of its area. An area drawn in two parts gets one letter. [{ letter, at }]
export function siteLetters({ sites, labels }) {
  const parts = {};
  const named = Object.entries(labels).filter(([name]) => name.endsWith(" Site"));
  for (const [left, top, right, bottom] of sites) {
    const far = ([, [x, y]]) => Math.hypot(x - (left + right) / 2, y - (top + bottom) / 2);
    const letter = named.reduce((best, n) => (far(n) < far(best) ? n : best))[0][0];
    const [a, b, c, d] = parts[letter] || [left, top, right, bottom];
    parts[letter] = [Math.min(a, left), Math.min(b, top), Math.max(c, right), Math.max(d, bottom)];
  }
  return Object.entries(parts).map(([letter, [a, b, c, d]]) => ({ letter, at: [(a + c) / 2, (b + d) / 2] }));
}

// Whether any of a room is on screen. If not, its label must hide, else it would be moved over another room.
export function onScreen(shape, [left, top, right, bottom]) {
  const [xs, ys] = [0, 1].map((i) => shape.flat().map((p) => p[i]));
  return Math.max(...xs) > left && Math.min(...xs) < right && Math.max(...ys) > top && Math.min(...ys) < bottom;
}

// Where a room's label goes: just above its likely spots (box), so it hides none, else on the room's own point.
// Then moved into the part of the map on screen. tall and wide: half the label's size.
export function labelPoint(point, box, [left, top, right, bottom], wide, tall) {
  const [x, y] = box ? [box.x + box.width / 2, box.y - tall] : point;
  return [Math.max(left + wide, Math.min(right - wide, x)), Math.max(top + tall, Math.min(bottom - tall, y))];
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

// Each kill dot with the shots fired from it. A shot's start may have been moved off its dot to clear a wall, so it goes
// to the nearest one. [{ dot, room, shots }]
export function killDots({ dots = [], areas }) {
  const kills = new Map();
  for (const { name, shots = [] } of areas)
    for (const shot of shots) {
      const far = ([x, y]) => Math.hypot(x - shot[0], y - shot[1]);
      const dot = dots.reduce((best, d) => (far(d) < far(best) ? d : best));
      if (!kills.has(dot)) kills.set(dot, { dot, room: name, shots: [] });
      kills.get(dot).shots.push(shot);
    }
  return [...kills.values()];
}

// Dots closer than `near` cm become one with their counts added up. It stays on the busiest of them, so it is a real spot.
export function joinDots(dots, near) {
  const joined = [];
  for (const [x, y, n, ...rest] of [...dots].sort((a, b) => b[2] - a[2])) {
    const far = (d) => Math.hypot(d[0] - x, d[1] - y);
    const best = joined.reduce((a, d) => (a && far(a) <= far(d) ? a : d), null);
    if (best && far(best) < near) {
      best[2] += n;
      if (rest[0]?.to && !best[3].to) best[3] = rest[0]; // the busiest has no likely view, a close one does
    } else joined.push([x, y, n, ...rest]);
  }
  return joined;
}

// A box around the floor with room for the walls: left, top, width, height.
export function mapBox(outline, margin = 250) {
  const points = outline.flat();
  const [xs, ys] = [0, 1].map((i) => points.map((p) => p[i]));
  const [left, top] = [Math.min(...xs) - margin, Math.min(...ys) - margin];
  return [left, top, Math.max(...xs) + margin - left, Math.max(...ys) + margin - top];
}
