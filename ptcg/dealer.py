"""Hidden-card dealer: guesses every card the agent can't see, so the engine can search."""

#===================== Placeholder cards ====================#

# Both from decks/sample.csv: filler for every hidden card, and the Pokémon the engine requires
ENERGY_ID = 3  # Basic {W} Energy
BASIC_POKEMON_ID = 722  # Snover

#===================== Core Functions ====================#

# TEMP: placeholder guesser. Every hidden card is a Basic Energy, except the Pokémon the engine requires.
#       Enough for search to run, not the final setup; the real dealer will be swapped in and callers don't need to be updated
def make_guess(obs: dict, my_deck: list[int], opp_lists: list[list[int]], mode: str = "known") -> dict:
    """Return a guess for every hidden card in the game, so the engine can search."""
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
