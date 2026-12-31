// "How to read this": what a finding can and cannot say. The first one is always shown, so the main limit goes first. Keep these true when the analysis changes.
import { EVERYONE, isSetup } from "./tools.js";

// Error of each estimate. The 95% CI is for the median, from the ranked errors (binomial), so it assumes no bell curve.
const ERROR = {
  placed: "median 0.2 m (95% CI 0.1 to 0.4 m), RMSE 0.4 m, maximum 1.1 m. n = 11 turrets, one Haven match",
  alarmbotPlaced: "median 0.5 m (95% CI 0.3 to 0.7 m), RMSE 0.6 m, maximum 1.0 m. n = 10 alarmbots, one Haven match",
  wire: "median 1.7 m from the person hurt to the nearest estimated wire, on 294 rounds from the maps other than Haven: 106 within 1 m, 181 within 3 m, 203 within 5 m, 9 with no wire found",
  landing: "median 4.7 m (95% CI 3.6 to 5.4 m), RMSE 8.9 m, maximum 33.3 m. n = 25 swarms that hurt someone",
};

// What a coach should know about one floor plan.
const MAP_NOTES = {
  corrode: "This is Corrode as it is since patch 13.08 (October 2026). Every match here was played before that, on the older layout.",
  abyss: "This is Abyss as it is since patch 11.08 (October 2025). Matches on the older layout are left out, so few rounds remain. A Secret and B Danger are narrow ledges over the drop, reached by a jump.",
  pearl: "This is Pearl as it is since patch 11.08 (October 2025), which changed B Site. Matches on the older layout are left out.",
  icebox: "Icebox has floors above each other. The plan is flat, so a spot can be on either one.",
  fracture: "The dashed areas are B Tunnel and A Hell, under the A Site platform. A spot inside them can be on either level.",
};

