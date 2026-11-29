# ptcg-mcts-agent
A Monte Carlo Tree Search agent for full 60-card Pokémon TCG games on the Kaggle cabt engine.

**Team AJ** (Arriza Wibowo, Jordan Johnson), CS 5820 Artificial Intelligence, final project (Option B). The submitted report is [`report/report.pdf`](report/report.pdf); [`report/glossary.pdf`](report/glossary.pdf) is a companion glossary of the game and AI terms and formulas. The core agent we built and studied is MCTS (`mcts_k1`); the report's best method is the one-turn planner (`planner`), which proved at least as strong and is simpler.

## Setup
Tested on Windows 11 with Python 3.13; needs Python 3.10 or newer.

1. Download the game engine. It is not included because its license says not to redistribute it.
   1. Sign in to Kaggle, open https://www.kaggle.com/competitions/pokemon-tcg-ai-battle/data, accept the competition rules and click **Download All** (we used the download from November 2026).
   2. Unzip it and copy the folder `sample_submission/sample_submission/cg/` to `cg/` at the repo root. It is plain Python plus the engine library the competition ships.
   3. Check it: `python -c "import cg; print(cg.__file__)"` from the repo root prints a path inside `cg/`.
2. From the repo root, make the virtual environment and install the packages: `python setup/setup_venv.py`.
3. Activate it: `.venv\Scripts\activate` on Windows, `source .venv/bin/activate` on Mac or Linux.
4. Check it works: `pytest` runs more than 200 tests in under a minute.

## Quick start (about 5 minutes)
From the repo root, with the virtual environment active:
- `python -m experiments.harness mcts_k1 heuristic 10 --processes 2 --folder smoke` plays 10 games of our MCTS agent against the rule-based heuristic (swap in `planner` for the best method) and prints the win rate with a 95% interval.
- `python -m experiments.play_human mcts_k1` lets you play a game against it in the terminal: it prints the board and the options in words, and you type the numbers of the options you pick.
- Add `--explain` to see the bot think aloud: after each of its decisions it prints the options it weighed (the planner's average outlook over its guesses, or MCTS's share of simulations) and marks the one it chose, e.g. `python -m experiments.play_human planner --explain --first`.
- `python -m experiments.replay mcts_k1 heuristic` writes a step-through replay of one game to `results/replay.html`.

## Results included in the submission zip
The zip includes `results/experiment_1` to `results/experiment_9`: one CSV row per game (agents, decks, seat, winner, turns, seconds per decision) and a `plot.png` per experiment. Every win rate in the report's Tables 4 and 5 is computed from these files. They are not in the git repository.

| Report | Folder | Files |
|---|---|---|
| Experiment 1 (random vs random) | `experiment_1` | `random_vs_random_*.csv` |
| Experiments 2 to 4 | `experiment_2` to `experiment_4` | one CSV each |
| Experiment 5 | `experiment_5` | `mcts_k1_vs_heuristic_*` (two batches, pooled), `mcts_k1_vs_planner_*` |
| Experiment 6 and Table 5 | `experiment_6` | MCTS, planner, heuristic and the official Lucario agent against each official agent |
| Experiment 7 | `experiment_7` | `mcts_k8_vs_mcts_k1_*` (two batches) |
| Experiment 8 | `experiment_8` | placeholder and inferred runs, plus copies of Experiment 5's two MCTS-vs-heuristic files (the "known decklist" row) |
| Experiment 9 | `experiment_9` | 0.25 s and 4 s runs, plus the same copies (the 1 s row) |

Some search matchups were played in two or three batches and pooled; the file names carry the date and time. Tables 6 and 7 of the report (the evaluation ablation and the settings sweeps) come from earlier checks, documented in `docs/decisions/2026-11-27-mcts-sweeps.md`.

## Agents
Every agent is picked by name (`agents/registry.py`) in the harness, the experiments and the human play loop.

| Name | What it is |
|---|---|
| `random` | Picks legal options at random (the floor) |
| `heuristic` | Rule-based reflex agent: scores every option with fixed priorities, simulates its own attack |
| `planner` | **Best method in the report.** One-turn flat Monte Carlo: plays each option on 4 guesses of the hidden cards, scores the end of the opponent's next turn |
| `mcts_k1` | **Core agent studied.** MCTS with determinization: 1 guess of the hidden cards, PUCT with the heuristic as prior, 1 s per searched decision |
| `mcts_k4`, `mcts_k8` | The same MCTS with 4 or 8 guesses |
| `official_lucario`, `official_dragapult`, `official_iono`, `official_abomasnow` | The competition organizers' sample rule-based agents, each for its own deck (`agents/official/`) |

## Tests and experiments
Run both from the repo root, so `import cg` finds the engine folder.
- **Tests:** `pytest`. Pass/fail checks live in `tests/`.
- **Experiments:** `python -m experiments.<script name>` (the file name without `.py`). These print numbers instead of passing or failing, since results change with the machine and with random games. Files they write go in `results/`.
- **Run a matchup:** `python -m experiments.harness heuristic random 1000 --folder my_run` plays the games and writes one CSV row per game to `results/my_run/`. Then `python -m experiments.plot_results my_run` draws each matchup in that folder to `results/my_run/plot.png`.
- **Presentation figures:** `python -m experiments.plot_slides` draws the slide charts (agent ladder, Experiment 6 controls, evaluation weights, what changed strength) from the result CSVs into `results/slides/`.

## Reproduce the results
From the repo root, with the virtual environment active. Search budgets are wall-clock seconds, so run on AC power with nothing else heavy running.
1. `python -m experiments.harness random random 1000 --folder experiment_1` (Experiment 1).
2. `python -m experiments.run_experiments --processes 14` runs experiments 2 to 9 with the report's game counts into `results/experiment_N/` and plots each (about 4 hours on a 16 GB laptop; each MCTS process needs about 830 MB, so use fewer processes on a smaller machine).

Earlier checks and settings sweeps (report Tables 6 and 7): `python -m experiments.b_checks` and `python -m experiments.sweep`.

## Dependencies
The packages are pinned in `requirements.txt` (matplotlib, pytest). The `kaggle-environments` package is not needed: the engine in `cg/` runs on its own.

## Layout
| Folder | What goes in it |
|---|---|
| `ptcg/` | Shared code that agents and experiments import: engine helpers, hidden-card guessing (dealer), board evaluation, heuristic, search |
| `agents/` | Complete agents: each takes the engine's observation and returns the indexes of the options it picks |
| `decks/` | Deck lists, one card ID per line, 60 lines. `sample.csv` is the engine's sample deck, used by tests and the engine speed check |
| `experiments/` | Scripts that measure the engine or compare agents and print the results |
| `tests/` | pytest tests and their shared fakes |
| `docs/decisions/` | One short file per settled design decision: what was decided and why |
| `docs/course_connections.md` | How each part of the project maps to the course's AI concepts |
| `docs/` (other) | Working notes from development (`workstream_b_plan.md`, `report_notes_b.md`) |
| `report/` | The final report (`report.pdf`) and its companion glossary (`glossary.pdf`) |
| `setup/` | Virtual environment setup |
| `cg/` | The Kaggle engine download, not included |
