# Trapline

Trapline shows VALORANT coaches where an opponent sets up on defence: where Killjoy's, Cypher's, Chamber's and Vyse's gadgets go, where Viper's Toxic Screen runs and where Viper stands for it and for Poison Cloud, where the Operator is held, and which rounds prove it. Built for Cloud9 x JetBrains: Sky's The Limit 2026, Category 1.

## How to read it

Every finding has the same four parts, in the same order:

1. **The answer**, in one sentence, with how often it happened, out of how many rounds, and whether that is enough evidence. Under 10 rounds is always called weak.
2. **The map**, defenders at the top. Darker heat means more rounds; a dot is where a player stood.
3. **The places**, most rounds first.
4. **The rounds to watch**, by match, so you can open the right video.

Choose the map, the team (FlyQuest Red, any other pro team, or all of them together) and the rounds (all, pistols, low buys or full buys), then what, which moment, who and when. All 13 maps have a floor plan and rounds to show.

Pearl and Abyss matches on the maps from before patch 11.08 (14 October 2025) are left out: that patch [changed B Site on both](https://playvalorant.com/en-us/news/game-updates/valorant-patch-notes-11-08/), so old rounds are of a different map. Three Abyss games were played on the old map after that date and are left out too.

## How a turret spot is estimated

The match data records where a player stood and which way they aimed when they placed a gadget, never where it ended up. So the spot is worked out by following the aim:

1. Start at the player's recorded position, 1.7 metres above their feet.
2. Follow the recorded aim until it meets the floor, a wall, a barrier or the turret's reach of 4.5 metres. Floor heights come from where players stood in every pro match on that map.
3. If the player aimed up, the turret goes on the box in that line. With no box within reach, the round is left out.

Damage is not used to find the spot. It is used to check the view afterwards.

**How far off it is.** 11 turrets in one match were compared with the broadcast's minimap. Half were within 0.2 metres, 10 were within 0.4 and the worst was 1.1. The aim height was tuned on almost the same turrets, and one match is a small test, so expect somewhat larger errors elsewhere.

**Which way it faces** is a prediction: the nearest barrier in sight. Of 384 defence turrets that hurt someone, on Haven, Pearl, Ascent and Lotus, 338 had their first target inside the predicted view. The rule was chosen on many of the same turrets, so this is not an independent test. Two rooms on Fracture are set by hand: B Generator follows its 4 recorded hits, and A Site is a judgement with no recorded hit to test it.

**What goes together** is counted round by round. A whole setup is the turret, alarmbot or wires that stood in the same round, never separate heatmaps laid over each other.

**Vyse's Razorvine** follows a throw curve, like Killjoy's nanoswarm. The curve was fitted to hits from half of the pro matches and tested on 523 hits from the other half: the middle miss is 4.7 metres, against 8.2 from where the player stood.

**Vyse's Arc Rose** is shown by where the player stood when it flashed. The data has none before the barriers drop, so it does not say where the rose was put.

**Vyse's Shear** is drawn across the doorway the player most likely meant to shut, picked from where they stood and aimed. The doorways are the barriers and the narrow gaps between walls. A gap into a dead end is left out, as nobody comes through it. Shear does no damage, so nothing in the data can test it, and the page says so.

**Chamber's Trademark** is estimated like the alarmbot: the aim is followed up to 13 metres. No source lists that reach, so it is read from the data, where 96% of 2,243 aims end within it. The Trademark does no damage, so nothing in the data can test the spot, and the page says so.

**Chamber's anchor** is never recorded when it is put down. The teleport is, and where Chamber lands is where the anchor was. So the page shows the first teleport after the barriers drop, known in 1,988 of 4,375 rounds.

**Chamber's ult** has no record of when it is drawn. A round counts as used when Chamber's ult points fell in it, or when the ult hurt someone before the round was won: 441 of 4,375 rounds. The page shows where Chamber stood as the barriers dropped in those rounds, and where a player there likely looks. That view is learned from pro Operator kills: of 60 early ult kills it had an answer for, 49 went within 25 degrees of it. In a sample, the points fell in all 60 rounds with a recorded ult hit where they could be read. They cannot be read across a change of sides or after the last round, and an ult drawn after the round was won counts too.

**Chamber's ult kills** come without a weapon in the data. The damage at the same moment names the ult, but Headhunter, Chamber's pistol, gets the same name, so hits at the moment of a Headhunter shot are left out. That leaves 355 kills in 238 rounds, never added to the Operator's numbers.

**Buys** are read from the defending team's gear value when the barriers drop: pistol (rounds 1 and 13), full buy (20,000 or more) and low buy (anything less).

## Layout

| Folder | What it holds |
| --- | --- |
| `analysis/` | Python, standard library only. Reads the match files, counts rounds, writes the data files for the website. Each `<map>_outline.py` is a floor plan with its rooms |
| `web/` | The website: React 19 and Vite 8, plain CSS. `components/<Name>/`, `hooks/`, `lib/` for logic, `styles/` for colours and type |
| `out/` | Generated tables. Git ignores it |

## Run it

You need Python 3.14 or newer, Node.js, and the hackathon's match data in a folder beside this one (`../stl-hackathon-2026-grid-starter`, or set `STL_DATA_DIR`).

```powershell
python analysis/parse_match.py all
python analysis/pros.py
python analysis/pros.py cypher
python analysis/pros.py chamber
python analysis/pros.py vyse
python analysis/pros.py viper
python analysis/weapons.py
python analysis/heights.py
python analysis/export_web.py
python analysis/replay.py
npm install --prefix web
npm run dev --prefix web
```

Then open http://localhost:5173.

The match data is licensed for the hackathon only, so it is not in this repository. `python analysis/export_web.py viper` redoes one agent after a full export. `export_web.py` writes round lists to `web/public/data/`, and `npm run build` copies them into `web/dist/`: host the build behind a password.

## Tests

```powershell
npm test --prefix web
python analysis/callouts.py
python analysis/heatmap.py
```

`export_web.py` and `parse_match.py` also check their own counts each time they run.

## Licence

MIT, for the code only.
