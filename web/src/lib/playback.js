// Where Operator players were as the round clock runs. The data has them only when something happens in the match, so a spot
// can be old: it is `sure` for 3 seconds, then the player stays at the last known spot until seen again.
const FRESH = 3; // seconds, the same limit the exporter joins points by

// One round's player at a time, or null once they died or the round was over. track: [match, round, player, last second,
// [[second, x, y, joined to the point before], ...]]. trail: the joined points of the last `tail` seconds, ending at the player.
export function whereAt([, , , until, points], time, tail = 8) {
  if (time > until) return null;
  const i = points.findLastIndex((p) => p[0] <= time);
  const [last, next] = [points[i], points[i + 1]];
  const part = next?.[3] ? (time - last[0]) / (next[0] - last[0]) : 0;
  const at = part ? [last[1] + part * (next[1] - last[1]), last[2] + part * (next[2] - last[2])] : [last[1], last[2]];
  const trail = [at];
  for (let j = i; j >= 0 && points[j][0] >= time - tail; j--) {
    trail.unshift([points[j][1], points[j][2]]);
    if (!points[j][3]) break;
  }
  return { at, sure: !!next?.[3] || time - last[0] <= FRESH, trail };
}

// The last second worth playing: the longest round or the latest kill.
export const lasts = ({ tracks = [], areas }) => Math.ceil(Math.max(0, ...tracks.map((t) => t[3]), ...areas.flatMap((a) => (a.shots || []).map((s) => s[6] || 0))));

// One round of the replay at a time, from analysis/replay.py: who is alive and where, who fell, the bomb, and an ability for 2 seconds after its use.
// The first item of a player says whether it is the team being read.
export function momentOf({ players, kills, casts, plant }, time) {
  const used = new Map(casts.filter(([t]) => t <= time && time - t < 2).map(([, who, ability]) => [who, ability.replaceAll("-", " ")]));
  return {
    players: players.map((p, i) => ({ ...whereAt(p, time, 4), own: p[0] === 1, agent: p[1], used: used.get(i) })).filter((p) => p.at),
    kills: kills.filter(([t]) => t <= time).map(([t, x, y, toX, toY, who]) => ({ from: [x, y], to: [toX, toY], fresh: time - t < 5, own: players[who][0] === 1 })),
    plant: plant && plant[0] <= time ? plant.slice(1) : null,
  };
}
