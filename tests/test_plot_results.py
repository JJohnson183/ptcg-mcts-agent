# test_plot_results.py
# Tests for the results plot (experiments/plot_results.py).
#
# What we test:
#   - matchup_totals: rows of one matchup added up, different decks kept apart, a draw not counted as a win
#   - matchup_label: a shared deck named once, different decks both named
#
# What we skip:
#   - read_rows, plot_matchups and main: they read CSV files and save a picture

import pytest

from experiments.plot_results import matchup_label, matchup_totals

#========== Row builder ==========#

def row(winner, deck_b="mega_lucario_ex"):
    """Return a CSV row with only the fields the totals read: the matchup and the winner."""
    return {"agent_a": "heuristic", "agent_b": "random", "deck_a": "mega_lucario_ex", "deck_b": deck_b,
            "winner": winner}


LUCARIO_MIRROR = ("heuristic", "random", "mega_lucario_ex", "mega_lucario_ex")
AGAINST_DRAGAPULT = ("heuristic", "random", "mega_lucario_ex", "dragapult_ex")

#========== matchup_totals ==========#

class TestMatchupTotals:
    # Runs of one matchup from several files must become one point, or the plot shows noisy duplicates
    def test_same_matchup_adds_up(self):
        """Verify that rows of the same matchup are added into one total."""
        totals = matchup_totals([row("A"), row("B"), row("A")])
        assert totals == {LUCARIO_MIRROR: {"wins": 2, "games": 3}}

    # The same bots on different decks answer different questions
    def test_different_decks_stay_apart(self):
        """Verify that the same agents on different decks give separate totals."""
        totals = matchup_totals([row("A"), row("A", deck_b="dragapult_ex")])
        assert totals == {
            LUCARIO_MIRROR: {"wins": 1, "games": 1},
            AGAINST_DRAGAPULT: {"wins": 1, "games": 1},
        }

    # The plotted win rate must match the harness summary, which counts a draw as a game A did not win
    def test_draw_counts_as_game_not_win(self):
        """Verify that a draw adds a game but not a win."""
        totals = matchup_totals([row("A"), row("draw")])
        assert totals == {LUCARIO_MIRROR: {"wins": 1, "games": 2}}

#========== matchup_label ==========#

class TestMatchupLabel:
    # A mirror names its deck once, so labels stay short enough to read beside the plot
    @pytest.mark.parametrize("key, expected", [
        pytest.param(LUCARIO_MIRROR, "heuristic vs random (mega_lucario_ex, 40 games)", id="same_deck"),
        pytest.param(AGAINST_DRAGAPULT, "heuristic (mega_lucario_ex) vs random (dragapult_ex), 40 games",
                     id="different_decks"),
    ])
    def test_label_by_decks(self, key, expected):
        """Verify that a shared deck is named once and different decks are both named."""
        assert matchup_label(key, 40) == expected
