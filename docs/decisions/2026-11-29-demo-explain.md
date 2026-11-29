# Think-aloud demo mode (2026-11-29)

**What:** `--explain` for the human play loop: after each bot decision, the terminal shows the options the bot weighed and which it chose, so a live audience sees why it played a move.

**Use:**
```
python -m experiments.play_human planner --explain --first
python -m experiments.play_human mcts_k1 --explain
```

## Decisions
- **The search functions report, they don't decide differently.** `plan()` and `choose()` take an optional `explain` dict and fill it with each root option's value (the planner's average Eval and guesses played; MCTS's visits and prior). Leaving it out changes nothing, and a test checks the planner returns the same answer either way.
- **Agents keep `last_explanation`**, set on each searched decision and `None` when the heuristic answered, so any caller can read it without new return types.
- **`ExplainingBot` wraps the bot inside `SafeAgent`** in `experiments/play_human.py` and prints the top 3 with `explanation_text` (`agents/human_agent.py`), reusing the option-in-words printer. The planner shows its average outlook (-1 losing to +1 winning); MCTS shows its share of simulations, since it plays the most visited option.
- **Rule-based answers say so** ("rule-based answer, no search"), so the audience sees which decisions were searched.

## Watch out for
- MCTS's numbers are root visit counts, not total iterations; shares are what matter.
