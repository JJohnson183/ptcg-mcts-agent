# Workstream B plan (agents and search)

Branch `feature/agents`, built on main at `d7e32cb`. Written 2026-11-26.

## What exists (Workstream A, on main)
| Piece | Where | Notes |
|---|---|---|
| Safe wrapper | `ptcg/engine.py` `SafeAgent(agent_fn)`, `.fallbacks` | The master plan's `safe()` became a class. Fallback = first `maxCount` options |
| Game loop | `ptcg/engine.py` `play_game(a, b, deck_a, deck_b, a_is_player0) -> (result_seat, decisions, turns)` | Finishes the battle in `finally` |
| Lookups | `CARDS_BY_ID`, `ATTACKS_BY_ID` in `ptcg/engine.py` | |
| Dealer (real, merged 2026-11-27) | `ptcg/dealer.py` `make_guess(obs, my_deck, opp_lists, mode="known")` | Decklist minus seen cards, reshuffled per guess; modes known, inferred, placeholder (`docs/decisions/2026-11-26-hidden-card-dealer.md`) |
| Evaluation (placeholder) | `ptcg/evaluation.py` `evaluate(observation, player)` | ±1 finished, 0 draw or setup, else `tanh(prize lead / 3)` |
| Engine speed | `experiments/engine_speed.py`, `docs/decisions/2026-11-25-engine-speed.md` | 7,400 to 9,000 `search_step`/s plugged in |
| Decks | `decks/*.csv` | Mega Lucario ex (ours), Dragapult ex, Iono, Mega Abomasnow ex, sample |

