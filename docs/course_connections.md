# Course connections

How each part of the project maps to the CS 5820 slides, for the report's course-connections section. Workstream A adds rows for its parts (dealer, evaluation, learned weights) as they land.

| Course concept | Slides | Where it shows up | Code |
|---|---|---|---|
| Task environment properties: partially observable, stochastic, sequential, multi-agent and competitive, discrete, **known** | 1.2 Intelligent Agents | The rules are known (the engine is the model) but the state is hidden, like the slides' solitaire example. That is why hidden cards are sampled and each guess is searched, instead of plain minimax on the real state. | `ptcg/mcts.py` docstring, `ptcg/search.py` `open_search` |
| Agent types: reflex | 1.2 | The heuristic agent picks moves from the current board with fixed condition-action rules (the score table). Fast, but short-sighted. | `agents/heuristic_agent.py`, `ptcg/heuristic.py` |
| Agent types: utility-based | 1.2 | The turn planner and MCTS predict where each move leads with a model of the game and pick the move whose outcome has the highest utility, Eval at the cutoff. | `ptcg/planner.py`, `ptcg/mcts.py` |
| Agent types: learning | 1.2 | Only if Workstream A's learned evaluation weights land; MCTS calls `evaluate` and takes whichever weights it uses. | `ptcg/evaluation.py` (A) |
| Heuristics guiding search | 2.2 Informed Search | The heuristic's scores become the PUCT prior P = softmax(score / 100), so search spends visits on promising moves first, like best-first search expanding the most desirable node. The same heuristic is the playout policy. | `ptcg/mcts.py` `build_children`, `select_child`; `ptcg/search.py` `playout` |
| Value ordering, "most likely values first" | 2.4 CSP Part 2 | Children are ordered by prior, and multi-pick selections keep only the 16 combinations with the highest summed heuristic score. | `ptcg/mcts.py` `build_children` |
| Adversarial search, MAX vs MIN, zero-sum | 2.3 Adversarial Search | Values are stored from our side; at the opponent's nodes Q is negated, so the opponent is assumed to pick its own best move. This is the sampled version of minimax's MIN player. | `ptcg/mcts.py` `select_child` |
| Types of games: imperfect information with chance | 2.3 | The TCG sits with bridge and poker (hidden cards, shuffles, coin flips), so minimax and alpha-beta on their own don't fit; determinized MCTS samples the hidden information instead. | `ptcg/mcts.py` docstring |
| Cutting off search plus an evaluation function | 2.3 | Every simulation stops at a turn boundary (end of the opponent's next turn by default) and is scored with Eval(s) = w1 f1(s) + ... + wn fn(s). A builds `evaluate`; B's cutoff is where it is used. | `ptcg/search.py` `CUTOFFS`, `playout` |
| Learning from observations | 3.1 Learning from Observations | Only if A's learned weights exist. | `ptcg/evaluation.py` (A) |

## Not in the slides
MCTS, PUCT and determinization are explained, self-contained and with citations, at the top of `ptcg/mcts.py` and in `docs/report_notes_b.md`:
- Browne et al. (2012), *A Survey of Monte Carlo Tree Search Methods*, IEEE TCIAIG 4(1).
- Cowling, Ward and Powley (2012), *Ensemble Determinization in Monte Carlo Tree Search for the Imperfect Information Card Game Magic: The Gathering*, IEEE TCIAIG 4(4).
- Cowling, Powley and Whitehouse (2012), *Information Set Monte Carlo Tree Search*, IEEE TCIAIG 4(2).
