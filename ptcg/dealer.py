"""Hidden-card dealer: guesses every card the agent can't see, so the engine can search."""

import math
import random
from collections import Counter

from ptcg.engine import CARDS_BY_ID

#===================== Placeholder cards ====================#

# Both from decks/sample.csv: filler for every hidden card, and the Pokémon the engine requires
ENERGY_ID = 3  # Basic {W} Energy
BASIC_POKEMON_ID = 722  # Snover

#===================== Seen cards and splitting ====================#

def seen_cards(obs: dict, idx: int) -> list[int]:
    """Return the card IDs of every face-up card that player idx owns."""
    # 1) Each Pokémon in play, plus the cards under it and attached to it (Bench and active)
    state = obs["current"]
    player = state["players"][idx]
    cards = []
    for pokemon in player["active"] + player["bench"]:
        if pokemon is None:  # A face-down Active during setup
            continue
        cards.append(pokemon)
        cards += pokemon["preEvolution"] + pokemon["energyCards"] + pokemon["tools"]

    # 2) The hand (None for the opponent), the discard pile and any face-up prizes
    cards += (player["hand"] or []) + player["discard"]
    for card in player["prize"]:
        if card is not None:
            cards.append(card)

    # 3) Cards outside the player's zones: the Stadium, cards shown by an effect, and the card whose effect is running
    shared = state["stadium"] + (state["looking"] or [])
    effect_card = obs["select"]["effect"]
    if effect_card is not None:
        shared.append(effect_card)
    for card in shared:
        if card is not None and card["playerIndex"] == idx:
            cards.append(card)

    # 4) Count each card once, since the effect card can also be in play (a Pokémon using its Ability)
    ids_by_serial = {card["serial"]: card["id"] for card in cards}
    return list(ids_by_serial.values())


def unseen_cards(decklist: list[int], seen: list[int]) -> list[int]:
    """Return the cards of decklist that can still be hidden: the list minus one copy per seen card."""
    # Example: decklist [6, 6, 6, 678] with seen [6, 678] gives [6, 6]
    return list((Counter(decklist) - Counter(seen)).elements())


def split_unseen_cards(decklist: list[int], seen: list[int], sizes: dict[str, int], filler_id: int) -> dict[str, list[int]]:
    """Shuffle the cards of decklist not yet seen and split them into named piles of the given sizes."""
    # 1) The cards that can still be hidden, in random order
    pool = unseen_cards(decklist, seen)
    random.shuffle(pool)

    # 2) Pad with filler only if a card was missed somewhere, so every pile is full
    needed = sum(sizes.values())
    pool += [filler_id] * max(0, needed - len(pool))

    # 3) Cut the pool into piles in the order sizes lists them, for example hand, then prizes, then deck
    piles = {}
    start = 0
    for name, size in sizes.items():
        piles[name] = pool[start:start + size]
        start += size
    return piles

#===================== Engine rules ====================#

def pick_hidden_basic(decklist: list[int], seen: list[int]) -> int:
    """Return a random Basic Pokémon from the cards of decklist not yet seen, or from the whole list if none is left."""
    # 1) Pick from the Basics that can still be hidden, one entry per copy
    hidden_basics = [card_id for card_id in unseen_cards(decklist, seen) if CARDS_BY_ID[card_id].basic]
    if hidden_basics:
        return random.choice(hidden_basics)

    # 2) None is hidden, but the engine still needs a Basic, so take one from the whole list
    list_basics = [card_id for card_id in decklist if CARDS_BY_ID[card_id].basic]
    return random.choice(list_basics)


def ensure_basic_in_draw_pile(piles: dict[str, list[int]], draw_pile_name: str, decklist: list[int], seen: list[int]) -> None:
    """Make sure the draw pile holds a Basic Pokémon, which the engine needs during setup."""
    # 1) Nothing to do if the draw pile is empty or already has a Basic
    draw_pile = piles[draw_pile_name]
    has_basic = any(CARDS_BY_ID[card_id].basic for card_id in draw_pile)
    if not draw_pile or has_basic:
        return

    # 2) Trade the top card of the draw pile for a Basic from another hidden pile, so every pile keeps its size
    for name, pile in piles.items():
        if name == draw_pile_name:
            continue
        for i, card_id in enumerate(pile):
            if CARDS_BY_ID[card_id].basic:
                pile[i] = draw_pile[0]
                draw_pile[0] = card_id
                return

    # 3) No Basic is hidden anywhere, so put one from the list on top of the draw pile
    draw_pile[0] = pick_hidden_basic(decklist, seen)


def fill_prize_slots(prize: list[dict | None], guessed: list[int]) -> list[int]:
    """Return the full prize list: face-up prizes keep their real card, face-down slots take the guesses in order."""
    filled = []
    guesses = iter(guessed)  # next(guesses) hands out the guesses one at a time
    for card in prize:
        if card is None:
            filled.append(next(guesses)) # Take the next guess for a face-down prize
        else:
            filled.append(card["id"]) #Known prize card
    return filled

#===================== Modes ====================#
def chance_of_drawing(seen_counts: Counter, decklist: list[int]) -> float:
    """Return the chance that drawing as many cards as were seen from decklist gives exactly the seen cards."""
    # A higher chance means this list explains the opponent's seen cards better
    # math.comb(n, k) counts the ways to pick k cards out of n, for example 2 of 3 Energy can be picked 3 ways

    # 1) Ways to draw exactly the seen cards, picking each seen card's copies from its copies in the list
    copies_in_list = Counter(decklist)
    matching_draws = 1
    for card_id, seen_copies in seen_counts.items():
        # Picks for different cards pair up: 3 ways for the Energy and 2 for the Snover make 3 * 2 = 6 draws
        matching_draws *= math.comb(copies_in_list[card_id], seen_copies)

    # 2) Divide by every way to draw that many cards from the list, so the result is a chance from 0 to 1
    cards_seen = sum(seen_counts.values())
    all_draws = math.comb(len(decklist), cards_seen)
    return matching_draws / all_draws

