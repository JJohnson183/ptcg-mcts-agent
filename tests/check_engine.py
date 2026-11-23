"""
Play one random-vs-random game to prove the engine works.
Run from the repo root: python -m tests.check_engine
"""
import random
from pathlib import Path

from cg.game import battle_finish, battle_select, battle_start

# Sample 60-card deck, one card ID per line
DECK = [int(x) for x in (Path(__file__).parent.parent / "decks" / "sample.csv").read_text().split()]


def random_agent(obs):
    """Pick random moves from the engine's list (play a card, attack, end turn...), as many as allowed, no repeats."""
    select = obs["select"]
    return random.sample(range(len(select["option"])), select["maxCount"])


def main():
    """Play one game and print who won."""
    # 1) Start a battle with the same deck for both players
    obs, start = battle_start(DECK, DECK)
    if obs is None:
        raise SystemExit(f"Deck error: player {start.errorPlayer}, type {start.errorType}")

    # 2) Play until the game ends (result != -1), using random decisions
    try:
        decisions = 0
        while obs["current"]["result"] < 0:
            obs = battle_select(random_agent(obs))
            decisions += 1
    finally:
        battle_finish()  # Always free the engine's one global game

    # 3) Report the result (winner 2 = draw)
    print(f"Winner seat: {obs['current']['result']}, turns: {obs['current']['turn']}, decisions: {decisions}")


if __name__ == "__main__":
    main()
