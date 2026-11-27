# Report notes: Workstream B (heuristic, turn planner, MCTS, strategy fusion)

Draft text for B's report sections, written to be adapted, not pasted. Numbers come from `experiments/quick_match.py` on the Mega Lucario ex mirror (both seats alternated, every bot wrapped in `SafeAgent`), with Wilson 95% intervals. All B results so far use Workstream A's **placeholder** dealer (every hidden card guessed as Energy) and **placeholder** evaluation (prize lead only); they should be rerun once A's real versions land, and the official experiment tables come from A's harness.

## 1. Why search, and why sampled search
The Pokémon TCG task environment (Slides 1.2) is **partially observable** (the opponent's hand, both decks and the face-down prizes are hidden), **stochastic** (shuffles, coin flips), **sequential**, **multi-agent and competitive**, discrete, and **known**: the rules are fully specified by the engine, but the state is not, like the slides' solitaire example. In the game-type grid (Slides 2.3) it sits with bridge and poker: imperfect information with chance. Minimax and alpha-beta assume the state is visible and the tree is small enough to search to a useful depth; here neither holds (a single turn can take 10 to 40 decisions, and the hidden cards change what moves exist). So the project uses a ladder of agents, each reusing the one before, and each step up is a measurable result.

## 2. Heuristic agent (reflex agent)
**What it is.** A scorer that gives every option the engine offers a number, and an agent that plays the best ones. In Slides 1.2 terms it is a **reflex agent**: it maps the current board straight to an action through condition-action rules, with no model of what happens next.

**Main-phase rules** (higher goes first): bench a Basic when the bench is empty (1000); evolve (900, more for an ex or Mega ex line); search or draw Items when a piece is missing (800); draw Supporters when the hand is small, gust Supporters only when they set up a knockout (700); abilities (650); bench a Basic while the bench is under 3 (600); attach energy where it brings an attack closer, more if it lets the Active attack now (500); retreat when the Active can't attack or is threatened and a benched Pokémon can (300); attack (a knockout scores 200 + 50 per prize, otherwise 100 + damage / 10); end the turn (0). Attacking ends the turn, so anything worth doing before it scores above 350. Sub-choices (deck searches, targets, discards, promotions) are scored by the selection's `context`.

**Using the engine as a calculator.** In real games each attack is tried once in the engine (`search_step` on one guess of the hidden cards), so attack scores reflect Weakness, Resistance and card text without re-implementing them.

**Two lessons from testing.** (1) Every early loss to the random agent was a deck-out: the heuristic played draw cards whenever it could. Limiting voluntary draws by deck size raised the win rate against random from 84% to 96.5%. (2) "Attach to the Pokémon closest to its cheapest attack" stopped powering Mega Lucario ex at its 130-damage attack; scoring attachments by whether they bring *any* damaging attack closer fixed it. Both are typical of reflex agents: rules that look right locally miss longer-term consequences.

**Result.** Against `random`: 193/200 = 96.5% (95% CI 93.0% to 98.3%), 0 illegal answers, about 2 ms per decision. The master plan's target was 80%.

**Reused everywhere.** The same scores are the move prior and the playout policy for both search agents (Slides 2.2: heuristics guide search, and a good heuristic dramatically reduces search cost).

## 3. Turn planner (utility-based agent, flat Monte Carlo)
**What it is.** For every main-phase option and each of K guesses of the hidden cards, the planner plays that option in the engine, lets the heuristic finish our turn and play the opponent's whole next turn, then scores the position with the evaluation function and averages. It is a **utility-based agent** (Slides 1.2): it uses a model of the game to predict where each action leads and picks the one with the highest expected utility. The cutoff at a turn boundary and the evaluation function are "cutting off search" with Eval(s) from Slides 2.3. Judging each option by the turn it leads to avoids scoring moves one at a time (for example, fetching a card and then shuffling it away).

**Result.** Against the heuristic: 111/200 = 55.5% (95% CI 48.6% to 62.2%). A small edge, not significant. With the placeholder evaluation (prize lead only), most options lead to the same prize count one turn later, so many options tie and the planner falls back to the heuristic's order; it only differs when a line of play changes a knockout. This is an evaluation-function limit, not a search limit, and it is the expected motivation for A's weighted evaluation.

## 4. MCTS with determinization (core agent)
**MCTS** (Browne et al., 2012) grows a game tree a little at a time. Each iteration (1) **selects** a path from the root through known nodes, (2) **expands** one new node by asking the engine for the position after a move, (3) **evaluates** it with a heuristic playout to the cutoff scored by Eval, and (4) **backs up** the value to every node on the path (visit count N + 1, total value W + value). After the time budget, the most-visited root move is played.

**PUCT selection.** score = Q + c · P · sqrt(N_parent) / (1 + N_child), with Q = W / N. Q is exploitation; the second term is exploration, large for moves the heuristic likes (prior P = softmax(score / 100)) that have few visits. This is where the heuristic guides search (Slides 2.2), like best-first search expanding the most desirable node first. Multi-card choices keep only the 16 combinations with the highest summed heuristic score, which is **value ordering**, "most likely values first" (Slides 2.4).

**Two players.** Values are kept from our side; at the opponent's nodes Q is negated, so the opponent is assumed to choose its own best move. This is the sampled version of minimax's MIN player (Slides 2.3).

**Determinization** (Cowling, Ward and Powley, 2012). The engine can only search a fully specified game, so we sample one complete guess of every hidden card, search that perfect-information game, repeat for K guesses with one tree each, and sum root visits by move. Averaging over guesses also averages over chance (the deck order inside a guess is fixed; the engine resolves coin flips).

**Engineering points worth reporting.** Each tree node keeps its own engine `searchId`, so moves are never replayed; `search_end` is called once per tree in a `finally`; moves the engine refuses (some multi-card combinations) mark the child invalid and selection picks again; search only runs when there are at least two options and the choice matters (main phase, promotions, attack and effect targets), and the heuristic answers the rest instantly. With a 1 s budget MCTS runs about 5,000 iterations per searched decision.

**Result (K = 1, 1 s, c = 1.0, cutoff at the end of the opponent's next turn).** Against the heuristic: 178/300 = 59.3% (95% CI 53.7% to 64.7%), 0 illegal answers, 0.66 s per decision. This is the first step up the ladder that is clearly significant: search with the heuristic as prior beats the heuristic played greedily, as Slides 2.2 predicts, even with the placeholder dealer and the prize-only evaluation. MCTS gets there where the planner did not because its tree reaches the cutoff along the lines that matter (about 5,000 iterations per decision) and it models the opponent's replies instead of letting the heuristic play them.

## 5. Strategy fusion and ISMCTS
Determinized MCTS has a known flaw, **strategy fusion** (Cowling, Powley and Whitehouse, 2012): inside each tree both players act as if the guess were the truth. Our search lets the opponent "see" our hand and lets us "see" theirs, and a move can look good because in each separate guess there is a different follow-up that works, even though in the real game we can't tell which guess is true and must commit to one follow-up. A related effect is **non-locality**: the opponent's past choices carry information about their hand that independent guesses ignore.

**Information Set MCTS** fixes strategy fusion by sharing one tree across guesses: each iteration draws a fresh guess, walks the shared tree replaying the path with `search_step`, and skips moves that are illegal under that guess, so statistics are about information sets (what a player can actually distinguish) rather than about one guessed world. In this engine that means replaying from the root each iteration, which costs more `search_step` calls than our per-guess trees (each node keeps its own `searchId`). It is the natural next step once the ensemble version works.

**In our first results** the placeholder dealer made every guess identical (all hidden cards are Energy), so K > 1 only resampled the engine's own randomness, and the opponent's modelled hand was all Energy: the search planned against an opponent who could never play a Trainer from hand. This is the extreme case of the modelling problem determinization is meant to address, and it is why the K = 8 vs K = 1 comparison waited for A's real dealer (merged to main on 2026-11-27).

**MCTS K = 1 against the heuristic with A's real dealer** won 59.0% over 200 games (95% CI 52.1% to 65.6%), the same as with the placeholder dealer (59.3%). Realistic guesses keep the win but don't add to it, which points at the prize-only evaluation as the current limit.

**K = 8 against K = 1 with A's real dealer** (real cards from the decklist minus the cards seen, reshuffled for every guess): K = 8 won 46% against K = 1 over 100 games (95% CI 36.6% to 55.7%), so more guesses did not help yet. Two explanations to discuss: (1) with a fixed time budget, 8 trees each get an eighth of the search, so each is shallower, and with the prize-only evaluation the extra breadth adds noise faster than information; (2) strategy fusion means each tree still plans as if its guess were the truth, so averaging trees averages over plans that each assume perfect information, rather than finding one plan that is robust to not knowing. This is the gap ISMCTS is designed to close.

## 6. Results table (B checks so far)
| Matchup | Games | A win rate | 95% CI | Note |
|---|---|---|---|---|
| heuristic vs random | 200 | 96.5% | 93.0% to 98.3% | master plan target ≥80% |
| planner vs heuristic | 200 | 55.5% | 48.6% to 62.2% | cutoff: end of opponent's next turn |
| MCTS K=1 vs heuristic | 300 | 59.3% | 53.7% to 64.7% | 1 s per searched decision |
| MCTS K=1 vs heuristic, cutoff two full rounds | 100 | 54.0% | 44.3% to 63.4% | longer cutoff did not help |
| planner vs heuristic, cutoff two full rounds | 200 | 55.5% | 48.6% to 62.2% | |
| MCTS K=8 vs MCTS K=1 (A's real dealer) | 100 | 46.0% | 36.6% to 55.7% | 8 trees share the 1 s budget |
| MCTS K=1 vs heuristic (A's real dealer) | 200 | 59.0% | 52.1% to 65.6% | same strength as with the placeholder dealer |
| **Official run on main (real dealer):** heuristic vs random | 200 | 98.0% | 95.0% to 99.2% | |
| planner vs heuristic | 200 | 50.5% | 43.6% to 57.4% | no edge with the real dealer |
| MCTS K=1 vs heuristic | 200 | 55.5% | 48.6% to 62.2% | pooled with the run above: 229/400 = 57.3% (52.4% to 62.0%) |
| MCTS K=1 vs planner | 100 | 53.0% | 43.3% to 62.5% | |
| MCTS K=8 vs MCTS K=1 | 100 | 46.0% | 36.6% to 55.7% | |
| MCTS K=1, inferred opponent list, vs heuristic | 100 | 57.0% | 47.2% to 66.3% | inferring the list costs nothing measurable |

**Sweeps (screens, 100 games per row against the heuristic, real dealer):**

| Setting | MCTS wins | 95% CI |
|---|---|---|
| K=1, 0.25 s | 57.0% | 47.2% to 66.3% |
| K=1, 1 s (default) | 59.0% | 49.2% to 68.1% |
| K=1, 4 s | 60.0% | 50.2% to 69.1% |
| K=4, 1 s | 45.0% | 35.6% to 54.8% |
| K=8, 1 s | 49.0% | 39.4% to 58.7% |
| K=8, 4 s | 60.0% | 50.2% to 69.1% |
| c=0.5 | 48.0% | 38.5% to 57.7% |
| c=2.0 | 53.0% | 43.3% to 62.5% |
| leaf scored by Eval, no playout | 51.0% | 41.3% to 60.6% |

The default K = 1, 1 s, c = 1, playout over all 500 real-dealer games: 288/500 = 57.6% (53.2% to 61.9%).

Points for the discussion: (1) **diminishing returns in time**: four times the budget buys about one point, so the search is limited by what Eval can see, not by iterations; (2) **the guesses trade-off**: with a fixed budget, K trees each get 1/K of the time, and at 1 s that cost outweighs averaging over hidden cards (K = 4 at 45% vs K = 1 at 59%, z = 2.0); with 4 s, K = 8 catches up to K = 1 (60% each) but does not pass it, consistent with strategy fusion limiting what independent trees can add; (3) **exploration** has a sweet spot near c = 1 for priors on the heuristic's score scale; (4) **playouts matter with a weak Eval**: scoring the leaf directly loses 8 points, since a prize-only Eval cannot tell positions apart until an attack resolves.

## 6b. Ablation: prize-only evaluation vs A's weighted evaluation
Same agents, same code, same dealer; only `evaluate` changed (A's PR #4: ten weighted features through tanh). A clean ablation of the evaluation function, Slides 2.3's point that search is only as good as its evaluation.

| Matchup | Games | Prize-only | Weighted | 95% CI (weighted) |
|---|---|---|---|---|
| planner vs heuristic | 200 | 50.5% | 60.0% | 53.1% to 66.5% |
| MCTS K=1 vs heuristic | 200 | 55.5% | 63.5% | 56.6% to 69.9% |
| MCTS K=1 vs planner | 100 | 53.0% | 51.0% | 41.3% to 60.6% |
| MCTS K=8 vs MCTS K=1 | 100 | 46.0% | 46.0% | 36.6% to 55.7% |
| MCTS K=1, inferred list, vs heuristic | 100 | 57.0% | 61.0% | 51.2% to 70.0% |
| MCTS K=4 vs heuristic (sweep plus confirmation) | 300 / 100 | 45.0% | 62.3% | 56.7% to 67.6% |
| MCTS eval-only leaf vs heuristic | 100 | 51.0% | 58.0% | 48.2% to 67.2% |

Points for the discussion:
1. **The planner benefits most** (+9.5 points): one turn of lookahead is only as useful as the score at the end of that turn. With prizes only, most options tied and the planner reduced to the heuristic's order.
2. **MCTS gains less** (+8 points on the official check; pooled, 57.6% over 500 games to 61.0% over 300): its deeper tree and playouts already found some of what the prize-only score missed, so a better Eval adds less on top. MCTS and the planner end up even (51%).
3. **Guesses stop costing strength.** K = 4 at a fixed 1 s went from 45% to 62.3%: once the evaluation tells boards apart, averaging over hidden cards repays the split budget, but K = 8 still doesn't beat K = 1 head to head, which fits strength being limited by strategy fusion and the evaluation rather than by the number of guesses.
4. **Playouts become optional**: eval-only leaves match playouts (58% vs 56%), because the weighted features see mid-turn progress (Energy, threats) that prizes don't.
5. **Tuning and the winner's curse.** On 100-game screens c = 0.5 led at 68% and K = 4 at 65%; confirmed over 200 more games they fell to 63.0% and 61.0%. Pooled over 300 games, none of them differs significantly from the default (61.0%), so the defaults were kept. A good example for the report of why screens need confirming before choosing settings.

## 7. Limitations to state in the report
- Results in sections 2 to 6 used the prize-only placeholder evaluation; section 6b reruns them with A's weighted evaluation, which dropped in with no B change. Its weights are hand-set, not learned.
- No match yet against the organizers' official Mega Lucario ex agent (not in the engine download we have).
- Our checks use the Lucario mirror; the other decks are covered for legality and against random only.
- The sweeps are 100-game screens (intervals about 19 points wide); only the K = 4 vs K = 1 gap approaches significance, and none survives a correction for the number of rows compared.
