# Turn planner (2026-11-26)

**What:** a flat Monte Carlo search one turn deep: every main-phase option is played out to the end of the opponent's next turn on K guesses and scored with `evaluate`. The step between the heuristic and MCTS, and MCTS's fallback.

**Use:**
```python
bot = SafeAgent(PlannerAgent(my_deck, opp_lists, guesses=4, budget_s=0.5, cutoff="opp_turn"))
answer = plan(obs, my_deck, opp_lists, guesses=4, budget_s=0.5)   # [index] of the best main-phase option
make_agent("planner", my_deck, opp_lists, budget_s=1.0)           # by name, with settings
```

## Decisions
- **Only main-phase choices with two or more options are planned**; the heuristic answers everything else, including the rest of our turn inside each playout.
- **The first guess always finishes, then guesses stop at the time budget.** So a decision can take longer than `budget_s` when there are many options (max 2.7 s seen at 0.5 s); averages stay near 0.25 s.
- **Ties go to the heuristic's order** (a 1e-6 x heuristic score tie-break). With the prize-only placeholder `evaluate`, most options lead to the same prize count one turn later, so without this the planner would pick the first option among equals.
- **Options the engine refuses under a guess are skipped for that guess**; an option never played ranks last.

## Results
`python -m experiments.quick_match planner heuristic 200` (Lucario mirror, 0.5 s budget, K = 4):
- 111/200 = 55.5% wins, Wilson 95% CI 48.6% to 62.2%, 0 fallbacks, 0.24 s mean per decision.
- With the real dealer, official run on main (2026-11-27): 101/200 = 50.5% (43.6% to 57.4%), no edge.
- With A's real `evaluate` (weighted features, on main since PR #4), official run 2026-11-27: **120/200 = 60.0% (53.1% to 66.5%)**, 0 fallbacks: the planner now beats the heuristic. No planner change was needed.
- Why the jump: with the prize-only placeholder most options led to the same prize count one turn later, so the planner mostly fell back to the heuristic's order. The real evaluation tells those boards apart (Energy toward attacks, knockout threats, Bench).

## Watch out for
- With the placeholder dealer (`mode="placeholder"`) all K guesses are identical, so K > 1 only adds samples of the engine's own randomness (shuffles, coin flips), not of hidden cards. The real dealer, on main since 2026-11-27, reshuffles hidden cards for every guess.

## Open
- Against MCTS K = 1 with the real evaluation it is even (MCTS 51.0%, 41.3% to 60.6%, over 100 games); a longer run would say whether MCTS's deeper search still adds anything over one turn of lookahead.
