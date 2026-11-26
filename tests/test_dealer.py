# test_dealer.py
# Tests for the hidden-card dealer (ptcg/dealer.py), on real random games and on small hand-built piles and lists.
#
# What we test:
#   - make_guess: the engine searches from the guess at every decision, each list matches its hidden zone's size,
#     a face-down opponent Active and both setup decks get a Basic Pokémon, and guessed plus seen cards make up the list
#   - make_guess on hand-built boards: face-up prizes stay put, and a setup deck gets a Basic swapped in
#   - seen_cards: counts face-up prizes, which random games never turn up
#   - split_unseen_cards: seen cards are not dealt, and short pools are padded with filler
#   - ensure_basic_in_draw_pile: swaps a Basic in from another pile, falls back to the list, leaves good piles alone
#   - fill_prize_slots: face-up prizes keep their real card
#   - chance_of_drawing: the chance that a random draw gives exactly the seen cards
#   - infer_opponent_list: picks the list that fits, prefers the likelier one, breaks ties by order, falls back to the closest
#
# What we skip:
#   - how close the guess is to the real hidden cards: dealing is random, so only counts and rules are checked
#   - seen_cards' other zones on their own: the count test fails if it misses or double-counts a card

from collections import Counter
from pathlib import Path
import random

import pytest

from agents.random_agent import random_agent
from cg.api import search_begin, search_end, search_step, to_observation_class
from cg.game import battle_finish, battle_select, battle_start
from ptcg.dealer import (
    BASIC_POKEMON_ID,
    ENERGY_ID,
    chance_of_drawing,
    ensure_basic_in_draw_pile,
    fill_prize_slots,
    infer_opponent_list,
    make_guess,
    seen_cards,
    split_unseen_cards,
)
from ptcg.engine import CARDS_BY_ID

DECKS_DIR = Path(__file__).parent.parent / "decks"
FIGHTING_ENERGY_ID = 6  # Basic {F} Energy: not a Basic Pokémon, and not the filler, so a filler card stands out


def read_deck(name):
    """Return the card IDs in decks/<name>.csv."""
    return [int(x) for x in (DECKS_DIR / f"{name}.csv").read_text().split()]


# Two different real lists, so "known" and "inferred" can pick differently
SEAT_DECKS = (read_deck("mega_lucario_ex"), read_deck("dragapult_ex")) # Decks being played
# Every list in decks/ for "inferred", including both seat decks, so one always fits
LIBRARY = [read_deck(name) for name in ("sample", "dragapult_ex", "iono", "mega_abomasnow_ex", "mega_lucario_ex")]
ALL_MODES = ["known", "inferred", "placeholder"]


def make_guess_inputs(obs, mode):
    """Return (our deck, the opponent's candidate lists) for the seat deciding, as an agent would pass them."""
    me_idx = obs["current"]["yourIndex"]
    my_deck = SEAT_DECKS[me_idx]
    if mode == "inferred":
        return my_deck, LIBRARY
    return my_deck, [SEAT_DECKS[1 - me_idx]]


def guess_at_each_decision(mode):
    """Play a random game between the two seat decks and give back, at each decision, the board and make_guess's guess."""
    obs, _ = battle_start(*SEAT_DECKS)
    while obs["current"]["result"] < 0:
        my_deck, opp_lists = make_guess_inputs(obs, mode)
        yield obs, make_guess(obs, my_deck, opp_lists, mode)
        obs = battle_select(random_agent(obs))


def players(obs):
    """Return (our state, the opponent's state) from the obs."""
    state = obs["current"]
    return state["players"][state["yourIndex"]], state["players"][1 - state["yourIndex"]]


def face_down_prize_guesses(prize, guessed_prize):
    """Return the guessed cards in the face-down prize slots only."""
    hidden = []
    for card, guess in zip(prize, guessed_prize):
        if card is None:
            hidden.append(guess)
    return hidden


def fake_card(card_id, serial, owner):
    """Return a face-up card as the obs dict shows it."""
    return {"id": card_id, "serial": serial, "playerIndex": owner}


