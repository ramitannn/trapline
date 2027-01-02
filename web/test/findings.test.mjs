import assert from "node:assert/strict";
import { test } from "node:test";
import { byBuy, setupsWith, proofOf, spotsIn, clock, context, distinct, evidence, facts, headline, placedLater, setupMarks, targets } from "../src/lib/findings.js";
import { COUNTERS, countersFor } from "../src/lib/counters.js";
import { lasts, momentOf, whereAt } from "../src/lib/playback.js";
import { joinDots, killDots, labelPoint, onScreen, reach, siteLetters } from "../src/lib/mapLayout.js";
import { matching } from "../src/lib/search.js";
import { isKills, isStarts, resolve, TOOLS, utilityOf } from "../src/lib/tools.js";
import { notesFor } from "../src/lib/notes.js";
import { MAX, move, reveal, whole, zoom } from "../src/lib/zoom.js";

// Made-up rounds, never match data: this file is public.
const rounds = (n, match = 0) => Array.from({ length: n }, (_, i) => [match, i + 1]);
const matches = [{ series: "1", opponent: "Team A", date: "2026-01-02" }, { series: "2", opponent: "Team B", date: "2026-02-03" }];
const map = { defence: 40, matches };

test("a round with two kills counts once", () => {
  assert.equal(distinct([[0, 3], [0, 3], [1, 3]]), 2);
});

test("every tool is an agent's ability or a weapon, never both", () => {
  for (const t of TOOLS) assert.notEqual(!!t.agent, !!t.weapon, t.id);
});

test("victims are counted by room, busiest first", () => {
  assert.equal(targets([[0, 0, 1, 1, "X"], [0, 0, 1, 1, "Y"], [0, 0, 1, 1, "Y"]]), "Y (2), X (1)");
});

test("under 10 rounds is weak, 10 is enough", () => {
  const of = (n) => facts({ total: 20, areas: [{ name: "X", rounds: rounds(n) }] }, map);
  assert.equal(of(9).trust.weak, true);
  assert.equal(of(10).trust.weak, false);
  assert.deepEqual(of(10).often, { value: "50%", detail: "10 of 20 rounds" });
});

test("more than two places in the lead means no favourite", () => {
  const areas = ["X", "Y", "Z"].map((name) => ({ name, rounds: rounds(4) }));
  assert.match(headline("start", "p", { total: 12, areas }), /^No favourite spot: 4 rounds each from 3 places/);
  assert.equal(headline("start", "p", { total: 12, areas: areas.slice(1) }), "No clear favourite yet: Y and Z lead with 4 each of 12 rounds.");
  assert.equal(headline("start", "p", { total: 30, areas: [{ name: "X", rounds: rounds(10) }] }), "p starts most often at X.");
});

test("setup headline names a strong favourite and leaves weak or tied wording alone", () => {
  const found = { total: 20, areas: [{ name: "C Garage turret, B Site alarmbot", rounds: rounds(12) }] };
  assert.equal(headline("setup", "Everyone", found), "Killjoy's most common setup: C Garage turret, B Site alarmbot.");
  assert.equal(headline("setup", "Jazzyk1ns", found), "Jazzyk1ns's most common setup: C Garage turret, B Site alarmbot.");
  assert.equal(headline("setup", "Everyone", { total: 20, areas: [{ ...found.areas[0], rounds: rounds(3) }] }),
    "No clear favourite yet: C Garage turret, B Site alarmbot leads with 3 of 20 rounds.");
  assert.equal(headline("setup", "Everyone", { total: 20, areas: [
    { name: "A setup", rounds: rounds(10) }, { name: "B setup", rounds: rounds(10) },
  ] }), "Killjoy's most common setups: A setup and B setup.");
});

test("setup context explains estimated swarm landings", () => {
  const found = { total: 1, areas: [{ name: "A setup", rounds: rounds(1) }] };
  assert.equal(context("setup", "Everyone", found, map), 'Set up before the round starts. "Placed later" means after the barriers dropped. Nanoswarm spots are estimated.');
});

