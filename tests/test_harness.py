# test_harness.py
# Tests for the experiment harness (experiments/harness.py).
#
# What we test:
#   - wilson_interval: known values, including no games, no wins and all wins
#   - a_seat_for: A goes first on even games and second on odd games
#   - winner_label: the winning seat turned into A, B or a draw
#   - play_recorded_game: A's seat reaches play_game, wins land on the right bot, replaced answers per bot
#   - opponent_lists: the whole library when inferring, else the real opponent deck
#   - play_one_game: a real game's row has exactly the CSV columns
#
# What we skip:
#   - load_deck: one line reading a file, used by every game test here
#   - TimedAgent and the seconds-per-decision columns: the numbers depend on the machine
#   - write_rows, run_matchup and main: they write files and start a process pool

import pytest

from agents.random_agent import random_agent
from experiments import harness
from experiments.harness import (
    COLUMNS,
    LIBRARY,
    a_seat_for,
    load_deck,
    opponent_lists,
    play_one_game,
    play_recorded_game,
    wilson_interval,
    winner_label,
)
from tests.fakes import DECK

#========== Fakes ==========#

class FakePlayGame:
    """Stand in for play_game: record the seat order it was given and return a chosen winning seat."""

    def __init__(self, winning_seat):
        self.winning_seat = winning_seat
        self.a_is_player0 = None

    def __call__(self, agent_a, agent_b, deck_a, deck_b, a_is_player0):
        self.a_is_player0 = a_is_player0
        return self.winning_seat, 10, 5

#========== wilson_interval ==========#

class TestWilsonInterval:
    # Every reported win rate carries this interval, so a wrong formula misjudges every experiment
    @pytest.mark.parametrize("wins, games, low, high", [
        pytest.param(0, 0, 0.0, 1.0, id="no_games"),
        pytest.param(0, 10, 0.0, 0.2775, id="no_wins"),
        pytest.param(5, 10, 0.2366, 0.7634, id="half"),
        pytest.param(10, 10, 0.7225, 1.0, id="all_wins"),
    ])
    def test_known_values(self, wins, games, low, high):
        """Verify that the interval matches published Wilson 95% values."""
        assert wilson_interval(wins, games) == pytest.approx((low, high), abs=0.0001)

#========== a_seat_for ==========#

class TestASeatFor:
    # Seats alternate so going first doesn't count as A's skill
    @pytest.mark.parametrize("game_id, expected", [
        pytest.param(0, 0, id="even_goes_first"),
        pytest.param(1, 1, id="odd_goes_second"),
        pytest.param(998, 0, id="large_even"),
        pytest.param(999, 1, id="large_odd"),
    ])
    def test_alternates_by_game(self, game_id, expected):
        """Verify that A sits in seat 0 on even games and seat 1 on odd games."""
        assert a_seat_for(game_id) == expected

#========== winner_label ==========#

class TestWinnerLabel:
    # play_game reports a seat, so a wrong mapping credits wins to the wrong bot
    @pytest.mark.parametrize("result, a_seat, expected", [
        pytest.param(0, 0, "A", id="seat0_wins_a_in_seat0"),
        pytest.param(1, 0, "B", id="seat1_wins_a_in_seat0"),
        pytest.param(1, 1, "A", id="seat1_wins_a_in_seat1"),
        pytest.param(0, 1, "B", id="seat0_wins_a_in_seat1"),
        pytest.param(2, 0, "draw", id="draw_a_in_seat0"),
        pytest.param(2, 1, "draw", id="draw_a_in_seat1"),
    ])
    def test_labels_each_result(self, result, a_seat, expected):
        """Verify that each winning seat maps to A, B or draw."""
        assert winner_label(result, a_seat) == expected

#========== play_recorded_game ==========#

class TestPlayRecordedGame:
    # The seat order and the win mapping meet here, so a mistake credits wins to the wrong bot
    @pytest.mark.parametrize("a_seat, winning_seat, expected", [
        pytest.param(0, 0, "A", id="a_first_a_wins"),
        pytest.param(0, 1, "B", id="a_first_b_wins"),
        pytest.param(1, 1, "A", id="a_second_a_wins"),
        pytest.param(1, 0, "B", id="a_second_b_wins"),
    ])
    def test_seat_and_winner(self, monkeypatch, a_seat, winning_seat, expected):
        """Verify that A's seat reaches play_game and the win is credited to the right bot."""
        # SETUP
        fake_play_game = FakePlayGame(winning_seat)
        monkeypatch.setattr(harness, "play_game", fake_play_game)

        # TESTING
        row = play_recorded_game(random_agent, random_agent, DECK, DECK, a_seat)

        # ASSERT
        assert fake_play_game.a_is_player0 == (a_seat == 0)
        assert row["a_seat"] == a_seat
        assert row["winner"] == expected

    # Each bot's replaced answers go in its own column, so a bot answering illegally is visible
    @pytest.mark.parametrize("a_seat", [0, 1])
    def test_replaced_answers_per_bot(self, a_seat):
        """Verify that only the always-wrong bot's replaced answers are counted."""
        always_wrong = lambda obs: None  # None is a bad answer every time
        row = play_recorded_game(always_wrong, random_agent, DECK, DECK, a_seat)
        assert row["a_replaced_answers"] > 0
        assert row["b_replaced_answers"] == 0

#========== opponent_lists ==========#

class TestOpponentLists:
    # The "inferred" mode guesses the opponent's list, so it must see every candidate, not the answer
    def test_inferred_gets_library(self):
        """Verify that the inferred mode gets every library deck."""
        expected = [load_deck(name) for name in LIBRARY]
        assert opponent_lists({"mode": "inferred"}, DECK) == expected

    # Every other mode is told the real opponent deck
    @pytest.mark.parametrize("settings", [
        pytest.param({}, id="no_mode"),
        pytest.param({"mode": "known"}, id="known"),
        pytest.param({"mode": "placeholder"}, id="placeholder"),
    ])
    def test_other_modes_get_real_deck(self, settings):
        """Verify that other modes get only the real opponent deck."""
        assert opponent_lists(settings, DECK) == [DECK]

#========== play_one_game ==========#

class TestPlayOneGame:
    # The CSV writer and the plotting script read these keys, so a missing or extra one breaks them
    def test_row_has_csv_columns(self):
        """Verify that a real game's row has exactly the CSV columns, with its ids and seat filled in."""
        # SETUP
        job = (3, 12345, "random", "random", "mega_lucario_ex", "mega_lucario_ex", {}, {}, "")

        # TESTING
        row = play_one_game(job)

        # ASSERT
        assert set(row) == set(COLUMNS)
        assert row["game_id"] == 3
        assert row["seed"] == 12345
        assert row["a_seat"] == 1

    # Runs of one agent with different settings would merge into one plot row without a label
    def test_label_replaces_agent_a_name(self):
        """Verify that a label replaces A's name in the row, so setting variants stay apart."""
        # SETUP
        job = (0, 7, "random", "random", "mega_lucario_ex", "mega_lucario_ex", {}, {}, "random 4 s")

        # TESTING
        row = play_one_game(job)

        # ASSERT
        assert row["agent_a"] == "random 4 s"
        assert row["agent_b"] == "random"
