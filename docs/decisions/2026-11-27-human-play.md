# Human play loop (2026-11-27)

**What:** a person plays a full game at the keyboard against any registry bot. The human is one more agent, `HumanAgent` in `agents/human_agent.py`, so the game runs through the same `play_game` loop as every experiment, with no clock.

**Use:**
```
python -m experiments.play_human heuristic                                  # both on Mega Lucario ex
python -m experiments.play_human mcts_k1 --deck-bot dragapult_ex --second   # pick the bot's deck and your seat
```

## Decisions
- **Text in the terminal, as the master plan specified.** Each decision prints what happened since the last one (cards played, attachments, evolutions, attacks, coin flips), both boards (prizes left, deck, hand and discard counts, Active and Bench as `Name HP/MaxHP [energy types]`, your hand by name), the question and numbered options in words. Rejected: a browser version on top of the replay viewer, which needs a server round trip per click.
- **Options are numbered from 1**, the way people count; the agent subtracts 1 for the engine.
- **Input is checked before it reaches the engine**: numbers only, in range, no repeats, between `minCount` and `maxCount`; otherwise it says what's wrong and asks again. An empty answer is accepted when the engine allows picking nothing.
- **The bot is told the human's real decklist** (known mode), as in the experiments, and goes through `SafeAgent`.
- **Seat is random unless `--first` or `--second`** is given; the engine then decides who goes first, as in any game.

## Watch out for
- The opponent's face-down cards and hand are never printed; the recap names cards the opponent played, which a person at the table would see too.
- Ctrl+C quits mid-game.

## Open
- The master plan's "done when": a classmate finishes a full game without help. Tested with a scripted player (`tests/test_human_agent.py`), not yet with a person.