def fake_pokemon(card_id, serial, owner):
    """Return a face-up Pokémon in play with nothing under it or attached to it."""
    return fake_card(card_id, serial, owner) | {"preEvolution": [], "energyCards": [], "tools": []}


def fake_player(active, hand, hand_count, prize, deck_count):
    """Return one player's state with the given zones, and an empty Bench and discard pile."""
    return {"active": active, "bench": [], "hand": hand, "handCount": hand_count,
            "discard": [], "prize": prize, "deckCount": deck_count}


def fake_board(turn, us, opponent):
    """Return an obs dict with only the fields make_guess reads, where seat 0 is deciding."""
    current = {"yourIndex": 0, "turn": turn, "players": [us, opponent], "stadium": [], "looking": None}
    return {"current": current, "select": {"effect": None}}


def face_up_prize_board():
    """Return a mid-game board where each player has one Snover face up in the middle prize slot."""
    # Each player's 8-card list: 1 Snover active, 1 card in hand, 3 prizes and 3 cards in the deck
    us = fake_player(active=[fake_pokemon(BASIC_POKEMON_ID, 1, 0)], hand=[fake_card(FIGHTING_ENERGY_ID, 2, 0)],
                     hand_count=1, prize=[None, fake_card(BASIC_POKEMON_ID, 3, 0), None], deck_count=3)
    opponent = fake_player(active=[fake_pokemon(BASIC_POKEMON_ID, 4, 1)], hand=None,
                           hand_count=1, prize=[None, fake_card(BASIC_POKEMON_ID, 5, 1), None], deck_count=3)
    return fake_board(5, us, opponent)


#========== make_guess ==========#

