# Engine speed (2026-11-25)

**What:** how fast the engine plays games and runs search, measured with random bots so the numbers are the engine's own cost. Sets search time budgets and how many games experiments can afford.

**Use:** `python -m experiments.engine_speed` from the repo root (a few seconds).

## Numbers
Intel i7-13700H laptop, Python 3.13, one process, sample deck in both seats.

| | Plugged in, run 1 | Plugged in, run 2 | Battery, run 1 | Battery, run 2 |
|---|---|---|---|---|
| Random games per second | 190.6 | 160.9 | 67.2 | 70.4 |
| Decisions per second | 8,821 | 8,422 | 3,501 | 3,227 |
| `search_begin` per second | 4,217 | 3,867 | 1,876 | 2,110 |
| `search_step` per second | 9,013 | 7,420 | 3,394 | 3,494 |
| `search_step` errors | 0 of 10,000 | 0 of 10,000 | 0 of 10,000 | 0 of 10,000 |

## What it means for search
- **A search can make about 7,400 to 9,000 moves per second** plugged in, or about 3,400 on battery, before the bot's own thinking time. A move is one `search_step` call.
- **Hidden cards (the opponent's hand, both decks, the prize cards) can be guessed several ways, with a separate search for each guess, and the moves per second are shared between those searches.** With 4 guesses, each search gets about 2,000 moves per second.
- **Starting a search (`search_begin`) takes about 0.25 ms**, so even 20 guesses per move cost only 5 ms. The time `make_guess` takes to build each guess isn't included.

## Decisions
- **No results file is saved.** The script takes seconds, so rerun it instead.

## Watch out for
- A bad pick in `search_step` raises `ValueError` but doesn't break the search; a legal pick right after still works, from the same position or from the start.
- On a laptop, test speed both plugged in and on battery, since battery power can slow it down.

## Open
- Speed on other machines.