export function notesFor(tool, view, player, { only, of, teams, players, year }, id) {
  const { agent } = tool;
  const killjoy = agent === "Killjoy";
  const has = (...views) => views.includes(view);
  return [
    MAP_NOTES[id],
    has("setup") && "Turret and alarmbot rooms show where the player stood, not where the gadget landed.",
    has("cypherSetup") && "Trapwire, spycam and cyber cage rooms show where the player stood, not where the gadget ended up.",
    has("placed", "alarmbotPlaced") && `Spots are estimated: the player's aim is followed to the floor, a wall or the edge of the gadget's reach, about ${has("placed") ? "4.5" : "10"} metres. ${has("placed") ? "The 11 turrets visible" : "The 10 alarmbots"} in one Haven match were compared with the video's minimap: every room was right, and most spots were within a metre.`,
    has("wire") && "Wires are estimated: the player's aim is followed to the first wall or box, up to 20 metres away, and the wire runs straight across from there, up to 18 metres on our maps. Check a wire on video before you plan around it.",
    has("wire") && "A box the player aims over or stands on does not stop the wire. In a doorway with a barrier it is taken to run across the door. A wire that fits nowhere is left out: between 1 in 20 and 1 in 3, depending on the map.",
    has("wire") && `Margin of error in full: ${ERROR.wire}. Only wires that hurt someone can be tested, and with two wires out the nearer one is taken. By the player's own spot 64 of the 294 are within 3 metres. Pearl did worst.`,
    has("wire") && "Click a room with heat to see the ways the wire was put there. Each line is one way: both ends within 3 metres of the line drawn. A thicker line means more rounds, and a dashed one has under 10, which is weak evidence. Point at a line for its own rounds.",
    has("wire") && of && player === EVERYONE && "With every pro player together, only ways used by two or more players, in 10 rounds and 1% of all rounds, get a line.",
    ERROR[view] && !has("wire") && `Margin of error in full: ${ERROR[view]}. Half of the tested estimates missed by less than the median. The 95% confidence interval (CI) is the range that likely holds the true median. RMSE is the typical miss with big misses counting more, and n is how many were tested.`,
    has("placed", "alarmbotPlaced") && "The aim height was tuned on almost the same gadgets the error is measured on, so expect somewhat larger errors in other matches.",
    has("placed") && "Where the player aimed up, the turret is put on the box in that line, up to 4.5 metres away. If there is a thin wall instead, it goes on top of the wall and looks out over it. If there is neither, the round is left out.",
    has("placed") && "The turret's direction is predicted, not recorded: it is taken to face the nearest barrier it can see. Two rooms on Fracture are the exception: from A Site it is taken to face A Drop, which is our reading of the game with no recorded hit to test it, and from B Generator it faces B Arcade, where all 4 recorded hits went. Compared with 342 defence turrets that hurt someone, from all teams on five maps, 305 had their target inside the predicted view. For the outlined circle, the map counts the players its turrets hit and how many of them were in the view; a player counts once a round. A turret turned another way will be wrong. Where it has two ways in in plain sight and no recorded hits settle it, no direction is shown.",
    has("placed") && "The view is 100 degrees wide. It stops at walls and at boxes taller than a player. Box heights are measured from where players stood in pro matches. A box with no height, or one that real kills often go past, does not stop it. No firing range is published, so the view is cut at 50 metres.",
    has("placed", "alarmbotPlaced") && "A blue circle means 10 or more estimated spots fall within 1.5 metres of it. A white circle means 5 to 9, which is weak evidence. Zoomed in, the ring round it is our margin of error. Circles show when you click a room with heat, for one room at a time.",
    has("placed") && "With the circles open, point at one to see what a turret there can likely see. It starts with the busiest one.",
    has("placed", "alarmbotPlaced") && of && player === EVERYONE && "With every pro player together, only spots used in 2% of the rounds or more get a circle.",
    has("turret", "placed") && "The data records no turret damage before patch 12.05 (March 2026), so older rounds are left out when damage is counted.",
    has("landing", "setup") && "Landing spots are estimated from where the player stood and aimed. Tested on 25 buy-phase swarms that hurt someone, about half were within 5 metres. Throws that bounce off a wall can be wrong.",
    has("turret", "alarmbot", "nanoswarm", "trapwire", "spycam", "cage") && "Spots show where the player stood, not where the ability landed.",
    agent && "Only the time before the barriers drop is counted. If a gadget was moved, its last spot counts.",
    agent && "Rounds where a gadget was only put down after the barriers dropped count in the total, but not for any place. How many there were is said beside the finding, and a whole setup calls them \"placed later\". Half of them come within 2 seconds of the barriers dropping.",
    has("wire", "trapwire", "cypherSetup") && "Cypher has two trapwires, so one round can count in two places. If one was moved, the last two put down count.",
    has("cage", "cypherSetup") && "Cypher has two cyber cages, so one round can count in two places. The smoke comes up later, when Cypher sets it off, and that moment is not shown here.",
    agent === "Cypher" && "The data does not record which wall a wire is on, where the spycam looks, or which trapwire did damage. Check them on video.",
    has("nanoswarm", "landing", "setup") && "Killjoy has two nanoswarms, so one round can count in two places.",
    killjoy && !has("alarmbot", "alarmbotPlaced", "setup") && "Damage is the only effect the data records. A gadget that spots, slows or scares off attackers without hurting them shows no damage, so check those rounds on video.",
    has("alarmbot", "alarmbotPlaced") && "The alarmbot does no damage and the data does not record when it goes off, so its effect has to be checked on video.",
    has("start") && "Spots show where the player stood at the moment the barriers drop. Players may move straight after.",
    has("start") && "Where they likely watch is predicted, not recorded. It is the way most pro Operator shots went from within 5 metres of that spot, in the first 40 seconds of a defence round. Point at a circle for the view: 50 degrees wide. It stops at walls and at boxes taller than a player. Box heights are measured from where players stood in pro matches. A box with no height, or one that real kills often go past, does not stop it. No view shows where there are under 5 such shots or no angle has most of them.",
    has("start") && "Tested on early kills from series the prediction had not seen: 487 of 517 went within 25 degrees of it. Only shots that killed can be counted, so an angle held without a kill is missing. Source: GRID match files of every pro team, 2025 and 2026, 3,219 Operator kills. Choose \"When they get a kill\" to see this team's own shots.",
    has("start") && "Saved means the player already had the Operator when the buy phase opened, so it was carried over from the round before. Any other was bought, or bought by a teammate and dropped.",
    has("kills") && "Point at a dot for a dashed line from where the player stood to the X, where the person killed stood. Both are recorded, usually to within a metre or two.",
    has("kills") && "The dashed view round a shot is 50 degrees wide and centred on the shot, as the data does not record where a player looks. It also stops at tall boxes, except one the shot itself went past. Where the line would cut through a wall, its ends are moved by the least that clears it, up to 1.5 metres each, because a recorded spot can be a split second old. Lines moved by more than half a metre, or that no such move clears, are dotted. Some of those shots may really have gone through a wall, which the data does not say.",
    has("kills") && "Play shows everyone who started a round with the Operator, all rounds at once, until they died or the round was won. It is not their full movement: the data records where players are only when something happens in the match, and while a player runs that spot is usually about 2 metres off. A black dot was seen in the last 3 seconds, or is on a straight line between two spots at most 3 seconds apart. A white dot is the last known spot. A player who dropped the Operator is still followed.",
    has("start") && player === EVERYONE && "Two players can have an Operator in the same round, so places can add up to more than the total.",
    has("kills") && "Spots show where the player stood when they got a kill. Angles held without a kill are missing, so this is not a full picture of where they wait. Kills after the round was already won are left out.",
    year && `Only matches from ${year} are counted, the last year this team has in the data.`,
    of && `All pro teams means every team in the data that defended here with ${agent}, 2025 and 2026: ${teams} teams, ${players} players. Players with under 20 rounds count in the total but are not listed.`,
    agent && !only && "By buy: pistol means rounds 1 and 13. A full buy means the team's gear was worth 20,000 or more when the barriers dropped, and a low buy is anything less, so it covers both ecos and half buys. Each share is out of the rounds of that kind with this agent.",
    agent && !isSetup(view) && "Same rounds, whole setup: counted round by round, so it shows what really stood on the map together. Its room names are where the player stood.",
    only === "full buy" && "Full buys only: rounds where the team's gear was worth 20,000 or more when the barriers dropped.",
    only === "low buy" && "Low buys only: rounds where the team's gear was worth less than 20,000 when the barriers dropped, without the pistol rounds. Ecos and half buys are both in it.",
    only === "pistol" && "Pistols only: rounds 1 and 13.",
    "Place names follow the walls, doors and barriers. The game names each place but gives no borders, so those are our reading.",
    isSetup(view)
      ? null
      : agent
      ? `Darker means more rounds. The colour is spread by about ${has("landing") ? 3 : 1.5} metres around each ${has("wire") ? "wire" : "spot"} and stops at walls. It is scaled to the busiest spot in each finding, so compare findings by their numbers.`
      : has("kills")
        ? "Each dot is a place a player stood. A bigger dot means it happened there more than once."
        : "Each circle is a place players with the Operator stood as the round started, and its number is how many times. Places close together share one circle, set on the busiest. Zoom in to split them.",
  ].filter(Boolean);
}
