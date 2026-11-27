# Workstream B plan (agents and search)

Branch `feature/agents`, built on main at `d7e32cb`. Written 2026-11-26.

## What exists (Workstream A, on main)
| Piece | Where | Notes |
|---|---|---|
| Safe wrapper | `ptcg/engine.py` `SafeAgent(agent_fn)`, `.fallbacks` | The master plan's `safe()` became a class. Fallback = first `maxCount` options |
| Game loop | `ptcg/engine.py` `play_game(a, b, deck_a, deck_b, a_is_player0) -> (result_seat, decisions, turns)` | Finishes the battle in `finally` |
| Lookups | `CARDS_BY_ID`, `ATTACKS_BY_ID` in `ptcg/engine.py` | |
| Dealer (placeholder) | `ptcg/dealer.py` `make_guess(obs, my_deck, opp_lists, mode="known")` | Every hidden card is Water Energy, one Snover per deck; deterministic |
| Evaluation (placeholder) | `ptcg/evaluation.py` `evaluate(observation, player)` | ±1 finished, 0 draw or setup, else `tanh(prize lead / 3)` |
| Engine speed | `experiments/engine_speed.py`, `docs/decisions/2026-11-25-engine-speed.md` | 7,400 to 9,000 `search_step`/s plugged in |
| Decks | `decks/*.csv` | Mega Lucario ex (ours), Dragapult ex, Iono, Mega Abomasnow ex, sample |

Still being built by Jordan on his branches: real dealer (`feature/dealer`), weighted evaluation, harness (CSV, Wilson, plots), human play loop, experiments 1 to 10.

## Decisions inherited from the repo (and differences from the master plan)
- `SafeAgent` class instead of a `safe()` function.
- `evaluate` already applies tanh and returns [-1, 1], so the cutoff uses it directly (the plan said `tanh(Eval / 3)`).
- Layout: bots in `agents/`, shared code in `ptcg/`, measuring scripts in `experiments/`, outputs in `results/`, pytest in `tests/`, one doc per finished feature in `docs/decisions/`.
- Agents need the decklists for `make_guess`, so they are small picklable classes (`HeuristicAgent(my_deck, opp_lists)`) rather than bare functions, and every bot can be built by name from `agents/registry.py`.
- No harness on main, so B's checks use a temporary `experiments/quick_match.py` (process pool, alternating seats, `SafeAgent`, Wilson 95% CI). Jordan's harness replaces it and can build agents with `make_agent(name, my_deck, opp_lists, **settings)`.
- The organizers' Mega Lucario ex rule-based agent and starter agents aren't in the engine download, so the mirror match against them is not played yet.

## What B adds
| File | What |
|---|---|
| `ptcg/heuristic.py` | `score_options(obs, simulated=None) -> list[float]`, `pick(select, scores)` |
| `ptcg/search.py` | `try_step`, `open_search` (always `search_end`), `CUTOFFS`, `playout` |
| `ptcg/planner.py` | `plan(...)`: flat Monte Carlo one turn deep |
| `ptcg/mcts.py` | Determinized MCTS with PUCT, `choose(...)` |
| `agents/heuristic_agent.py`, `planner_agent.py`, `mcts_agent.py` | The bots |
| `agents/registry.py` | `AGENTS`, `make_agent` |
| `experiments/quick_match.py` | Temporary B-side check |
| `tests/test_decks.py`, `test_heuristic.py`, `test_search.py`, `test_mcts.py`, `test_registry.py`, `checks.py` | Tests and shared helpers |

## Build order and checks
| Step | Done when | Status |
|---|---|---|
| Decks | all four decks start with errorType 0 | done (`tests/test_decks.py`) |
| Heuristic | 0 illegal answers, no empty bench with a Basic in hand, ≥80% vs random over 200 | done: 96.5% (93.0% to 98.3%), 0 fallbacks |
| Turn planner | beats the heuristic over 200 | 55.5% (48.6% to 62.2%): not significant with the placeholder evaluation |
| MCTS K = 1 | beats the heuristic over about 100 | done: 59.3% (53.7% to 64.7%) over 300 games; 59.0% (52.1% to 65.6%) over 200 on Jordan's dealer branch |
| MCTS K = 8 vs K = 1 | K = 8 wins | blocked on main (placeholder guesses are all the same); preview on Jordan's dealer branch: 46.0% (36.6% to 55.7%) |
| Sweeps | K, time, c, cutoff, leaf | `quick_match` flags `--budget --c --cutoff --leaf`; Jordan's experiments run the full counts |

## Search time budgets
Measured `search_step` speed is 7,400 to 9,000 per second. A heuristic game takes about 0.08 s, so playouts are cheap. Defaults: planner 0.5 s per main-phase decision with K = 4; MCTS 1 s per searched decision split across the K trees. About 50 searched decisions per game, so an MCTS game takes about a minute in one process; 100 games on 20 processes take about 5 minutes. Run plugged in.

## Fixes to Workstream A
None. The engine download Jordan shared unzipped one level too deep (`cg/cg/api.py`); it was moved to `cg/api.py` locally (not committed).