test("setup map marks combine colocated roles and keep a no-alarmbot setup", () => {
  assert.deepEqual(setupMarks({
    rounds: rounds(12), turret: "C Garage", alarmbot: "B Site",
    swarms: [{ name: "B Site", rounds: rounds(10) }, { name: "C Site", rounds: rounds(3) }],
  }), [
    { name: "C Garage", lines: ["Turret", "12 of 12 rounds"], rest: ["Turret", "12 of 12 rounds"], part: true, n: 12, weak: false },
    { name: "B Site", lines: ["Alarmbot: every round", "Nanoswarm: 10 of 12 rounds"], rest: ["Alarmbot", "12 of 12 rounds"], part: true, n: 12, weak: false },
    { name: "C Site", lines: ["Nanoswarm", "3 of 12 rounds"], rest: [], part: false, n: 3, weak: true },
  ]);
  assert.deepEqual(setupMarks({ rounds: rounds(5), turret: "C Garage", alarmbot: null, swarms: [] }), [
    { name: "C Garage", lines: ["Turret", "5 of 5 rounds"], rest: ["Turret", "5 of 5 rounds"], part: true, n: 5, weak: true },
  ]);
});

test("a setup room writes equal counts once, and a label names utilities but not weapons", () => {
  const [mark] = setupMarks({ rounds: rounds(12), turret: "X", alarmbot: "X", swarms: [{ name: "X", rounds: rounds(12) }] });
  assert.deepEqual(mark.lines, ["Turret, Alarmbot, Nanoswarm", "12 of 12 rounds"]);
  assert.deepEqual(["placed", "turret", "alarmbotPlaced", "landing", "wire", "spycam", "cage", "start", "kills"].map(utilityOf),
    ["Turret", "Turret", "Alarmbot", "Nanoswarm", "Trapwire", "Spycam", "Cyber Cage", undefined, undefined]);
});

test("no kills in a time window still reads as a sentence", () => {
  const found = { total: 0, areas: [] };
  assert.equal(headline("kills", "p", found), "No Operator kills by p in this time.");
  assert.equal(facts(found, map).often.value, "0%");
});

test("Operator start context names full-buy defence rounds", () => {
  const found = { total: 3, areas: [{ name: "A Site", rounds: rounds(3) }] };
  assert.equal(context("start", "edith", found, { defence: 72, only: "full buy" }),
    "edith has an Operator at the start of 3 of 72 full buy defence rounds here.");
});

test("a counter card counts each round once, says when it is weak, and is left out without rounds", () => {
  const { player } = COUNTERS.haven[2];
  const views = { start: { [player]: { "Any time": { total: 20, areas: [{ name: "C Site", rounds: rounds(4) }, { name: "A Site", rounds: rounds(6) }, { name: "B Site", rounds: rounds(9, 1) }] } } } };
  const cards = countersFor("haven", views);
  assert.deepEqual(cards.map((c) => [c.tool, c.count, c.total, c.weak, c.place]), [["operator", 6, 20, true, "C Site"]]);
  assert.deepEqual(countersFor("split", views), []);
});

test("evidence groups rounds by match and notes damage and repeat kills", () => {
  const group = { rounds: [[0, 2], [1, 5]], hits: [[1, 5, 30, 45]] };
  assert.deepEqual(evidence("turret", group, matches).map((m) => m.rounds), [[{ number: 2, note: "" }], [{ number: 5, note: "45 damage at 1:10" }]]);
  assert.equal(evidence("kills", { rounds: [[0, 2], [0, 2]] }, matches)[0].rounds[0].note, "2 kills");
});

test("the clock counts down from 1:40 and stops at zero", () => {
  assert.deepEqual([0, 35, 120].map(clock), ["1:40", "1:05", "0:00"]);
});

test("a choice the map does not have falls back to one it has", () => {
  const views = { start: { someone: { "Any time": { total: 1, areas: [] } } } };
  const now = resolve(views, { tool: "turret", view: "placed", player: "nobody", time: "60s+" });
  assert.deepEqual([now.tool.id, now.mode.view, now.player, now.time], ["operator", "start", "someone", "Any time"]);
});

test("Arc Rose is shown by where the player stood when it flashed, in the round and not before it", () => {
  const found = { total: 20, areas: [{ name: "X", rounds: Array.from({ length: 12 }, (_, i) => [0, i + 1]) }, { name: "Y", rounds: [[0, 1], [0, 13]] }] };
  const { tool, mode } = resolve({ rose: { Everyone: { "Any time": found } } }, {});
  assert.equal(headline(mode.view, "Everyone", found), "Vyse sets off Arc Rose most often from X.");
  assert.match(context(mode.view, "Everyone", found, {}), /^Used in 13 of 20 rounds with Vyse on defence\./);
  const notes = notesFor(tool, mode.view, "Everyone", {}, "lotus");
  assert.match(notes[0], /not where the rose was/);
  assert.ok(!notes.some((note) => note.startsWith("Only the time before the barriers drop")));
});

