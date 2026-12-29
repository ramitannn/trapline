// "How to read this": what a finding can and cannot say. The first one is always shown, so the main limit goes first. Keep these true when the analysis changes.
import { EVERYONE } from "./tools.js";

// Error of each estimate. The 95% CI is for the median, from the ranked errors (binomial), so it assumes no bell curve.
const ERROR = {
  placed: "median 0.2 m (95% CI 0.1 to 0.4 m), RMSE 0.4 m, maximum 1.1 m. n = 11 turrets, one Haven match",
  alarmbotPlaced: "median 0.5 m (95% CI 0.3 to 0.7 m), RMSE 0.6 m, maximum 1.0 m. n = 10 alarmbots, one Haven match",
  landing: "median 4.7 m (95% CI 3.6 to 5.4 m), RMSE 8.9 m, maximum 33.3 m. n = 25 swarms that hurt someone",
};

// What a coach should know about one floor plan.
const MAP_NOTES = {
  corrode: "This is Corrode as it is since patch 13.08 (October 2026). Every match here was played before that, on the older layout.",
  abyss: "This is Abyss as it is since late 2025. Earlier matches were played on an older layout.",
  icebox: "Icebox has floors above each other. The plan is flat, so a spot can be on either one.",
  fracture: "Fracture is drawn flat. The dashed area is B Tunnel, which runs under the floor above it. A spot inside it can be on either level.",
};

export function notesFor(tool, view, player, { fullBuysOnly, of, teams, players }, id) {
  const killjoy = tool.agent === "Killjoy";
  const has = (...views) => views.includes(view);
  return [
    MAP_NOTES[id],
    has("setup") && "Turret and alarmbot rooms show where the player stood, not where the gadget landed.",
    has("placed", "alarmbotPlaced") && `Spots are estimated: the player's aim is followed to the floor, a wall or the edge of the gadget's reach, about ${has("placed") ? "4.5" : "10"} metres. ${has("placed") ? "The 11 turrets visible" : "The 10 alarmbots"} in one Haven match were compared with the video's minimap: every room was right, and most spots were within a metre.`,
    ERROR[view] && `Margin of error in full: ${ERROR[view]}. Half of the tested estimates missed by less than the median. The 95% confidence interval (CI) is the range that likely holds the true median. RMSE is the typical miss with big misses counting more, and n is how many were tested.`,
    has("placed", "alarmbotPlaced") && "The aim height was tuned on almost the same gadgets the error is measured on, so expect somewhat larger errors in other matches.",
    has("placed") && "Where the player aimed up, the turret is put on the box in that line, up to 4.5 metres away. If there is no box there, the round is left out.",
    has("placed") && "The turret's direction is predicted, not recorded: it is taken to face the nearest barrier it can see. Compared with 342 defence turrets that hurt someone, from all teams on five maps, 305 had their target inside the predicted view. A turret turned another way will be wrong. Where it has two ways in in plain sight and no recorded hits settle it, no direction is shown.",
    has("placed") && "The view is 100 degrees wide and stops at walls. Boxes are not taken into account, so it may see less. No firing range is published, so the view is cut at 50 metres.",
    has("placed", "alarmbotPlaced") && "A blue marker means 10 or more estimated spots fall within 1.5 metres of it. A white marker means 5 to 9, which is weak evidence. Markers show when you click a room with heat, for one room at a time.",
    has("placed") && "With the markers open, point at one to see what a turret there can likely see. It starts with the busiest one.",
    has("placed", "alarmbotPlaced") && of && player === EVERYONE && "With every pro player together, only spots used in 2% of the rounds or more get a marker.",
    has("turret", "placed") && "The data records no turret damage before patch 12.05 (March 2026), so older rounds are left out when damage is counted.",
    has("landing", "setup") && "Landing spots are estimated from where the player stood and aimed. Tested on 25 buy-phase swarms that hurt someone, about half were within 5 metres. Throws that bounce off a wall can be wrong.",
    has("turret", "alarmbot", "nanoswarm") && "Spots show where the player stood, not where the ability landed.",
    killjoy && "Only the time before the barriers drop is counted. If a gadget was moved, its last spot counts.",
    has("nanoswarm", "landing", "setup") && "Killjoy has two nanoswarms, so one round can count in two places.",
    killjoy && !has("alarmbot", "alarmbotPlaced", "setup") && "Damage is the only effect the data records. A gadget that spots, slows or scares off attackers without hurting them shows no damage, so check those rounds on video.",
    has("alarmbot", "alarmbotPlaced") && "The alarmbot does no damage and the data does not record when it goes off, so its effect has to be checked on video.",
    has("start") && "Spots show where the player stood at the moment the barriers drop. Players may move straight after.",
    has("start") && "The data does not record which way a player looks while holding an angle, so no direction is shown here. Choose \"When they get a kill\" to see where the shots went.",
    has("kills") && "A pointer shows the way a killing shot went: from where the player stood to where the person killed stood. Both are recorded, usually to within a metre or two. Where the line would cut through a wall, its ends are moved by the least that clears it, up to 1.5 metres each, because a recorded spot can be a split second old. Lines moved by more than half a metre, or that no such move clears, are dashed. Some of those shots may really have gone through a wall, which the data does not say.",
    has("start") && player === EVERYONE && "Two players can have an Operator in the same round, so places can add up to more than the total.",
    has("kills") && "Spots show where the player stood when they got a kill. Angles held without a kill are missing, so this is not a full picture of where they wait. Kills after the round was already won are left out.",
    of && `All pro teams means every team in the data that defended here with Killjoy, 2025 and 2026: ${teams} teams, ${players} players. Players with under 20 rounds count in the total but are not listed.`,
    fullBuysOnly && "Full buys only: rounds where the team's gear was worth 20,000 or more when the barriers dropped.",
    "Place names follow the walls, doors and barriers. The game names each place but gives no borders, so those are our reading.",
    has("setup")
      ? null
      : killjoy
      ? `Darker means more rounds. The colour is spread by about ${has("landing") ? 3 : 1.5} metres around each spot and stops at walls. It is scaled to the busiest spot in each finding, so compare findings by their numbers.`
      : "Each dot is a place a player stood. A bigger dot means it happened there more than once.",
  ].filter(Boolean);
}
