import assert from "node:assert/strict";
import { test } from "node:test";
import { spotsIn, clock, context, distinct, evidence, facts, headline, setupMarks, targets } from "../src/lib/findings.js";
import { COUNTERS, countersFor } from "../src/lib/counters.js";
import { labelPoint, reach, siteLetters } from "../src/lib/mapLayout.js";
import { resolve, TOOLS } from "../src/lib/tools.js";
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
  assert.equal(context("setup", "Everyone", found, map), "Set up before the round starts. Nanoswarm spots are estimated.");
});

test("setup map marks combine colocated roles and keep a no-alarmbot setup", () => {
  assert.deepEqual(setupMarks({
    rounds: rounds(12), turret: "C Garage", alarmbot: "B Site",
    swarms: [{ name: "B Site", rounds: rounds(10) }, { name: "C Site", rounds: rounds(3) }],
  }), [
    { name: "C Garage", lines: ["Turret"], part: true, n: 12, weak: false },
    { name: "B Site", lines: ["Alarmbot", "Swarm 10 of 12"], part: true, n: 12, weak: false },
    { name: "C Site", lines: ["Swarm 3 of 12"], part: false, n: 3, weak: true },
  ]);
  assert.deepEqual(setupMarks({ rounds: rounds(5), turret: "C Garage", alarmbot: null, swarms: [] }), [
    { name: "C Garage", lines: ["Turret"], part: true, n: 5, weak: true },
  ]);
});

test("no kills in a time window still reads as a sentence", () => {
  const found = { total: 0, areas: [] };
  assert.equal(headline("kills", "p", found), "No Operator kills by p in this time.");
  assert.equal(facts(found, map).often.value, "0%");
});

test("Operator start context names full-buy defence rounds", () => {
  const found = { total: 3, areas: [{ name: "A Site", rounds: rounds(3) }] };
  assert.equal(context("start", "edith", found, { defence: 72, fullBuysOnly: true }),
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

test("a label sits above its likely spots and stays on screen", () => {
  const seen = [0, 0, 1000, 1000];
  assert.deepEqual(labelPoint([500, 500], null, seen, 100, 50), [500, 500]);
  assert.deepEqual(labelPoint([0, 0], { x: 400, y: 300, width: 200 }, seen, 100, 50), [500, 250]);
  assert.deepEqual(labelPoint([990, -40], null, seen, 100, 50), [900, 50]);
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
