# Hidden-card dealer (2026-11-26)

**What:** the real `make_guess`. It guesses every card a player can't see (the opponent's hand, both decks, face-down prize cards) from real decks, so the engine can search. The call is the same as the placeholder's so nothing needs to change on the caller's side.

**Use:**
```python
# opp_lists: the decks the opponent might be playing
# mode="known" (default): the opponent plays opp_lists[0]
# mode="inferred": the deck in opp_lists that best explains the opponent's seen cards
# mode="placeholder": the old all-Energy guess
guess = make_guess(obs, my_deck, opp_lists, mode="inferred")
start = search_begin(to_observation_class(obs), **guess)
```

## Decisions
- **Each player's hidden cards are their deck minus the cards already seen**, shuffled and split between the hand, face-down prizes and draw pile. Seen cards are those in play (and attached to them), a visible hand, the discard pile, face-up prizes, the Stadium, cards shown by an effect, and a card being played.
- **`"inferred"` picks the deck most likely to give the opponent's seen cards**: the one where a random draw of that many cards most often gives exactly those cards, the earliest in `opp_lists` if two score the same. If no deck holds every seen card, it takes the one missing the fewest and adds the missing cards.
- **Engine rules are built in.** A face-down opponent Active is guessed as a Basic Pokémon from their deck. During setup (turn 0) each guessed draw pile gets a Basic, swapped in from the guessed hand or prizes so no pile changes size.
- **An unknown mode raises `ValueError`**, so a misspelled mode fails instead of quietly running another guess.

## Cost
Plugged in, Intel i7-13700H laptop, about 3,000 decisions per run: `make_guess` takes about 50 µs (millionths of a second) in `"known"` and 84 µs in `"inferred"` with 5 decks. `search_begin` takes about 210 µs, so 10 guesses per move cost about 3 ms in total.

## Watch out for
- Until the opponent shows a card, every deck scores the same, so `"inferred"` uses the first in `opp_lists` and early guesses can be the wrong deck.
- Two decks that share most of their cards (like `sample.csv` and Mega Abomasnow ex) can be mixed up until a card only one of them plays shows up.

## Open
- The game tests play only Mega Lucario ex against Dragapult ex. Other matchups were checked by one-off runs.
- Speed on other machines.