class TestMakeGuess:
    # Each test here starts a game, and a second battle_finish kills the process, so only this class gets the fixture
    @pytest.fixture(autouse=True)
    def finish_battle(self):
        """Free the engine's one global game after every test, even a failed one."""
        yield  # Wait for the test to run
        battle_finish()

    # Search needs both a start board and moves from it, and a bad guess can fail either one
    @pytest.mark.parametrize("mode", ALL_MODES)
    def test_engine_searches_from_every_guess(self, mode):
        """Verify that search_begin and one random search_step accept the guess at every decision of a random game."""
        for obs, guess in guess_at_each_decision(mode):
            start_state = search_begin(to_observation_class(obs), **guess)
            decision = start_state.observation.select
            pick = random.sample(range(len(decision.option)), decision.maxCount)
            search_step(start_state.searchId, pick)
            search_end()

    # Each hidden zone needs an exact count, but search_begin only catches lists that are too short
    @pytest.mark.parametrize("mode", ALL_MODES)
    def test_list_sizes_match_hidden_zones(self, mode):
        """Verify that each guessed list has exactly as many cards as its hidden zone."""
        for obs, guess in guess_at_each_decision(mode):
            me, opp = players(obs)
            assert len(guess["your_deck"]) == me["deckCount"]
            assert len(guess["your_prize"]) == len(me["prize"])
            assert len(guess["opponent_deck"]) == opp["deckCount"]
            assert len(guess["opponent_prize"]) == len(opp["prize"])
            assert len(guess["opponent_hand"]) == opp["handCount"]

    # The engine refuses a face-down Active that isn't a Pokémon; counting the cases stops a silent pass
    @pytest.mark.parametrize("mode", ALL_MODES)
    def test_face_down_active_gets_basic_pokemon(self, mode):
        """Verify that a face-down opponent Active is guessed as one Basic Pokémon, and that the case came up."""
        # 1) Keep the Active guess from every decision where the opponent's Active is face-down
        face_down_guesses = []
        for obs, guess in guess_at_each_decision(mode):
            _, opp = players(obs)
            if opp["active"] == [None]:
                face_down_guesses.append(guess["opponent_active"])

        # 2) The case must come up, and each guess must be one Basic Pokémon
        assert face_down_guesses
        for active in face_down_guesses:
            assert len(active) == 1
            assert CARDS_BY_ID[active[0]].basic

    # The engine can't deal a setup hand from a deck with no Basic Pokémon, for either player
    @pytest.mark.parametrize("mode", ALL_MODES)
    def test_setup_decks_have_basic_pokemon(self, mode):
        """Verify that both guessed decks hold a Basic Pokémon at every setup decision."""
        for obs, guess in guess_at_each_decision(mode):
            if obs["current"]["turn"] == 0:
                assert any(CARDS_BY_ID[i].basic for i in guess["your_deck"])
                assert any(CARDS_BY_ID[i].basic for i in guess["opponent_deck"])

    # A card dealt twice or left out means search plays with a deck that can't exist
    @pytest.mark.parametrize("mode", ["known", "inferred"])
    def test_guessed_and_seen_cards_make_up_the_list(self, mode):
        """Verify that each player's guessed and seen cards together equal their deck list."""
        for obs, guess in guess_at_each_decision(mode):
            # SETUP
            # 1) Both players' states and seen cards, and the list each side's guess was dealt from
            me_idx = obs["current"]["yourIndex"]
            me, opp = players(obs)
            my_deck, opp_lists = make_guess_inputs(obs, mode)
            our_seen = seen_cards(obs, me_idx)
            opp_seen = seen_cards(obs, 1 - me_idx)
            if mode == "inferred":
                opp_list = infer_opponent_list(opp_lists, opp_seen)
            else:
                opp_list = opp_lists[0]

            # TESTING
            # 2) The opponent's guessed cards: hand, face-down prizes, deck and a face-down Active
            opp_prize_guesses = face_down_prize_guesses(opp["prize"], guess["opponent_prize"])
            opp_dealt = guess["opponent_hand"] + opp_prize_guesses + guess["opponent_deck"] + guess["opponent_active"]
            opp_total = Counter(opp_dealt) + Counter(opp_seen)

            # 3) Our guessed cards: face-down prizes and deck
            our_prize_guesses = face_down_prize_guesses(me["prize"], guess["your_prize"])
            our_total = Counter(our_prize_guesses + guess["your_deck"]) + Counter(our_seen)

            # ASSERT
            # 4) The opponent's add up exactly. Ours too, except one card short while our own Active is face-down to us
            assert opp_total == Counter(opp_list)
            our_active_face_down = me["active"] == [None]
            our_missing = Counter(my_deck) - our_total
            our_extra = our_total - Counter(my_deck)
            assert not our_extra
            assert our_missing.total() == (1 if our_active_face_down else 0)


class TestMakeGuessOnFakeBoards:
    # Random games never turn a prize face up, so only a hand-built board reaches this code
    def test_face_up_prizes_are_kept_and_not_dealt_again(self):
        """Verify that face-up prizes keep their card and the hidden cards are the list minus every seen card."""
        # SETUP
        # 1) Both players play 3 Snover and 5 Fighting Energy
        decklist = [BASIC_POKEMON_ID] * 3 + [FIGHTING_ENERGY_ID] * 5
        obs = face_up_prize_board()

        # TESTING
        guess = make_guess(obs, decklist, [decklist])
        us, opponent = players(obs)
        our_dealt = face_down_prize_guesses(us["prize"], guess["your_prize"]) + guess["your_deck"]
        opp_prize_guesses = face_down_prize_guesses(opponent["prize"], guess["opponent_prize"])
        opp_dealt = guess["opponent_hand"] + opp_prize_guesses + guess["opponent_deck"]

        # ASSERT
        # 2) The face-up Snover stays in its slot on both sides
        assert guess["your_prize"][1] == BASIC_POKEMON_ID
        assert guess["opponent_prize"][1] == BASIC_POKEMON_ID

        # 3) We see 2 Snover and 1 Energy, the opponent shows 2 Snover, and the rest is dealt with no filler
        assert Counter(our_dealt) == Counter([BASIC_POKEMON_ID] + [FIGHTING_ENERGY_ID] * 4)
        assert Counter(opp_dealt) == Counter([BASIC_POKEMON_ID] + [FIGHTING_ENERGY_ID] * 5)

    # Real decks have so many Basics that a random deal almost always leaves one, so the fix is forced here
    def test_setup_deck_gets_a_basic_swapped_in(self, monkeypatch):
        """Verify that during setup the list's only Basic moves from the guessed hand into the guessed deck."""
        # SETUP
        # 1) With shuffling off, the opponent's pool deals in list order, so the Snover lands in the hand
        monkeypatch.setattr(random, "shuffle", lambda cards: None)
        decklist = [BASIC_POKEMON_ID] + [FIGHTING_ENERGY_ID] * 7

        # 2) Setup board: we hold 7 Energy, and the opponent has 7 hidden cards in hand and 1 in the deck
        our_hand = [fake_card(FIGHTING_ENERGY_ID, serial, 0) for serial in range(1, 8)]
        us = fake_player(active=[], hand=our_hand, hand_count=7, prize=[], deck_count=1)
        opponent = fake_player(active=[], hand=None, hand_count=7, prize=[], deck_count=1)
        obs = fake_board(0, us, opponent)

        # TESTING
        guess = make_guess(obs, decklist, [decklist])

        # ASSERT
        assert guess["opponent_deck"] == [BASIC_POKEMON_ID]
        assert guess["opponent_hand"] == [FIGHTING_ENERGY_ID] * 7


