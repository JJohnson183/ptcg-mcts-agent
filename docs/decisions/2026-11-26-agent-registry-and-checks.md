# Agent registry and B's checks (2026-11-26)

**What:** a registry that builds any bot by name, a temporary match script for B's "done when" checks until A's harness exists, and one command that reruns every B check.

**Use:**
```python
from agents.registry import AGENTS, make_agent
bot = make_agent("mcts_k1", my_deck, [opp_deck])                       # names: random, heuristic, heuristic_nosim,
bot = make_agent("mcts_k8", my_deck, library, budget_s=0.5, mode="inferred")  # planner, mcts_k1, mcts_k4, mcts_k8
```
```
python -m experiments.quick_match heuristic random 200
python -m experiments.quick_match mcts_k1 heuristic 100 --budget 0.5 --c 2.0 --cutoff own_turn --leaf eval_only --mode inferred
python -m experiments.b_checks                    # every check; --only mcts_k8 --scale 0.5 for a subset
```

## Decisions
- **Bots are built by name inside each worker process.** Names pickle; the engine's global game doesn't cross processes. Rejected: passing built agents to the pool.
- **Settings go through `make_agent(..., **settings)`:** `budget_s`, `c`, `cutoff`, `leaf` for search agents, and `mode` (`make_guess`'s opponent model) for every agent that guesses hidden cards, the heuristic's attack simulation included.
- **`quick_match` is deliberately small:** process pool, seats alternate every game, both bots in `SafeAgent`, Wilson 95% interval printed, no CSV or plots. Those are the harness's job; it replaces this script.
- **`--mode inferred` gives agent A the four-deck library** (`mega_lucario_ex`, `dragapult_ex`, `iono`, `mega_abomasnow_ex`) as its candidate lists; otherwise A is told B's list ("known").
- **Default deck is the Lucario mirror** for both seats; `--deck-a` and `--deck-b` change it.

## Watch out for
- Search budgets are wall-clock seconds, so a search gets fewer iterations when every core is busy. Compare settings at the same `--processes`.
- `b_checks` takes about 40 minutes with every check at full size on 20 processes. Run it plugged in.

## Open
- Jordan's harness should call `make_agent` instead of its own agent list, so experiments 1 to 10 cover B's bots unchanged.
