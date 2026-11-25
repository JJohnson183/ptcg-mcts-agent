# ptcg-mcts-agent
A Monte Carlo Tree Search agent for full 60-card Pokémon TCG games on the Kaggle cabt engine.

## Setup
Needs Python 3.10 or newer (tested on 3.13).

1. Download the engine (not committed, its license says not to share):
   1. On https://www.kaggle.com/competitions/pokemon-tcg-ai-battle/data, join the competition and click **Download All**.
   2. Unzip it and copy `sample_submission/sample_submission/cg/` to `cg/` at the repo root.
2. From the repo root, make the venv and install packages: `python setup/setup_venv.py`. Re-run it when `requirements.txt` changes.
3. Activate it: `.venv\Scripts\activate` on Windows, `source .venv/bin/activate` on Mac or Linux.
4. From the repo root, check it works: `pytest` runs the tests.

## Dependencies
- Packages are pinned to exact versions in `requirements.txt` so everyone runs the same ones.
- **No `kaggle-environments` package.**
- The downloaded `cg/` folder is the whole game engine and needs nothing beyond standard Python.
- The package installs about 130 extra packages for Kaggle's other games, and one fails on Windows.
- We only need it once, at the end, to play one game through Kaggle's official game runner (`env.run`) as a final check. That game runs in a Kaggle notebook, which already has it.

## Layout
This is a temperary layout to follow, the folders are created when their first file is made

| Path | What |
|---|---|
| `ptcg/engine.py` | `SafeAgent`, `play_game` |
| `ptcg/dealer.py` | `make_guess` (hidden-card guesses) |
| `ptcg/evaluation.py` | `evaluate` (board score) |
| `ptcg/heuristic.py` | `score_options`, heuristic agent |
| `ptcg/planner.py` | turn planner agent |
| `ptcg/mcts.py` | MCTS agent |
| `ptcg/decks.py` | `load_deck` |
| `decks/` | deck lists, one card ID per line |
| `agents/` | ready-made bots to play against |
| `experiments/` | harness, results, plots |
| `tests/` | checks |
| `setup/` | environment setup |
| `cg/` | Kaggle engine download, not committed |