#========== seen_cards ==========#

class TestSeenCards:
    # A missed face-up prize would be dealt again as a hidden card
    def test_counts_face_up_prizes(self):
        """Verify that a face-up prize is counted as a seen card."""
        obs = face_up_prize_board()
        assert Counter(seen_cards(obs, 1)) == Counter([BASIC_POKEMON_ID, BASIC_POKEMON_ID])


#========== split_unseen_cards ==========#

class TestSplitUnseenCards:
    # A seen card dealt again would give the opponent an extra copy in search
    def test_seen_cards_are_not_dealt(self):
        """Verify that the piles hold the list minus the seen cards, each at its given size."""
        sizes = {"opponent_hand": 1, "opponent_prize": 2, "opponent_deck": 1}
        piles = split_unseen_cards([1, 1, 2, 3, 4], [1], sizes, filler_id=9)
        assert {name: len(pile) for name, pile in piles.items()} == sizes
        assert sorted(piles["opponent_hand"] + piles["opponent_prize"] + piles["opponent_deck"]) == [1, 2, 3, 4]

    # Every pile must be full for search_begin, even when the bookkeeping lost a card
    def test_pads_with_filler_when_cards_run_short(self):
        """Verify that missing cards are filled with filler_id."""
        sizes = {"opponent_hand": 3, "opponent_deck": 3}
        piles = split_unseen_cards([1, 1, 2, 3, 4], [1], sizes, filler_id=9)
        assert sorted(piles["opponent_hand"] + piles["opponent_deck"]) == [1, 2, 3, 4, 9, 9]


#========== ensure_basic_in_draw_pile ==========#