test("a player with a number for a name does not come before everyone", () => {
  const found = { total: 1, areas: [] };
  const now = resolve({ shear: { Everyone: { "Any time": found }, 332: { "Any time": found } } }, {});
  assert.equal(now.player, "Everyone");
});

test("Vyse's Shear and Razorvine show where the player stood without a whole setup note", () => {
  const found = { total: 6, areas: [] };
  const people = { Everyone: { "Any time": found } };
  const both = resolve({ shear: people, shearPlaced: people, razorvine: people, vines: people }, {});
  assert.deepEqual(both.tools.map((t) => t.modes[0].view), ["shearPlaced", "vines"]); // the estimate opens first
  const estimated = both.tools.map((t) => notesFor(t, t.modes[0].view, "Everyone", {}, "lotus")[0]);
  assert.match(estimated[0], /^Shear walls are estimated: each is drawn across the doorway .* nothing in the data can test them/);
  assert.match(estimated[1], /^Landing spots are estimated/);
  const often = { total: 20, areas: [{ name: "X", rounds: Array.from({ length: 12 }, (_, i) => [0, i + 1]) }] };
  assert.equal(headline("shearPlaced", "Everyone", often), "Vyse's Shear is most often in X.");
  assert.equal(headline("vines", "Everyone", often), "Vyse's Razorvine lands in X most of the time.");
  const now = resolve({ shear: people, razorvine: people }, {});
  assert.deepEqual(now.tools.map(({ id, agent, modes }) => [id, agent, modes.map(({ name }) => name)]), [
    ["shear", "Vyse", ["Where they stood"]], ["razorvine", "Vyse", ["Where they stood"]],
  ]);
  const notes = Object.fromEntries(now.tools.map((tool) => [tool.id, notesFor(tool, tool.modes[0].view, "Everyone", {}, "lotus")]));
  assert.ok(Object.values(notes).every((list) => list.includes("Spots show where the player stood, not where the ability landed.")));
  assert.ok(notes.shear[0].startsWith("Spots show where the player stood")); // the first note is the one always shown
  assert.ok(notes.shear.includes("The data does not record when the Shear goes off, so its effect has to be checked on video."));
  assert.ok(!notes.shear.some((note) => note.includes("two Razorvines")));
  assert.ok(notes.razorvine.includes("Vyse has two Razorvines, so one round can count in two places."));
  const chamber = notesFor(TOOLS.find((tool) => tool.id === "trip"), "trip", "Everyone", {}, "lotus");
  assert.ok([...Object.values(notes).flat(), ...chamber].every((note) => !note.startsWith("Same rounds, whole setup:")));
});

test("Viper's Toxic Screen and Poison Cloud show where the player stood without a whole setup note", () => {
  const found = { total: 6, areas: [{ name: "B Site", rounds: rounds(4) }] };
  const people = { Everyone: { "Any time": found } };
  const now = resolve({ screen: people, cloud: people }, {});
  assert.deepEqual(now.tools.map(({ id, agent, modes }) => [id, agent, modes.map(({ name }) => name)]), [
    ["screen", "Viper", ["Where they stood"]], ["cloud", "Viper", ["Where they stood"]],
  ]);
  const notes = Object.fromEntries(now.tools.map((tool) => [tool.id, notesFor(tool, tool.modes[0].view, "Everyone", {}, "made-up-map")]));
  assert.ok(Object.values(notes).every((list) => list[0] === "Spots show where the player stood, not where the ability landed."));
  assert.ok(notes.screen.includes("Toxic Screen is long and passes through walls, so its line can be far from the spot."));
  assert.ok(Object.values(notes).every((list) => list.includes("This page does not show when the gas goes up or comes down, so check that on video.")));
  assert.ok(Object.values(notes).every((list) => !list.some((note) => note.startsWith("Same rounds, whole setup:"))));
  const early = (list) => list.some((note) => note.startsWith("Only the time before the barriers drop"));
  assert.deepEqual([early(notes.screen), early(notes.cloud)], [true, false]); // the cloud also counts just after the drop
  assert.ok(notes.cloud.some((note) => note.startsWith("Poison Cloud counts up to 2 seconds after the barriers drop")));
  assert.match(context("cloud", "Everyone", found, {}), /^Placed before the round starts or in its first 2 seconds\./);
});

