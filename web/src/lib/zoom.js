// Zoom and pan for the map. A view is { k, x, y }: how far in, and the top left corner in map units.
export const MAX = 6;

const between = (low, n, high) => Math.min(high, Math.max(low, n));

// Keeps the view on the map, whatever was asked for.
function fit([left, top, wide, high], { k, x, y }) {
  return { k, x: between(left, x, left + wide - wide / k), y: between(top, y, top + high - high / k) };
}

export const whole = ([x, y]) => ({ k: 1, x, y });
export const move = (box, view, dx, dy) => fit(box, { ...view, x: view.x + dx, y: view.y + dy });

// Zooms by `times` and keeps the point under the pointer where it is. Without a point, the middle stays put.
export function zoom(box, view, times, at) {
  const k = between(1, view.k * times, MAX);
  const [px, py] = at || [view.x + box[2] / view.k / 2, view.y + box[3] / view.k / 2];
  return fit(box, { k, x: px - ((px - view.x) * view.k) / k, y: py - ((py - view.y) * view.k) / k });
}

// Centres a point only if it is out of view, so a room already on screen does not make the map jump.
export function reveal(box, view, [px, py]) {
  const [wide, high] = [box[2] / view.k, box[3] / view.k];
  if (px >= view.x && px <= view.x + wide && py >= view.y && py <= view.y + high) return view;
  return fit(box, { ...view, x: px - wide / 2, y: py - high / 2 });
}
