# Heuristic agent (2026-11-26)

**What:** `score_options` gives every option a number and `pick` plays the best ones; `HeuristicAgent` is the baseline bot, and the same scores are the MCTS prior and the playout policy.

**Use:**
```python
bot = SafeAgent(HeuristicAgent(my_deck, opp_lists))   # opp_lists: decklists the opponent may play
scores = score_options(obs)                           # obs dict or Observation class; one score per option
answer = pick(obs["select"], scores)                  # best options, between minCount and maxCount
make_agent("heuristic", my_deck, opp_lists)           # by name, from agents/registry.py
```

## Decisions
- **Main-phase scores follow the master plan's table** (bench when empty 1000, evolve 900, search item 800, supporter 700, ability 650, bench under 3 600, attach 500, retreat 300, attack 100 to 350, end 0). Attacking ends the turn, so anything worth doing before it scores above 350 (extra Basics, stadiums, tools, damage boosts at 400 or more). Rejected: the table alone, which never played a stadium or tool when an attack was available.
- **`pick` takes every option scoring above 0, clamped to minCount and maxCount.** One rule covers single picks, optional picks (minCount 0) and forced multi-picks.
- **Attacks are scored from the engine's own result in real games.** For each attack, one `search_step` on one `make_guess` guess, then the heuristic answers our follow-up choices until the turn passes; prizes taken and damage are read from the result. Inside searches (playouts) printed damage with Weakness x2 and Resistance -30 is used instead, since a search can't start another search.
- **Draws are limited by deck size.** Draw Supporters, search Items and abilities score below End when they would leave fewer than 4 cards. Before this, every loss to `random` was a deck-out (start of turn with 0 cards): 84% then, 96.5% after.
- **Energy goes where it brings any damaging attack closer**, with a bonus when it pays for a stronger attack on the Active right now. Rejected: "closest to its cheapest attack", which stopped powering Mega Lucario ex at Aura Jab (130) and rarely reached Mega Brave (270).
- **Sub-choices are scored by `context`**: deck search takes a missing evolution, then a Basic while the bench is under 3, then a Supporter, then energy; targets prefer knockouts by prize value, else prizes x 1000 + energy x 150 + an evolved bonus; discards drop surplus energy and duplicate Supporters first; setup avoids leading with the main attacker's Basic.
- **Yes/no answers Yes, counts take the largest number** (smallest draw when the deck has 5 or fewer cards). Rejected for now: the plan's "one `search_step` per answer scored with Eval", because with the prize-only placeholder `evaluate` the answers would almost always tie.

## Results
`python -m experiments.quick_match heuristic random 200` (Lucario mirror, seats alternate, through `SafeAgent`):
- 193/200 = 96.5% wins, Wilson 95% CI 93.0% to 98.3%, 0 fallbacks, 2 ms per decision.
- Against random on the other decks (100 games each, before the deck-out fix): Dragapult ex 80%, Iono 88%, Mega Abomasnow ex 79%.

## Watch out for
- The engine's enums arrive as plain ints in both the dict and the class, so compare with `==` against the enum, never `.name`.
- `CardData.ex` is False for Mega ex cards; check `megaEx` too. Prize value: Mega ex 3, ex 2, others 1.
- The official Mega Lucario ex rule-based agent isn't in the engine download Jordan shared, so the mirror match against it hasn't been played.

## Open
- Yes/no and count choices by search, once the real evaluation lands.
