# Engine wrapper (2026-11-23)

**What:** `SafeAgent` stops a bot's bad answer or crash from ending a game, `play_game` plays one full game, and lookup tables give card and attack details by ID.

**Use:**
```python
bot = SafeAgent(my_agent)
result, decisions, turns = play_game(bot, other_bot, deck_a, deck_b, a_is_player0)
bot.fallbacks                 # how many answers were replaced
CARDS_BY_ID[card_id].attacks  # a card's attack IDs
ATTACKS_BY_ID[attack_id]
```

## Decisions
- **`SafeAgent` is a class, not the master plan's `safe(agent_fn)` function.** It's used the same way, and a class reads more simply than the function inside a function the plan's version needs.
- **If the bot crashes or gives a bad answer, `SafeAgent` picks the first allowed options instead and adds 1 to `.fallbacks`.** A bad answer is anything that isn't `int`s, the wrong number of picks, a repeat, or an index that doesn't exist. On Kaggle a bad answer loses the game, which is what this prevents.
- **The deck request passes through unchecked.** Kaggle's official runner first asks the bot for its 60 cards, which aren't option picks.
- **Bots go into `SafeAgent` before `play_game`, not inside it.** That way the caller keeps the wrapped bot and can read its `.fallbacks` after the game.
- **`play_game` returns the winning seat (0 or 1, or 2 for a draw), not which agent.** Code that swaps seats between games has to turn it back into an agent. A bad deck raises `ValueError` naming the seat.

## Watch out for
- `.fallbacks` keeps counting across games and never resets; wrap the bot again to start from 0. When games run in parallel processes, each process has its own copy of the bot, so each must return its own count.
- **Calling `battle_finish()` twice kills the Python process**, with no error message. Finish each game exactly once; `play_game` does it in a `finally`.