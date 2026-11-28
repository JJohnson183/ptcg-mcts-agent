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

## Tests and experiments
Run both from the repo root, so `import cg` finds the engine folder.
- **Tests:** `pytest`. Pass/fail checks live in `tests/`.
- **Experiments:** `python -m experiments.<script name>` (the file name without `.py`). These print numbers instead of passing or failing, since results change with the machine and with random games.
- Files a script writes go in `results/`, which is not committed.
- **Run a matchup:** `python -m experiments.harness heuristic random 1000 --folder my_run` plays the games and writes one CSV row per game to `results/my_run/`. Then `python -m experiments.plot_results my_run` draws each matchup in that folder to `results/my_run/plot.png`.
- **Play a game yourself:** `python -m experiments.play_human heuristic` prints the board and the options in words; type the option numbers you pick (any registry bot can be the opponent, see `docs/decisions/2026-11-27-human-play.md`).
- **Watch a game:** `python -m experiments.replay mcts_k1 heuristic` writes a step-through replay to `results/replay.html` (live mode: see `docs/decisions/2026-11-26-game-viewer.md`).

## Dependencies
- Packages are pinned to exact versions in `requirements.txt` so everyone runs the same ones.
- **No `kaggle-environments` package.**
- The downloaded `cg/` folder is the whole game engine and needs nothing beyond standard Python.
- The package installs about 130 extra packages for Kaggle's other games, and one fails on Windows.
- We only need it once, at the end, to play one game through Kaggle's official game runner (`env.run`) as a final check. That game runs in a Kaggle notebook, which already has it.

## Layout
Folders appear when their first file is added.

| Folder | What goes in it |
|---|---|
| `ptcg/` | Shared code that agents and experiments import: engine helpers, hidden-card guessing, board scoring, search |
| `agents/` | Complete bots: each takes the engine's observation and returns the indexes of the options it picks |
| `decks/` | Deck lists, one card ID per line, 60 lines |
| `experiments/` | Scripts that measure the engine or compare agents and print the results |
| `tests/` | pytest tests and their shared fakes |
| `docs/decisions/` | One short file per settled decision: what was decided and why. Its README has the template |
| `setup/` | Virtual environment setup |
| `cg/` | The Kaggle engine download, not committed |
| `report/` | The final report: `build_report.py` builds `report.pdf` from the experiment CSVs |

## Agents
Every agent is picked by name (`agents/registry.py`) in the harness, the experiments and the human play loop.

| Name | What it is |
|---|---|
| `random` | Picks legal options at random (the floor) |
| `heuristic` | Rule-based reflex agent: scores every option with fixed priorities, simulates its own attack |
| `planner` | One-turn flat Monte Carlo: plays each option on 4 guesses of the hidden cards, scores the end of the opponent's next turn |
| `mcts_k1`, `mcts_k4`, `mcts_k8` | MCTS with determinization: 1, 4 or 8 guesses, PUCT with the heuristic as prior, 1 s per searched decision |
| `official_lucario`, `official_dragapult`, `official_iono`, `official_abomasnow` | The competition organizers' sample rule-based agents, each for its own deck (`agents/official/`) |

## Reproduce the results
From the repo root, with the venv active and plugged in:
1. `python -m experiments.harness random random 1000 --folder experiment_1` (Experiment 1).
2. `python -m experiments.run_experiments --processes 14` runs experiments 2 to 9 into `results/experiment_N/` and plots each (about 2.5 hours on a 16 GB laptop; each MCTS process needs about 830 MB, so don't use more processes than memory allows).
3. `python -m report.build_report` rebuilds `report/report.pdf` from those CSVs (needs `reportlab`, which is not in `requirements.txt`: `pip install reportlab`).

Earlier B checks and settings sweeps: `python -m experiments.b_checks` and `python -m experiments.sweep` (see `docs/decisions/2026-11-27-mcts-sweeps.md`).
