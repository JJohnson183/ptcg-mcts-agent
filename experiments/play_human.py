"""Play a game yourself, at the keyboard, against any registry bot.

The board and the options are printed in words; type the option numbers you pick, separated by spaces.
No clock. The bot goes through SafeAgent like in every experiment.

Use (from the repo root):
    python -m experiments.play_human heuristic                   # you and the bot both play Mega Lucario ex
    python -m experiments.play_human mcts_k1 --deck-bot dragapult_ex --second
    python -m experiments.play_human planner --explain --first   # the bot also shows why it chose each move
"""

import argparse
import random
import sys

from agents.human_agent import HumanAgent, explanation_text
from agents.registry import AGENTS, make_agent
from experiments.harness import load_deck
from cg.api import to_observation_class
from ptcg.engine import SafeAgent, play_game


class ExplainingBot:
    """Wraps a bot and prints, after each of its decisions, the options it weighed and the one it chose."""

    def __init__(self, bot, write=print):
        self.bot = bot
        self.write = write

    def __call__(self, obs: dict) -> list[int]:
        answer = self.bot(obs)
        if obs.get("select") is not None:
            text = explanation_text(to_observation_class(obs), getattr(self.bot, "last_explanation", None), answer)
            self.write("\n[bot] " + text)
        return answer


def main():
    """Seat the human and the bot, play one game and say who won."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("bot", choices=sorted(AGENTS), help="the registry agent you play against")
    parser.add_argument("--deck", default="mega_lucario_ex", help="your deck, a file name in decks/")
    parser.add_argument("--deck-bot", default="mega_lucario_ex", help="the bot's deck, a file name in decks/")
    seat = parser.add_mutually_exclusive_group()
    seat.add_argument("--first", action="store_true", help="sit in seat 0")
    seat.add_argument("--second", action="store_true", help="sit in seat 1")
    parser.add_argument("--explain", action="store_true",
                        help="after each bot decision, print the options it weighed and why it chose one")
    args = parser.parse_args()
    # Card names like Poké Pad need UTF-8; Windows consoles and pipes may default to cp1252
    sys.stdout.reconfigure(encoding="utf-8")

    # 1) Build both players; the bot is told the human's real decklist, as in the experiments
    my_deck = load_deck(args.deck)
    bot_deck = load_deck(args.deck_bot)
    human = HumanAgent(my_deck)
    bot = make_agent(args.bot, bot_deck, [my_deck])
    bot = SafeAgent(ExplainingBot(bot) if args.explain else bot)

    # 2) Seat 0 or 1 at random unless chosen (the engine then decides who goes first)
    human_is_seat0 = args.first or (not args.second and random.random() < 0.5)
    print(f"You (seat {0 if human_is_seat0 else 1}, {args.deck}) vs {args.bot} ({args.deck_bot}). "
          "Type option numbers separated by spaces; Ctrl+C quits.")

    # 3) Play and report
    result, decisions, turns = play_game(human, bot, my_deck, bot_deck, human_is_seat0)
    human_seat = 0 if human_is_seat0 else 1
    if result == 2:
        outcome = "Draw"
    elif result == human_seat:
        outcome = "You win"
    else:
        outcome = f"{args.bot} wins"
    print(f"\n{outcome} after {turns} turns ({decisions} decisions).")


if __name__ == "__main__":
    main()
