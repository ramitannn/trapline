// Counter cards: a habit from the data and one idea against it. The rounds are counted from the finding,
// so they follow the full buys switch. The ideas are judgement, not data: have a VALORANT player check every one.
import { WEAK, distinct } from "./findings.js";
import { ANY_TIME, EVERYONE } from "./tools.js";

export const COUNTERS = {
  haven: [
    {
      tool: "turret",
      view: "turret",
      player: EVERYONE,
      places: ["C Garage"],
      habit: "Killjoy places the turret from C Garage",
      idea: "Break the turret before anyone walks through garage. One player draws its fire while a teammate shoots it, then the rest move in.",
    },
    {
      tool: "alarmbot",
      view: "alarmbot",
      player: EVERYONE,
      places: ["B Site"],
      habit: "Killjoy places the alarmbot from B Site",
      idea: "Expect the alarmbot when you hit B. Send one player in first with a teammate ready to shoot it, and keep the rest back until it is gone.",
    },
    {
      tool: "operator",
      view: "start",
      player: "edith",
      places: ["A Site", "C Site"],
      habit: "When edith has the Operator, the round starts with edith on A Site or C Site",
      idea: "Smoke or flash the long angles on A and C before anyone crosses them, and do not peek them alone.",
    },
  ],
};

export function countersFor(id, views) {
  return (COUNTERS[id] || []).flatMap((card) => {
    const found = views[card.view]?.[card.player]?.[ANY_TIME];
    const areas = found?.areas.filter((a) => card.places.includes(a.name)) || [];
    const count = distinct(areas.flatMap((a) => a.rounds));
    return count ? [{ ...card, count, total: found.total, weak: count < WEAK, place: areas[0].name }] : [];
  });
}
