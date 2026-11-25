"""Engine speed, timed with random bots so their own move choice adds almost nothing."""

import random
import time
from pathlib import Path

from agents.random_agent import random_agent
from cg.api import search_begin, search_end, search_step, to_observation_class
from cg.game import battle_finish, battle_select, battle_start
from ptcg.dealer import make_guess
from ptcg.engine import play_game

# Sample 60-card deck, one card ID per line
DECK = [int(x) for x in Path("decks/sample.csv").read_text().split()]
GAMES = 100
SEARCHES = 20
STEPS_PER_SEARCH = 500
SEARCH_CHANCE = 0.05  # About 1 in 20 moves, so searches spread across games and game stages

#===================== Game speed ====================#

def time_random_games(games: int) -> dict:
    """Play random-vs-random games and return total seconds, games per second, decisions per second and mean turns."""
    # 1) Play every game inside one timer, so the time covers only game play
    decisions = 0
    turns = 0
    start = time.perf_counter()
    for _ in range(games):
        _, game_decisions, game_turns = play_game(random_agent, random_agent, DECK, DECK, True)
        decisions += game_decisions
        turns += game_turns
    seconds = time.perf_counter() - start

    # 2) Turn the totals into rates over the whole run
    return {
        "seconds": seconds,
        "games_per_s": games / seconds,
        "decisions_per_s": decisions / seconds,
        "mean_turns": turns / games,
    }

#===================== Search speed ====================#

def time_random_search(searches: int, steps_per_search: int) -> dict:
    """Search from real random-game decisions with random moves and return total seconds, search_begin and search_step calls per second, and errors."""
    searches_done = 0
    step_errors = 0
    begin_seconds = 0.0
    step_seconds = 0.0

    # 1) Play random games until enough boards have been searched
    while searches_done < searches:
        obs, _ = battle_start(DECK, DECK)
        try:
            while obs["current"]["result"] < 0:
                # 2) Now and then, pause the real game and time a search from this position
                if searches_done < searches and random.random() < SEARCH_CHANCE:
                    obs_for_search = to_observation_class(obs)
                    hidden_card_guess = make_guess(obs, DECK, [DECK])

                    # 2.1) Time only the engine building the search's starting board, not our guess
                    start = time.perf_counter()
                    start_state = search_begin(obs_for_search, **hidden_card_guess)
                    begin_seconds += time.perf_counter() - start

                    # 2.2) Time the search_step calls
                    search_state = start_state
                    start = time.perf_counter()
                    for _ in range(steps_per_search):
                        if search_state.observation.current.result >= 0:
                            search_state = start_state
                        decision = search_state.observation.select
                        # Same pick as random_agent, which reads the dict form; search gives the class form
                        pick = random.sample(range(len(decision.option)), decision.maxCount)
                        try:
                            search_state = search_step(search_state.searchId, pick)
                        except (ValueError, RuntimeError):
                            step_errors += 1
                            search_state = start_state
                    step_seconds += time.perf_counter() - start
                    searches_done += 1
                    search_end()

                obs = battle_select(random_agent(obs))
        finally:
            battle_finish()

    # 3) Rates cover only the timed search calls, not the games played around them
    return {
        "seconds": begin_seconds + step_seconds,
        "search_begin_per_s": searches / begin_seconds,
        "search_step_per_s": searches * steps_per_search / step_seconds,
        "step_errors": step_errors,
    }

#===================== Main ====================#

if __name__ == "__main__":
    game = time_random_games(GAMES)
    print(f"Game speed ({GAMES} random-vs-random games)")
    print(f"  total seconds:        {game['seconds']:.2f}")
    print(f"  games per second:     {game['games_per_s']:.1f}")
    print(f"  decisions per second: {game['decisions_per_s']:.0f}")
    print(f"  mean turns per game:  {game['mean_turns']:.1f}")

    search = time_random_search(SEARCHES, STEPS_PER_SEARCH)
    print(f"Search speed ({SEARCHES} searches, {STEPS_PER_SEARCH} random search_step calls each)")
    print(f"  total seconds:            {search['seconds']:.2f}")
    print(f"  search_begin per second:  {search['search_begin_per_s']:.0f}")
    print(f"  search_step per second:   {search['search_step_per_s']:.0f}")
    print(f"  search_step errors:       {search['step_errors']} of {SEARCHES * STEPS_PER_SEARCH}")