test("Viper's estimated wall opens first, says where it starts and how far to trust it", () => {
  const found = { total: 20, areas: [{ name: "B Stairs", rounds: rounds(12) }] };
  const people = { Everyone: { "Any time": found } };
  const { tool, mode } = resolve({ screen: people, screenPlaced: people }, {});
  assert.deepEqual([tool.id, mode.view, mode.estimated], ["screen", "screenPlaced", true]);
  assert.equal(headline(mode.view, "Everyone", found), "Viper's Toxic Screen starts most often from B Stairs.");
  assert.match(context(mode.view, "Everyone", found, {}), /Places are where the player stood, and the colour shows the floor the wall runs over\./);
  const [split, bind] = ["split", "bind"].map((id) => notesFor(tool, mode.view, "Everyone", {}, id));
  assert.match(split[0], /^Walls are estimated: .* 60 metres long/);
  assert.ok(split.some((note) => note.startsWith("Margin of error in full: median 0.3 m sideways")));
  assert.ok(!split.includes("Spots show where the player stood, not where the ability landed."));
  assert.deepEqual([split, bind].map((list) => list.some((note) => note.includes("teleporter"))), [false, true]);
});

test("the map zooms at the pointer, cannot be dragged out of sight and only jumps to a room out of view", () => {
  const box = [-100, -200, 400, 200];
  const near = zoom(box, whole(box), 2, [0, -150]);
  assert.deepEqual(near, { k: 2, x: -50, y: -175 }); // the pointer was a quarter in, and still is
  assert.deepEqual(zoom(box, near, 0.1), whole(box));
  assert.equal(zoom(box, near, 100).k, MAX);
  assert.deepEqual(move(box, near, 9999, -9999), { k: 2, x: 200, y: -250 });
  assert.equal(reveal(box, near, [0, -150]), near);
  assert.deepEqual(reveal(box, near, [290, -10]), { k: 2, x: 190, y: -60 });
});

test("a gadget opens on where it ended up, not on where the player stood", () => {
  const people = { Everyone: { "Any time": {} } };
  const views = { turret: people, placed: people, alarmbot: people, alarmbotPlaced: people, nanoswarm: people, landing: people };
  const opens = (tool) => resolve(views, { tool }).mode;
  assert.deepEqual(["turret", "alarmbot", "nanoswarm"].map((t) => opens(t).view), ["placed", "alarmbotPlaced", "landing"]);
  assert.ok(["turret", "alarmbot", "nanoswarm"].every((t) => opens(t).estimated && opens(t).margin));
});

test("most of the time means over half the rounds", () => {
  const found = (total) => ({ total, areas: [{ name: "C Garage", rounds: rounds(12) }] });
  assert.equal(headline("placed", "Everyone", found(23)), "Killjoy's turret is in C Garage most of the time.");
  assert.equal(headline("placed", "Everyone", found(24)), "Killjoy's turret is in C Garage most often.");
});

test("turret damage is counted only in rounds whose patch records it", () => {
  const old = { defence: 40, matches: [{ ...matches[0], turretDamage: false }, { ...matches[1], turretDamage: true }] };
  const found = { total: 7, areas: [{ name: "X", rounds: [...rounds(4), ...rounds(3, 1)], hits: [[1, 2, 30, 45]] }] };
  assert.match(context("placed", "p", found, old), /It did damage in 1 of 3 rounds that could show it\. The data has no turret damage before patch 12\.05/);
  assert.match(context("landing", "p", found, old), /It did damage in 1 of 7 rounds\.$/);
});

test("a setup without a turret still marks the rest", () => {
  assert.deepEqual(setupMarks({ rounds: rounds(12), turret: null, alarmbot: "B Site", swarms: [] }).map((m) => m.name), ["B Site"]);
});

test("a site drawn in two parts gets one letter, in the middle", () => {
  const plan = { sites: [[0, 0, 100, 100], [100, 0, 200, 100], [1000, 0, 1100, 50]], labels: { "A Site": [60, 50], "B Site": [1000, 0], "A Main": [150, 50] } };
  assert.deepEqual(siteLetters(plan), [{ letter: "A", at: [100, 50] }, { letter: "B", at: [1050, 25] }]);
});

