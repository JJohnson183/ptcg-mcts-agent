# test_plot_results.py
# Tests for the results plot (experiments/plot_results.py).
#
# What we test:
#   - run_order: CSV files sorted by the time in their names, not by agent name
#   - matchup_totals: rows of one matchup added up, different decks kept apart, a draw not counted as a win
#   - deck_name: a deck file name in words, with "ex" kept lowercase
#   - matchup_label: a shared deck named once, different decks both named
#
# What we skip:
#   - read_rows, style_axes, draw_row, plot_matchups and main: they read CSV files or draw and save a picture

from pathlib import Path

import pytest

from experiments.plot_results import deck_name, matchup_label, matchup_totals, run_order

#========== Row builder ==========#

def row(winner, deck_b="mega_lucario_ex"):
    """Return a CSV row with only the fields the totals read: the matchup and the winner."""
    return {"agent_a": "heuristic", "agent_b": "random", "deck_a": "mega_lucario_ex", "deck_b": deck_b,
            "winner": winner}


LUCARIO_MIRROR = ("heuristic", "random", "mega_lucario_ex", "mega_lucario_ex")
AGAINST_DRAGAPULT = ("heuristic", "random", "mega_lucario_ex", "dragapult_ex")

#========== run_order ==========#

class TestRunOrder:
    # The plot lists matchups in file order, so the first run must come first whatever its agents are called
    def test_sorts_by_saved_time(self):
        """Verify that files are sorted by the time in their names, not by agent name."""
        # SETUP
        first = Path("results/random_vs_random_20261127-135858.csv")
        second = Path("results/mcts_k1_vs_heuristic_20261127-135901.csv")
        third = Path("results/heuristic_vs_random_20261127-140210.csv")

        # TESTING
        ordered = run_order([third, first, second])

        # ASSERT
        assert ordered == [first, second, third]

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

#========== deck_name ==========#

class TestDeckName:
    # "ex" is part of a card's name, so capitalizing it would misname the deck
    @pytest.mark.parametrize("name, expected", [
        pytest.param("mega_lucario_ex", "Mega Lucario ex", id="ex_stays_lowercase"),
        pytest.param("iono", "Iono", id="one_word"),
    ])
    def test_name_in_words(self, name, expected):
        """Verify that a deck file name becomes words with "ex" kept lowercase."""
        assert deck_name(name) == expected

#========== matchup_label ==========#

class TestMatchupLabel:
    # A mirror names its deck once, so labels stay short enough to read beside the plot
    @pytest.mark.parametrize("key, expected", [
        pytest.param(LUCARIO_MIRROR, ("heuristic vs random", "Mega Lucario ex mirror · 1,000 games"),
                     id="same_deck"),
        pytest.param(AGAINST_DRAGAPULT, ("heuristic vs random", "Mega Lucario ex vs Dragapult ex · 1,000 games"),
                     id="different_decks"),
    ])
    def test_label_by_decks(self, key, expected):
        """Verify that a shared deck is named once and different decks are both named."""
        assert matchup_label(key, 1000) == expected
