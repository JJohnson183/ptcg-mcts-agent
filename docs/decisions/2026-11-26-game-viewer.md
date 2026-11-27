# Game viewer (2026-11-26)

**What:** plays one game between two registry bots and shows it in the browser, either as a saved step-through replay or live while it is played. For demos, the presentation, and debugging bots.

**Use:**
```
python -m experiments.replay mcts_k1 heuristic                  # writes results/replay.html; open it in a browser
python -m http.server -d results 8765                            # live: serve results/ in another terminal,
python -m experiments.replay mcts_k1 heuristic --live --delay 1.5   # then open http://localhost:8765/live.html?live
```
Other flags: `--deck-a`, `--deck-b`, `--budget`, `--seed`, `--a-second`. Keys in the page: ← →, Home/End, PageUp/PageDown (turns), space (play).

## Decisions
- **The page reads the engine's own record (`visualize_data`)**, which has both hands, card names and the option each bot chose, so nothing needs re-deriving. Decks are dropped from it to keep the file small.
- **Live mode rewrites `results/live.json` after every move** (written to a temporary file, then renamed, so the page never reads half a file); the page polls it and follows the newest move, and switches to the next game on its own.
- **Output stays in `results/`**, which is not committed: the pages contain card names and data from the competition download.
- **The viewer is one self-contained HTML file** (`experiments/replay_viewer.html`) with no libraries, so it works offline.

## Watch out for
- `play_game` finishes the battle before returning, so the replay script has its own loop that reads `visualize_data` before `battle_finish`.
- Opening `live.html` straight from disk doesn't work (the browser blocks reading `live.json`); serve the folder as above.

## Open
- Jordan's human play loop could reuse the viewer's option-to-text code (`optionText` in the page) for its option printer.
