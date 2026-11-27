# MCTS settings sweeps (2026-11-27)

**What:** screening sweeps of MCTS time per decision, number of guesses K, exploration c and leaf scoring, each played against the heuristic, to see which settings matter before A's experiments spend full game counts on them.

**Use:**
```
python -m experiments.sweep                          # every grid, about an hour on 20 processes
python -m experiments.sweep --grids time guesses     # some grids
python -m experiments.sweep --games 50               # quicker, wider intervals
```
Writes one markdown table per grid to `results/sweep_<timestamp>.md`. A setting shared by several grids (K = 1, 1 s, c = 1, playout) is played once.

## Results (main with A's real dealer, prize-only placeholder `evaluate`, Lucario mirror, 100 games per row, 0 fallbacks)
| Grid | Setting | MCTS wins | 95% CI | s/decision |
|---|---|---|---|---|
| time | K=1, 0.25 s | 57.0% | 47.2% to 66.3% | 0.18 |
| time | **K=1, 1 s (default)** | 59.0% | 49.2% to 68.1% | 0.66 |
| time | K=1, 4 s | 60.0% | 50.2% to 69.1% | 2.60 |
| guesses | K=4, 1 s | 45.0% | 35.6% to 54.8% | 0.69 |
| guesses | K=8, 1 s | 49.0% | 39.4% to 58.7% | 0.71 |
| guesses | K=8, 4 s | 60.0% | 50.2% to 69.1% | 2.63 |
| exploration | c=0.5 | 48.0% | 38.5% to 57.7% | 0.65 |
| exploration | c=2.0 | 53.0% | 43.3% to 62.5% | 0.65 |
| leaf | Eval only (no playout) | 51.0% | 41.3% to 60.6% | 0.68 |

The default row pooled with the two earlier real-dealer runs: 288/500 = **57.6% (53.2% to 61.9%)**.

## Decisions
- **Defaults stay K = 1, 1 s, c = 1.0, playout to the cutoff.** Every other setting at 1 s scored lower, none significantly higher. Rejected: changing a default on a 100-game screen.
- **Time barely matters past 0.25 s** (57%, 59%, 60%). 0.25 s is four times cheaper and within noise of 1 s, so it is a fair choice for A's long experiment runs. Rejected: 4 s as the default, since it costs four times the run time for +1 point.
- **More guesses only pay for themselves with more time.** At 1 s, K = 4 (45%) and K = 8 (49%) are worse than K = 1 (59%; K = 4 vs K = 1 is z = 2.0, borderline once you count how many rows were compared). At 4 s, K = 8 matches K = 1 at 4 s (60% each). Each of K trees gets 1/K of the budget, so K = 8 at 4 s searches each guess about as long as K = 1 at 0.5 s; the guesses make up for the shallower trees but add nothing on top.
- **c = 1.0 is the best of the three.** c = 0.5 (48%) trusts early values too much, c = 2.0 (53%) spreads visits too thin; neither difference is significant (z = 1.57 and 0.86).
- **Playouts beat scoring the leaf directly** (59% vs 51%, z = 1.14, not significant). With a prize-only evaluation, a position scored mid-turn mostly reads "no prize change"; the heuristic playout to the cutoff is what lets an attack's prize show up.

## Watch out for
- These are screens: 100 games give intervals about 19 points wide, so only big effects show. Rerun the interesting rows at full game counts in A's experiments (5, 7, 9).
- Budgets are wall-clock with 20 games running at once, so each search gets fewer iterations than in a single game; s/decision includes the heuristic's instant answers to unsearched choices.
- Everything here used the prize-only placeholder `evaluate`. The guesses and leaf results are the ones most likely to change when A's real evaluation lands.

## Open
- Rerun the guesses grid (K = 1, 4, 8 at 1 s and 4 s) with A's real evaluation.
- ISMCTS (one shared tree, a fresh guess per iteration) as the way to make guesses pay without splitting the budget.