test("search ignores capitals and accents, and finds a player by team", () => {
  const list = [{ name: "KRÜ Esports" }, { name: "Cloud9" }, { name: "Everyone" }, { name: "ann", also: "LEVIATÁN" }];
  const find = (typed) => matching(list, typed).map((o) => o.name);
  assert.deepEqual([find("kru"), find(" CLOUD"), find("leviatan"), find("zzz"), find("").length], [["KRÜ Esports"], ["Cloud9"], ["ann"], [], 4]);
});

test("a player walks between close points, then waits at the last known spot", () => {
  const track = [0, 1, "p", 20, [[0, 0, 0, 0], [2, 100, 0, 1], [12, 900, 0, 0]]];
  assert.deepEqual(whereAt(track, 1), { at: [50, 0], sure: true, trail: [[0, 0], [50, 0]] });
  assert.deepEqual(whereAt(track, 10), { at: [100, 0], sure: false, trail: [[100, 0], [100, 0]] });
  assert.deepEqual(whereAt(track, 12), { at: [900, 0], sure: true, trail: [[900, 0], [900, 0]] });
  assert.equal(whereAt(track, 21), null);
  assert.equal(lasts({ tracks: [track], areas: [{ shots: [[0, 0, 1, 1, "X", 0, 33]] }, {}] }), 33);
});

test("the agent and a saved Operator are told, by round and in all", () => {
  const held = [[0, 1, "ann", "neon", true], [0, 2, "ann", "neon", false], [1, 1, "ann", "kay/o", false]];
  const found = { total: 3, held, areas: [{ name: "X", rounds: [[0, 1], [0, 2], [1, 1]] }] };
  assert.equal(context("start", "ann", found, map), "ann has an Operator at the start of 3 of 40 defence rounds here. Agent, by rounds: Neon 2, KAY/O 1. Saved from the round before in 1 of 3.");
  assert.deepEqual(evidence("start", found.areas[0], matches, held).map((m) => m.rounds.map((r) => r.note)), [["Neon, saved", "Neon"], ["KAY/O"]]);
  const two = evidence("start", found.areas[0], matches, [...held, [0, 1, "bo", "jett", false]]);
  assert.equal(two[0].rounds[0].note, "ann, Neon, saved and bo, Jett");
});

test("a label sits above its likely spots and stays on screen", () => {
  const seen = [0, 0, 1000, 1000];
  assert.deepEqual(labelPoint([500, 500], null, seen, 100, 50), [500, 500]);
  assert.deepEqual(labelPoint([0, 0], { x: 400, y: 300, width: 200 }, seen, 100, 50), [500, 250]);
  assert.deepEqual(labelPoint([990, -40], null, seen, 100, 50), [900, 50]);
});

test("a room off the screen shows no label", () => {
  const room = [[[0, 0], [100, 0], [100, 100], [0, 100]]];
  assert.equal(onScreen(room, [50, 50, 500, 500]), true);
  assert.equal(onScreen(room, [200, 0, 500, 500]), false);
  assert.equal(onScreen(room, [0, 200, 500, 500]), false);
});

test("each room with likely spots gets one box that holds them all", () => {
  const usual = [{ room: "X", at: [0, 0] }, { room: "X", at: [2000, 100] }, { room: "Y", at: [50, 50] }];
  assert.deepEqual(reach(usual), [{ name: "X", x: -250, y: -400, width: 2500, height: 900 }, { name: "Y", x: -400, y: -400, width: 900, height: 900 }]);
});

test("the busiest spot is explained until another in the same room is pointed at", () => {
  const [a, b, c] = [{ room: "X", rounds: 5 }, { room: "X", rounds: 9 }, { room: "Y", rounds: 20 }];
  const found = { usual: [a, b, c] };
  assert.equal(spotsIn(found, "X").spot, b);
  assert.equal(spotsIn(found, "X", a).spot, a);
  assert.equal(spotsIn(found, "X", c).spot, b);
  assert.equal(spotsIn({}, "X").spot, null);
});