# Stand-in cards for every hidden card, all energy except required Basics
def placeholder_guess(obs: dict) -> dict:
    """Return a guess with every hidden card set to stand-in cards, for the "placeholder" mode."""
    # 1) Get both players' states from the observation
    state = obs["current"]
    me = state["players"][state["yourIndex"]]
    opp = state["players"][1 - state["yourIndex"]]

    # 2) Both decks need one Basic Pokémon during setup, and a face-down Active must be a Pokémon
    opp_active_face_down = len(opp["active"]) > 0 and opp["active"][0] is None
    your_deck = [ENERGY_ID] * me["deckCount"] # Fill our deck with Energy cards
    opp_deck = [ENERGY_ID] * opp["deckCount"] # Fill the opponent's deck with Energy cards
    for deck in (your_deck, opp_deck):
        if deck:
            deck[0] = BASIC_POKEMON_ID

    # 3) Fill every other hidden card with energy, each list sized to match the real game
    return {
        "your_deck": your_deck,
        "your_prize": [ENERGY_ID] * len(me["prize"]),
        "opponent_deck": opp_deck,
        "opponent_prize": [ENERGY_ID] * len(opp["prize"]),
        "opponent_hand": [ENERGY_ID] * opp["handCount"],
        "opponent_active": [BASIC_POKEMON_ID] if opp_active_face_down else [],
    }

def infer_opponent_list(opp_lists: list[list[int]], seen: list[int]) -> list[int]:
    """Return the deck list that best explains the opponent's seen cards, for the "inferred" mode."""
    # 1) Count the seen cards once, to compare against each list
    seen_counts = Counter(seen)

    # 2) Check each list in order for the seen cards it can't explain
    likeliest_list = None
    likeliest_score = -1.0
    closest_list = opp_lists[0]
    closest_missing = None
    for decklist in opp_lists:
        # Example: seen [1, 1, 4] against the list [1, 4, 5] gives missing [1]
        missing = list((seen_counts - Counter(decklist)).elements())

        # 2.1) A list missing some seen cards is kept only if it misses fewer than the closest so far
        if missing:
            is_closer = closest_missing is None or len(missing) < len(closest_missing)
            if is_closer:
                closest_list = decklist
                closest_missing = missing
            continue

        # 2.2) A list explaining every seen card is scored by how likely a random draw from it gives exactly those cards
        # Example: 30 seen Water Energy are likelier from a list with 40 of them than one with 35
        score = chance_of_drawing(seen_counts, decklist)
        if score > likeliest_score:
            likeliest_list = decklist
            likeliest_score = score

    # 3) The likeliest list that explains every seen card wins, and ties go to the first
    if likeliest_list is not None:
        return likeliest_list

    # 4) No list explains them all, so take the closest one and add the seen cards it lacks
    return closest_list + closest_missing

#===================== Guess ====================#
# known: pass in the opponent's real deck list, inferred: pick the list that best explains their seen cards, placeholder: fill every hidden card with stand-ins
def make_guess(obs: dict, my_deck: list[int], opp_lists: list[list[int]], mode: str = "known") -> dict:
    """Return a guess for every hidden card in the game, so the engine can search."""
    # 1) The placeholder mode uses stand-in cards instead of real ones
    if mode == "placeholder":
        return placeholder_guess(obs)

    # 2) Get both players' states and what each has face up
    state = obs["current"]
    me_idx = state["yourIndex"]
    opp_idx = 1 - me_idx
    me = state["players"][me_idx]
    opp = state["players"][opp_idx]
    our_seen = seen_cards(obs, me_idx)
    opp_seen = seen_cards(obs, opp_idx)

    # 3) The opponent's deck list: given outright when known, or picked to fit their seen cards when inferred
    if mode == "known":
        opp_list = opp_lists[0]
    elif mode == "inferred":
        opp_list = infer_opponent_list(opp_lists, opp_seen)
    else:
        raise ValueError(f"unknown mode {mode!r}, expected 'known', 'inferred' or 'placeholder'")

    # 4) A face-down opponent Active must be a Basic, so pick it first and take it out of the cards left to split
    opp_active = []
    if opp["active"] == [None]:
        opp_active = [pick_hidden_basic(opp_list, opp_seen)]
        opp_seen += opp_active

    # 5) Split each player's unseen cards into their hidden piles, guessing only face-down prizes
    our_sizes = {"your_prize": me["prize"].count(None), "your_deck": me["deckCount"]}
    opp_sizes = {"opponent_hand": opp["handCount"], "opponent_prize": opp["prize"].count(None), "opponent_deck": opp["deckCount"]}
    our_piles = split_unseen_cards(my_deck, our_seen, our_sizes, ENERGY_ID)
    opp_piles = split_unseen_cards(opp_list, opp_seen, opp_sizes, ENERGY_ID)

    # 6) During setup each draw pile needs a Basic Pokémon, or every search step fails
    if state["turn"] == 0:
        ensure_basic_in_draw_pile(our_piles, "your_deck", my_deck, our_seen)
        ensure_basic_in_draw_pile(opp_piles, "opponent_deck", opp_list, opp_seen)

    # 7) Put face-up prizes back in their slots, so each prize list has its full length
    guess = our_piles | opp_piles # Merge the two dictionaries into one guess
    guess["your_prize"] = fill_prize_slots(me["prize"], our_piles["your_prize"])
    guess["opponent_prize"] = fill_prize_slots(opp["prize"], opp_piles["opponent_prize"])
    guess["opponent_active"] = opp_active
    return guess
