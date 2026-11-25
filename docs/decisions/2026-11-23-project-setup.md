# Project setup (2026-11-23)

**What:** where the game engine comes from, and the rules both workstreams' code follows.

**Use:** see the README.

## Decisions
- **The engine is the `cg/` folder from the Kaggle download, not pip.** It needs only standard Python and matches what submissions use; the pip package (`kaggle-environments`) pulls in about 130 others, and one breaks on Windows. So Kaggle's official game runner, `env.run`, isn't installed locally and is only used for one final check in a Kaggle notebook.
- **`cg/` is never committed or posted.** The competition license says not to redistribute it.
- **Anything with a right answer is a pytest test; anything that measures is a script that prints numbers.**
- **Package versions are pinned exactly (`==`)** so both workstreams run the same ones.
- **Shared code uses the engine's own formats, with none of our own:** the `obs` dict the engine gives agents, seats as 0 or 1 (any `player` argument means a seat), and agent answers as a list of option indexes.
- **Bots live in `agents/`, including `random_agent`**, since the master plan calls every bot an agent.

## Watch out for
- One engine game per process: run games in parallel with processes, never threads. (Seen in the older `kaggle-environments` copy, not re-checked on this one.)