Merged to main: the real dealer (PR #1). Still being built by Jordan: weighted evaluation, harness (CSV, Wilson, plots), human play loop, experiments 1 to 10.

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
| `experiments/quick_match.py` | Temporary B-side check (`run_match`), until A's harness |
| `experiments/b_checks.py` | Every B "done when" check in one command |
| `experiments/replay.py`, `experiments/replay_viewer.html` | Saved replays and live games in the browser |
| `tests/test_decks.py`, `test_heuristic.py`, `test_search.py`, `test_mcts.py`, `test_registry.py`, `checks.py` | Tests and shared helpers |
| `docs/decisions/2026-11-26-*.md` (heuristic, planner, MCTS, registry and checks, viewer), `docs/course_connections.md`, `docs/report_notes_b.md` | Docs |

## Build order and checks
| Step | Done when | Status |
|---|---|---|
| Decks | all four decks start with errorType 0 | done (`tests/test_decks.py`) |
| Heuristic | 0 illegal answers, no empty bench with a Basic in hand, ≥80% vs random over 200 | done: 96.5% (93.0% to 98.3%), 0 fallbacks |
| Turn planner | beats the heuristic over 200 | done with the real evaluation: 60.0% (53.1% to 66.5%); was 50.5% to 55.5% with the placeholder |
| MCTS K = 1 | beats the heuristic over about 100 | done: 59.3% (53.7% to 64.7%) over 300 games (placeholder dealer); 59.0% (52.1% to 65.6%) over 200 with the real dealer |
| MCTS K = 8 vs K = 1 | K = 8 wins | not met: 46.0% (36.6% to 55.7%) head to head at 1 s with both evaluations; with the real evaluation more guesses break even against the heuristic but don't add strength |
| Sweeps | K, time, c, cutoff, leaf | done with both evaluations, leaders confirmed over 200 games: defaults kept (K = 1, 1 s, c = 1, playout); see below and `docs/decisions/2026-11-27-mcts-sweeps.md` |

## Official B checks on main (2026-11-27)
`python -m experiments.b_checks` after merging Jordan's real dealer and B (PR #2). Lucario mirror, seats alternated, both bots in `SafeAgent`, known decklist unless noted, prize-only placeholder `evaluate`.

| Check | Target | Games | A wins | 95% CI | Fallbacks |
|---|---|---|---|---|---|
| heuristic vs random | ≥80% | 200 | 98.0% | 95.0% to 99.2% | 0 |
| planner vs heuristic | beats the heuristic | 200 | 50.5% | 43.6% to 57.4% | 0 |
| MCTS K=1 vs heuristic | beats the heuristic | 200 | 55.5% | 48.6% to 62.2% | 0 |
| MCTS K=1 vs heuristic, pooled with the earlier real-dealer run | | 400 | **57.3%** | **52.4% to 62.0%** | 0 |
| MCTS K=1 vs planner | beats the planner | 100 | 53.0% | 43.3% to 62.5% | 0 |
| MCTS K=8 vs MCTS K=1 | beats K=1 | 100 | 46.0% | 36.6% to 55.7% | 0 |
| MCTS K=1, inferred opponent list, vs heuristic | | 100 | 57.0% | 47.2% to 66.3% | 0 |

Read: the heuristic and MCTS K=1 pass (MCTS significantly, once pooled over 400 games). The planner no longer leans ahead with the real dealer, and K=8 doesn't beat K=1 at 1 s; both are what a prize-only evaluation predicts. Inferring the opponent's list costs nothing measurable against knowing it.

## Sweeps on main (2026-11-27)
`python -m experiments.sweep`, MCTS against the heuristic, 100 games per row, real dealer, placeholder evaluation, 0 fallbacks.

| Grid | Setting | MCTS wins | 95% CI |
|---|---|---|---|
| time | K=1 at 0.25 s / 1 s / 4 s | 57.0% / 59.0% / 60.0% | 47.2% to 66.3% / 49.2% to 68.1% / 50.2% to 69.1% |
| guesses | K=4, 1 s | 45.0% | 35.6% to 54.8% |
| guesses | K=8, 1 s | 49.0% | 39.4% to 58.7% |
| guesses | K=8, 4 s | 60.0% | 50.2% to 69.1% |
| exploration | c=0.5 / c=2.0 (c=1.0 is 59.0%) | 48.0% / 53.0% | 38.5% to 57.7% / 43.3% to 62.5% |
| leaf | eval only (playout is 59.0%) | 51.0% | 41.3% to 60.6% |

Read: the defaults are the best or tied at every axis; time past 0.25 s adds little; extra guesses cost strength at a fixed 1 s and only catch up with 4 s. The default pooled over 500 real-dealer games: 57.6% (53.2% to 61.9%).

## B checks and sweeps with the real evaluation (2026-11-27)
After Jordan's evaluation (PR #4). Same setup as above: Lucario mirror, real dealer, 0 fallbacks on every row.

| Check | Games | Prize-only eval | Real eval | 95% CI (real eval) |
|---|---|---|---|---|
| heuristic vs random | 200 | 98.0% | 96.0% | 92.3% to 98.0% |
| planner vs heuristic | 200 | 50.5% | **60.0%** | 53.1% to 66.5% |
| MCTS K=1 vs heuristic | 200 | 55.5% | **63.5%** | 56.6% to 69.9% |
| MCTS K=1 vs planner | 100 | 53.0% | 51.0% | 41.3% to 60.6% |
| MCTS K=8 vs MCTS K=1 | 100 | 46.0% | 46.0% | 36.6% to 55.7% |
| MCTS K=1, inferred list, vs heuristic | 100 | 57.0% | 61.0% | 51.2% to 70.0% |

Sweeps (100 games per row against the heuristic): time 0.25 / 1 / 4 s: 58 / 56 / 62%; K=4 65%, K=8 61%, K=8 at 4 s 57%; c=0.5 68%, c=2.0 62%; eval-only leaf 58%. Confirmed over 200: c=0.5 63.0%, K=4 61.0%, K=4 with c=0.5 57.5%. Pooled over 300 games: default 61.0% (55.4% to 66.3%), c=0.5 64.7% (59.1% to 69.9%), K=4 62.3% (56.7% to 67.6%), no significant difference, so the defaults stay.

Read: the real evaluation is what the search agents were missing. The planner goes from no edge to a clear win, MCTS gains about 5 points, and extra guesses stop costing strength. MCTS and the planner are now even, so with this evaluation one turn of lookahead captures most of the gain.

## Search time budgets
Measured `search_step` speed is 7,400 to 9,000 per second. A heuristic game takes about 0.08 s, so playouts are cheap. Defaults: planner 0.5 s per main-phase decision with K = 4; MCTS 1 s per searched decision split across the K trees. About 50 searched decisions per game, so an MCTS game takes about a minute in one process; 100 games on 20 processes take about 5 minutes. Run plugged in.

## Fixes to Workstream A
None. The engine download Jordan shared unzipped one level too deep (`cg/cg/api.py`); it was moved to `cg/api.py` locally (not committed).

## Session log (2026-11-26)
What happened in the first B session, in order, so both of us can see how the results came about.

1. **Read the repo against the prompt.** The prompt assumed Workstream A was finished; main had A's stubs (placeholder `make_guess` and `evaluate`), which is what the master plan said B starts from. Jordan confirmed he was finishing the dealer, then the evaluation, harness and human play loop. B was built on the stubs only.
2. **Engine setup.** `cg/` copied in from Jordan's zip (flattened from `cg/cg/`), venv made with `setup/setup_venv.py`, Jordan's 36 tests passed. Read `cg/api.py` for the option types and the 49 selection contexts; a survey of 40 random games found 17 kinds of decisions, all now handled.
3. **Heuristic.** Built the master plan's score table plus sub-choices by context, with attacks simulated in the engine. First check: 84% against random. Every loss was a deck-out, so voluntary draws now stop when the deck is low; energy now goes where it brings any attack closer, not just the cheapest (Mega Lucario ex was stuck on Aura Jab). After the fixes: **96.5% (93.0% to 98.3%)**, 0 fallbacks.
4. **Turn planner.** 55.5% (48.6% to 62.2%) against the heuristic: a lean, not significant, because the prize-only evaluation ties most one-turn-ahead options.
5. **MCTS.** 58% over the first 100 games, then **59.3% (53.7% to 64.7%) over 300**: the first clearly significant step up the ladder.
6. **Cutoff screening.** Two full rounds instead of the end of the opponent's next turn: MCTS 54.0%, planner 55.5%, no gain, so the default stays.
7. **Live viewer.** Built `experiments/replay.py` and a browser viewer; watched MCTS against the heuristic live (one loss when MCTS ran out of Basics, one win). A check confirmed MCTS never ends a turn (by End or by attacking) with an empty bench while it could play a Basic.
8. **Ready for Jordan's commits.** Tested B against his `feature/dealer` branch in a scratch worktree: all tests passed with no B changes. Threaded the dealer's `mode` (known, inferred, placeholder) through every agent and `quick_match --mode`; added `experiments/b_checks.py` to rerun every check in one command.
9. **Previews on Jordan's dealer.** MCTS K = 1 against the heuristic: 59.0% (52.1% to 65.6%), same strength as on the placeholder. K = 8 against K = 1: 46.0% (36.6% to 55.7%), no gain; likely the 1 s budget split eight ways plus the prize-only evaluation.
10. **Explainer.** Wrote a box-by-box explanation of the master plan diagram as a PDF (kept outside the repo).

## Session log (2026-11-27)
1. **Merged with Jordan's dealer.** Pulled main (real dealer, PR #1) into `feature/agents`; every test passed with no B change. Merged B into main as PR #2.
2. **Official B checks on main** (`experiments/b_checks.py`, table above): heuristic 98.0% vs random; MCTS K = 1 57.3% (52.4% to 62.0%) vs the heuristic over 400 pooled games; planner 50.5% and K = 8 46.0%, no edge; inferring the opponent's list costs nothing measurable.
3. **Sweeps.** Added `experiments/sweep.py` and screened time, guesses, c and leaf (100 games per row): defaults kept; see `docs/decisions/2026-11-27-mcts-sweeps.md`. Opened PR #3.
4. **Jordan's real evaluation landed** (PR #4, ten weighted features through tanh). Merged main into `feature/b-sweeps` (164 tests pass) and merged PR #3.
5. **Reruns on the real evaluation:** official checks and all sweep grids (tables above). The planner now beats the heuristic (60.0%) and MCTS rises to 63.5%. The two sweep leaders (c = 0.5, K = 4) were confirmed over 200 games and fell back toward the default, so the defaults stay.
6. **Fixed** `b_checks` and `sweep` crashing on the `≥` sign when output is redirected to a file on Windows (PR #5).
