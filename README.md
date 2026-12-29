# Trapline

Trapline shows VALORANT coaches where an opponent sets up on defence: where Killjoy's gadgets go, where the Operator is held, and which rounds prove it. Built for Cloud9 x JetBrains: Sky's The Limit 2026, Category 1.

## How to read it

Every finding has the same four parts, in the same order:

1. **The answer**, in one sentence, with how often it happened, out of how many rounds, and whether that is enough evidence. Under 10 rounds is always called weak.
2. **The map**, defenders at the top. Darker heat means more rounds; a dot is where a player stood.
3. **The places**, most rounds first.
4. **The rounds to watch**, by match, so you can open the right video.

Choose the map and the team (FlyQuest Red, or every pro team that defended there with Killjoy), then what, which moment, who and when. All 13 maps have a floor plan; Sunset and Summit have no rounds to show yet.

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
python analysis/export_web.py
npm install --prefix web
npm run dev --prefix web
```

Then open http://localhost:5173.

The match data is licensed for the hackathon only, so it is not in this repository. `export_web.py` writes round lists to `web/public/data/`, and `npm run build` copies them into `web/dist/`: host the build behind a password.

## Tests

```powershell
npm test --prefix web
python analysis/callouts.py
python analysis/heatmap.py
```

`export_web.py` and `parse_match.py` also check their own counts each time they run.

## Licence

MIT, for the code only.
