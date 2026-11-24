# fakes.py
# Shared test data and fake bots, used by more than one test file.

import random
from pathlib import Path

# Sample 60-card deck, one card ID per line
DECK = [int(x) for x in (Path(__file__).parent.parent / "decks" / "sample.csv").read_text().split()]
BAD_CARD_ID = 999999


def random_agent(obs):
    """Pick random moves from the engine's list (play a card, attack, end turn...), as many as allowed, no repeats."""
    select = obs["select"]
    return random.sample(range(len(select["option"])), select["maxCount"])
