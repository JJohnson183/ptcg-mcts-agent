# test_engine.py
# Tests for our engine wrapper (ptcg/engine.py). No test here starts an engine game.
#
# What we test:
#   - SafeAgent: a valid answer passes, any bad answer or crash falls back to the first options,
#     the deck pick passes through, fallbacks are counted

import pytest

from ptcg.engine import SafeAgent

# A fake obs with 3 options (numbered 0 to 2) where the bot must pick 1 or 2 of them
OBS = {"select": {"option": [{}, {}, {}], "minCount": 1, "maxCount": 2}}
FALLBACK = [0, 1]  # the first maxCount (2) options


def crashing_agent(obs):
    """Raise instead of answering, like a bot with a bug."""
    raise RuntimeError("bot bug")


#========== SafeAgent ==========#

class TestSafeAgent:
    def test_valid_answer_passes(self):
        """A valid answer comes back as is, with no fallback counted."""
        bot = SafeAgent(lambda obs: [1])  # picks one valid option
        assert bot(OBS) == [1]
        assert bot.fallbacks == 0

    # Each of these would crash the game or forfeit it under env.run, so every one must be caught
    @pytest.mark.parametrize("answer", [
        pytest.param([], id="too few"),                 # 0 picks, at least 1 needed
        pytest.param([0, 1, 2], id="too many"),         # 3 picks, at most 2 allowed
        pytest.param([0, 0], id="repeat"),              # option 0 picked twice
        pytest.param([3], id="past last option"),       # options stop at 2
        pytest.param([-1], id="negative"),              # Python would read it as the last option
        pytest.param([0.0], id="float"),                # picks must be plain ints
        pytest.param(["0"], id="string"),
        pytest.param([None], id="None pick"),
        pytest.param(None, id="None instead of list"),  # the answer must be a list
    ])
    def test_bad_answer_falls_back(self, answer):
        """A bad answer is replaced by the first maxCount options and counted once."""
        bot = SafeAgent(lambda obs: answer)
        assert bot(OBS) == FALLBACK
        assert bot.fallbacks == 1

    def test_crash_falls_back(self):
        """A bot that raises gets one fallback."""
        bot = SafeAgent(crashing_agent)
        assert bot(OBS) == FALLBACK
        assert bot.fallbacks == 1

    # The deck pick is 60 card IDs, not option indexes, so the option checks must not touch it
    def test_deck_pick_passes_through(self):
        """With select None, the bot's deck comes back as is, with no fallback counted."""
        deck = list(range(60))  # 60 stand-in card IDs
        bot = SafeAgent(lambda obs: deck)
        assert bot({"select": None}) == deck
        assert bot.fallbacks == 0

    # Each bad answer adds one to the count, so the count is a running total
    def test_fallbacks_add_up(self):
        """Two bad answers in a row give a count of 2."""
        bot = SafeAgent(lambda obs: None)  # None is a bad answer every time
        bot(OBS)
        bot(OBS)
        assert bot.fallbacks == 2
