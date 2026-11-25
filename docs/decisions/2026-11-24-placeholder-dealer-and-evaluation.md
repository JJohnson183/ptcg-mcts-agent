# Placeholder dealer and evaluation (2026-11-24)

**What:** stand-in versions of `make_guess` (fills in the cards a player can't see, so the engine can search) and `evaluate` (scores a board), so search work can start before the real ones exist.

**Use:**
```python
# opp_lists: the decklists the opponent might be playing
# search_begin needs the Observation class, not the obs dict
# ** passes make_guess's card lists in as named arguments
start = search_begin(to_observation_class(obs), **make_guess(obs, my_deck, opp_lists))
score = evaluate(observation, player)
```

## Decisions
- **The real versions will replace these without changing the calls.** `make_guess` already takes the master plan's arguments, including `mode`, which the placeholder ignores for now.
- **`make_guess` guesses every hidden card is the same Energy card**, except where the engine needs a Basic Pokémon: one in each player's deck, and a face-down opponent Active. So search treats the opponent's hand as all Energy, and its plans stay naive until the real dealer.
- **`evaluate` accepts the `obs` dict or the engine's `Observation` class.** Inside a search only the class exists; outside, the dict.
- **Scores run from -1 to 1:** 1 for a win, -1 for a loss, 0 for a draw or during setup (one player's prize cards are laid out before the other's, so a prize count is lopsided then), otherwise `tanh(prize lead / 3)`, where prize lead is how many prize cards the scored player is ahead.

## Watch out for
- `search_begin` needs the observation the agent was given; an observation from inside a search can't start a new search.
- A setup deck with no Basic Pokémon passes `search_begin`, but every `search_step` then fails with undocumented error code 99 (`RuntimeError` in Python) and the engine prints "No Basic Pokemon."

## Open
- The prize-lead score and the turn-0 rule have no saved test; they were checked by hand.
