# Board evaluation (2026-11-27)

**What:** the real `evaluate`. It scores a board for one player from -1 (lost) to 1 (won) by adding up ten weighted features, so search can judge boards by more than prize cards. It replaces the prize-only score in `2026-11-24-placeholder-dealer-and-evaluation.md`, with the same call.

**Use:**
```python
score = evaluate(observation, player)  # the obs dict or the engine's Observation class
parts = weighted_features(observation.current, player)  # each feature's share of the score, by name (class only)
```

## Decisions
- **Each feature is the player's side minus the opponent's, times a weight counted in prize cards.** The total goes through `tanh(total / 3)`, a curve that squashes any number into -1 to 1, so a 3-prize lead scores about 0.76. The features and weights are the master plan's (prize lead, knockout threat each way, Active HP, Energy toward attacks, evolution stages, Bench, empty Bench, hand, deck-out risk), as named constants at the top of `ptcg/evaluation.py`.
- **Knockout threat is the prizes one Active could take from the other next turn**: the biggest damage among attacks whose Energy is already attached, against the target's HP left, capped at the prizes the attacker still has to take.
- **Knockout threat counts Weakness (double damage) and Resistance (30 less)**, the way the engine does. The master plan left them out.
- **The empty-Bench and deck-out penalties count for both players**, so an opponent with an empty Bench or a near-empty deck is good for the scored player. The master plan applied them to the scored player only.
- **The board is scored as it is**: no Energy is assumed for the next turn, since search plays that turn for real.

## Results
`python -m experiments.evaluation_check 200` plays the heuristic bot against itself, same deck on both sides, and reports how often the player the score favors after turn 6 (three turns each) goes on to win. Mega Lucario ex mirror: 72 to 75%. Dragapult ex mirror: 66 to 69%. Where prizes are even, about a third of games, it picks the winner 60 to 65% of the time, where the prize-only score had no pick.

## Cost
About 6 µs (millionths of a second) per call on the `Observation` class, and about 100 µs on the dict, almost all of it the conversion. Plugged in, Intel i7-13700H laptop.

## Watch out for
- The two knockout-threat weights differ (0.5 for the scored player's threat, -0.6 for the opponent's), so the two seats' scores are exact opposites only when neither Active threatens a knockout.
- The turn-6 check only means something with the same deck on both sides: the heuristic's Mega Lucario ex beats Dragapult ex 83% of the time, so favoring Lucario alone would score higher.

## Open
- Not scored: damage spread on the Bench, cards that pull a Bench Pokémon into the Active Spot, Mega Brave's every-other-turn rule, and knockouts that would end the game counting no more than others.
- The turn-6 check covers two mirror matchups and one bot.
