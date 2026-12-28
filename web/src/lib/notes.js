// "How to read this": what a finding can and cannot say. The first one is always shown, so the main limit goes first. Keep these true when the analysis changes.
import { EVERYONE } from "./tools.js";

export function notesFor(tool, view, player, fullBuysOnly) {
  const killjoy = tool.agent === "Killjoy";
  const has = (...views) => views.includes(view);
  return [
    has("setup") && "Turret and alarmbot rooms show where the player stood, not where the gadget landed.",
    has("placed", "alarmbotPlaced") && `Spots are estimated: the player's aim is followed to the floor, a wall or the edge of the gadget's reach, about ${has("placed") ? "4.5" : "10"} metres. That reach comes from a fan site's game figures and fits how players aim. The room is more certain than the exact spot.`,
    has("alarmbotPlaced") && "No alarmbot spot has been checked on video yet.",
    has("placed") && "Three turrets have been checked on video, one on the floor and two on boxes.",
    has("placed") && "Where the player aimed up, the turret is put on the box in that line, up to 4.5 metres away. If there is no box there, the round is left out.",
    has("placed", "alarmbotPlaced") && "The blue marker is shown only when 10 or more estimated spots fall within 1.5 metres of each other.",
    has("landing", "setup") && "Landing spots are estimated from where the player stood and aimed. Tested on 25 buy-phase swarms that hurt someone, about half were within 5 metres. Throws that bounce off a wall can be wrong.",
    has("turret", "alarmbot", "nanoswarm") && "Spots show where the player stood, not where the ability landed.",
    killjoy && "Only the time before the barriers drop is counted. If a gadget was moved, its last spot counts.",
    has("nanoswarm", "landing", "setup") && "Killjoy has two nanoswarms, so one round can count in two places.",
    killjoy && !has("alarmbot", "alarmbotPlaced", "setup") && "Damage is the only effect the data records. A gadget that spots, slows or scares off attackers without hurting them shows no damage, so check those rounds on video.",
    has("alarmbot", "alarmbotPlaced") && "The alarmbot does no damage and the data does not record when it goes off, so its effect has to be checked on video.",
    has("start") && "Spots show where the player stood at the moment the barriers drop. Players may move straight after.",
    has("start") && player === EVERYONE && "Two players can have an Operator in the same round, so places can add up to more than the total.",
    has("kills") && "Spots show where the player stood when they got a kill. Angles held without a kill are missing, so this is not a full picture of where they wait. Kills after the round was already won are left out.",
    fullBuysOnly && "Full buys only: rounds where the team's gear was worth 20,000 or more when the barriers dropped.",
    "Place names follow the rooms on the map. Outside the main rooms, the nearest name is used.",
    has("setup")
      ? null
      : killjoy
      ? `Darker means more rounds. The colour is spread by about ${has("landing") ? 3 : 1.5} metres around each spot and stops at walls. It is scaled to the busiest spot in each finding, so compare findings by their numbers.`
      : "Each dot is a place a player stood. A bigger dot means it happened there more than once.",
  ].filter(Boolean);
}