test("each shot belongs to the nearest kill dot, and a repeated dot keeps all of its shots", () => {
  const [a, b] = [[0, 0, 2], [1000, 0, 1]];
  const areas = [{ name: "X", shots: [[10, 0, 5, 5], [-90, 20, 9, 9]] }, { name: "Y", shots: [[900, 50, 7, 7]] }];
  assert.deepEqual(killDots({ dots: [a, b], areas }).map((k) => [k.dot, k.room, k.shots.length]), [[a, "X", 2], [b, "Y", 1]]);
  assert.deepEqual(killDots({ areas: [{ name: "X" }] }), []);
});

test("close start spots share one circle and no round is lost", () => {
  const dots = [[0, 0, 1], [100, 0, 3], [1000, 0, 2]];
  assert.deepEqual(joinDots(dots, 300), [[100, 0, 4], [1000, 0, 2]]);
  assert.equal(joinDots(dots, 50).length, 3);
  assert.deepEqual(joinDots([[0, 0, 1, { to: "A" }], [100, 0, 3, { to: "B" }]], 300), [[100, 0, 4, { to: "B" }]]); // the busiest one's view is kept
  assert.deepEqual(joinDots([[0, 0, 1, { to: "A" }], [100, 0, 3, {}]], 300), [[100, 0, 4, { to: "A" }]]); // unless it has none
  assert.deepEqual(dots[1], [100, 0, 3]); // the data itself is untouched
});

test("a Cypher setup marks both wires, the spycam and the cyber cages, and names Cypher", () => {
  const setup = { name: "Two X trapwires, Y spycam", rounds: rounds(12), wires: ["X", "X"], camera: "Y", cages: [{ name: "Y", rounds: rounds(4) }, { name: "Z", rounds: rounds(3) }] };
  assert.deepEqual(setupMarks(setup), [
    { name: "X", lines: ["Two trapwires", "12 of 12 rounds"], rest: ["Two trapwires", "12 of 12 rounds"], part: true, n: 12, weak: false },
    { name: "Y", lines: ["Spycam: every round", "Cyber Cage: 4 of 12 rounds"], rest: ["Spycam", "12 of 12 rounds"], part: true, n: 12, weak: false },
    { name: "Z", lines: ["Cyber Cage", "3 of 12 rounds"], rest: [], part: false, n: 3, weak: true },
  ]);
  assert.equal(headline("cypherSetup", "Everyone", { total: 20, areas: [setup] }), "Cypher's most common setup: Two X trapwires, Y spycam.");
  const of = { total: 20, areas: [{ name: "X", rounds: rounds(12) }] };
  assert.equal(headline("cage", "Everyone", of), "Cypher places a cyber cage most often from X.");
  assert.equal(headline("wire", "Everyone", of), "Cypher's trapwire is most often in X.");
  assert.equal(headline("spycam", "p", of), "p places the spycam most often from X.");
  assert.match(context("trapwire", "Everyone", of, { ...map, of: {}, teams: 2, players: 3 }), /^2 teams, 3 Cypher players\./);
});

test("a turret view says how many real hits agree with it", () => {
  assert.equal(proofOf({ hits: [33, 45, "C Garage"] }), "Of 45 players hit from here, 33 were in that view. The rest were most often in C Garage.");
  assert.equal(proofOf({ hits: [1, 1, null] }), "Of 1 player hit from here, 1 was in that view (weak evidence).");
  assert.match(proofOf({ hits: [0, 0, null] }), /^No recorded hits/);
});

test("a place is counted on each kind of buy, out of the rounds with the agent", () => {
  const of = [{ buys: "pllffffffffffp" }];
  const setups = { areas: [{ name: "X turret", rounds: rounds(13) }, { name: "Y turret", rounds: [[0, 14]] }] };
  assert.deepEqual(byBuy({ rounds: [[0, 1], [0, 2], [0, 4], [0, 5], [0, 5]] }, setups, of), [["Pistol", "50%", "1 of 2, weak"], ["Low buy", "50%", "1 of 2, weak"], ["Full buy", "20%", "2 of 10"]].map(([name, value, detail]) => ({ name, value, detail })));
  assert.deepEqual(byBuy({ rounds: rounds(1) }, setups, [{}]), []); // data from before buys were exported
});

