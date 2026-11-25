# fakes.py
# Shared test data, used by more than one test file.

from pathlib import Path

# Sample 60-card deck, one card ID per line
DECK = [int(x) for x in (Path(__file__).parent.parent / "decks" / "sample.csv").read_text().split()]
BAD_CARD_ID = 999999