class TestEnsureBasicInDrawPile:
    # Swapping keeps the guess true to the list, where adding a Basic would invent a card
    def test_swaps_in_a_basic_from_another_pile(self):
        """Verify that a Basic from another pile trades places with the top of the draw pile."""
        piles = {"opponent_hand": [BASIC_POKEMON_ID, ENERGY_ID], "opponent_deck": [ENERGY_ID, ENERGY_ID, ENERGY_ID]}
        ensure_basic_in_draw_pile(piles, "opponent_deck", [], [])
        assert piles == {"opponent_hand": [ENERGY_ID, ENERGY_ID], "opponent_deck": [BASIC_POKEMON_ID, ENERGY_ID, ENERGY_ID]}

    # With every Basic face up, the engine still needs one in the deck, so the list supplies it
    def test_takes_a_basic_from_the_list_when_none_is_hidden(self):
        """Verify that the top of the draw pile becomes a Basic from the list when no pile holds one."""
        # Snover is the list's only Basic, and it is already seen in play
        decklist = [ENERGY_ID, ENERGY_ID, ENERGY_ID, BASIC_POKEMON_ID]
        piles = {"opponent_hand": [ENERGY_ID], "opponent_deck": [ENERGY_ID, ENERGY_ID]}
        ensure_basic_in_draw_pile(piles, "opponent_deck", decklist, [BASIC_POKEMON_ID])
        assert piles == {"opponent_hand": [ENERGY_ID], "opponent_deck": [BASIC_POKEMON_ID, ENERGY_ID]}

    # A deck that already works, or has no cards to swap, must not be changed
    @pytest.mark.parametrize("piles", [
        pytest.param({"opponent_hand": [BASIC_POKEMON_ID], "opponent_deck": [ENERGY_ID, BASIC_POKEMON_ID]}, id="has a Basic"),
        pytest.param({"opponent_hand": [BASIC_POKEMON_ID], "opponent_deck": []}, id="empty"),
    ])
    def test_leaves_the_draw_pile_alone(self, piles):
        """Verify that a draw pile with a Basic, or with no cards, is left unchanged."""
        before = {name: list(pile) for name, pile in piles.items()}
        ensure_basic_in_draw_pile(piles, "opponent_deck", [BASIC_POKEMON_ID], [])
        assert piles == before


#========== fill_prize_slots ==========#

class TestFillPrizeSlots:
    # A face-up prize is known, so guessing over it would hide a real card from search
    def test_face_up_prizes_keep_their_card(self):
        """Verify that face-up prizes keep their card and face-down slots take the guesses in order."""
        prize = [None, {"id": BASIC_POKEMON_ID}, None]
        assert fill_prize_slots(prize, [ENERGY_ID, 4]) == [ENERGY_ID, BASIC_POKEMON_ID, 4]


#========== chance_of_drawing ==========#

class TestChanceOfDrawing:
    # This score breaks ties between lists in "inferred" mode, so a wrong value picks the wrong list
    @pytest.mark.parametrize("seen_counts, expected", [
        pytest.param(Counter({ENERGY_ID: 2}), 0.5, id="2 of 3 Energy, 3 of 6 draws"),
        pytest.param(Counter({5: 1}), 0.0, id="card not in list"),
        pytest.param(Counter(), 1.0, id="nothing seen"),
    ])
    def test_chance_of_drawing(self, seen_counts, expected):
        """Verify that the chance matches the count of matching draws over all draws."""
        assert chance_of_drawing(seen_counts, [ENERGY_ID, ENERGY_ID, ENERGY_ID, BASIC_POKEMON_ID]) == expected


#========== infer_opponent_list ==========#

class TestInferOpponentList:
    # A list that can't produce the seen cards is not the opponent's deck
    def test_picks_the_only_list_holding_every_seen_card(self):
        """Verify that the one list holding every seen card is picked."""
        assert infer_opponent_list([[1, 2, 3], [1, 1, 4]], [1, 1]) == [1, 1, 4]

    # When several lists fit, the one that gives the seen cards most easily is the better guess
    def test_prefers_the_list_likelier_to_give_the_seen_cards(self):
        """Verify that among lists that fit, the one likelier to give the seen cards is picked."""
        assert infer_opponent_list([[1, 1, 2, 2], [1, 1, 1, 2]], [1, 1]) == [1, 1, 1, 2]

    # Ties must be settled the same way every time, so the result does not depend on chance
    def test_ties_go_to_the_first_list(self):
        """Verify that two equally likely lists give the first one."""
        opp_lists = [[1, 2], [2, 1]]
        assert infer_opponent_list(opp_lists, [1]) is opp_lists[0]

    # A deck outside the library still needs a full guess, so the nearest list stands in
    def test_falls_back_to_closest_list_plus_missing_cards(self):
        """Verify that with no fitting list, the one missing fewest seen cards is picked with those cards added."""
        assert infer_opponent_list([[4, 4, 4], [1, 2, 3]], [1, 5]) == [1, 2, 3, 5]