test("a gadget's setups are matched round by round, not by how common each is", () => {
  const setups = { areas: [{ name: "A", rounds: rounds(9) }, { name: "B", rounds: [[0, 10], [0, 11], [0, 12]] }, { name: "C", rounds: [[1, 1]] }] };
  assert.deepEqual(setupsWith({ rounds: [[0, 9], [0, 10], [0, 11], [0, 11]] }, setups), [{ name: "B", n: 2 }, { name: "A", n: 1 }]);
});

test("Chamber's ult is named as such and stays out of the Operator's words", () => {
  const found = { total: 11, of: 40, areas: [{ name: "X", rounds: [...rounds(11), [0, 1]] }] };
  assert.equal(headline("ult", "Everyone", found), "Chamber's ult kills come most from X.");
  assert.equal(headline("ult", "p", { total: 0, areas: [] }), "No ult kills by p in this time.");
  assert.match(context("ult", "Everyone", found, map), /^12 kills in 11 rounds, out of 40 with Chamber/);
  assert.equal(evidence("ult", found.areas[0], matches)[0].rounds[0].note, "2 kills");
  assert.deepEqual(["ult", "kills", "anchor", "start"].map(isKills), [true, true, false, false]);
  assert.deepEqual(["ultStart", "start", "ult"].map(isStarts), [true, true, false]);
  assert.equal(headline("ultStart", "Everyone", found), "In rounds where the ult is used, Chamber starts most often at X.");
  assert.match(context("ultStart", "Everyone", found, map), /^The ult was used in 11 of 40 rounds with Chamber on defence\. .* not where the ult was drawn\.$/);
});

test("a view with no rounds is not offered", () => {
  const people = { Everyone: { "Any time": {} } };
  const both = resolve({ ultStart: people, ult: people }, {});
  assert.deepEqual([both.mode.view, both.tool.modes.length], ["ultStart", 2]);
  const { tool, mode } = resolve({ ultStart: people }, { tool: "ult", view: "ult" });
  assert.deepEqual([mode.view, tool.modes.length], ["ultStart", 1]);
});

test("the anchor says it is known only from teleports, and the Trademark claims no margin", () => {
  const found = { total: 12, of: 30, areas: [{ name: "X", rounds: rounds(12) }] };
  assert.equal(headline("anchor", "Everyone", found), "When Chamber teleports, the anchor is most often in X.");
  assert.match(context("anchor", "p", found, map), /12 of 30 rounds with Chamber/);
  const people = { Everyone: { "Any time": {} } };
  const { tool, mode } = resolve({ tripPlaced: people, trip: people }, {});
  assert.deepEqual([mode.view, mode.estimated, mode.margin], ["tripPlaced", true, undefined]);
  assert.ok(notesFor(tool, "tripPlaced", "Everyone", {}, "haven").some((n) => n.includes("nothing in the data can test them")));
});

test("a replay shows who is alive, who fell, the bomb, and an ability only just after its use", () => {
  const round = { players: [[1, "killjoy", "a", 60, [[0, 0, 0, 0], [2, 100, 0, 1]]], [0, "jett", "b", 10, [[0, 500, 0, 0]]]], kills: [[10, 100, 0, 500, 0, 1]], casts: [[4, 0, "nano-swarm"]], plant: [30, 7, 8] };
  const early = momentOf(round, 5);
  assert.deepEqual(early.players.map((p) => [p.own, p.agent, p.used, p.sure]), [[true, "killjoy", "nano swarm", true], [false, "jett", undefined, false]]);
  assert.deepEqual([early.kills, early.plant], [[], null]);
  const late = momentOf(round, 31);
  assert.deepEqual([late.players.length, late.kills[0].fresh, late.kills[0].own, late.plant], [1, false, false, [7, 8]]);
});

test("a gadget placed after the start is shown, not called missing", () => {
  const setup = { rounds: rounds(12), turret: "X", alarmbot: null, swarms: [], late: [{ gadget: "Alarmbot", name: "Y", rounds: rounds(8) }] };
  assert.deepEqual(setupMarks(setup).find((m) => m.name === "Y").lines, ["Alarmbot after the start", "8 of 12 rounds"]);
  const found = { total: 20, areas: [{ name: "B Site", rounds: rounds(12) }], later: [["B Site", 5], ["A Site", 2]] };
  assert.match(placedLater(found), /In 7 more rounds it was only placed after the start, most often from B Site \(5\)\./);
  assert.equal(placedLater({ total: 20, areas: [] }), "");
});
