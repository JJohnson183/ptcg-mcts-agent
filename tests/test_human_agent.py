# test_human_agent.py
# Tests for the human player (agents/human_agent.py): input checking and a full game typed by a script.
# play_game finishes its own games, so no test here may call battle_finish.
#
# What we test:
#   - parse_picks: legal picks become indexes; bad input gives a message instead
#   - HumanAgent: asks again after bad input, and a scripted human finishes a game with no illegal answers
#   - every option the engine offers in that game is printed in words, never as a raw type number
#   - --explain: searching bots print their top options and mark the chosen one; explaining changes no answer

import random

import pytest

from agents.human_agent import HumanAgent, parse_picks
from agents.planner_agent import PlannerAgent
from agents.registry import make_agent
from cg.api import to_observation_class
from experiments.play_human import ExplainingBot
from ptcg.engine import SafeAgent, play_game
from ptcg.planner import plan, should_plan
from tests.checks import LUCARIO, CheckedAgent


class ScriptedHuman:
    """Wraps HumanAgent and types the first legal picks for every question, recording everything printed."""

    def __init__(self, bad_answers: list[str] | None = None):
        self.bad_answers = list(bad_answers or [])  # Typed before the first legal answer, to test re-asking
        self.printed = []
        self.select = None
        self.human = HumanAgent(LUCARIO, read=self.type_answer, write=self.printed.append)

    def type_answer(self, prompt: str) -> str:
        """Return the first minCount option numbers (at least one when allowed), as a person would type them."""
        if self.bad_answers:
            return self.bad_answers.pop(0)
        count = min(max(self.select.minCount, 1), self.select.maxCount)
        return " ".join(str(number) for number in range(1, count + 1))

    def __call__(self, obs: dict) -> list[int]:
        if obs.get("select") is not None:
            self.select = to_observation_class(obs).select
        return self.human(obs)


#========== parse_picks ==========#

class TestParsePicks:
    def test_numbers_become_indexes(self):
        """Verify that typed numbers, counted from 1, become engine indexes counted from 0."""
        assert parse_picks("1 3", 1, 2, 4) == [0, 2]
        assert parse_picks("2,4", 2, 2, 4) == [1, 3]

    def test_empty_answer_when_nothing_is_allowed(self):
        """Verify that an empty answer is legal when the engine allows picking nothing."""
        assert parse_picks("", 0, 2, 3) == []

    @pytest.mark.parametrize("text, min_count, max_count", [
        ("abc", 1, 1),   # not a number
        ("0", 1, 1),     # options start at 1
        ("5", 1, 1),     # past the last option
        ("1 1", 1, 2),   # the same option twice
        ("1 2", 1, 1),   # too many
        ("", 1, 1),      # too few
    ])
    def test_bad_input_gives_a_message(self, text, min_count, max_count):
        """Verify that each kind of bad input returns a message instead of picks."""
        assert isinstance(parse_picks(text, min_count, max_count, 4), str)


#========== HumanAgent ==========#

class TestHumanAgent:
    def test_asks_again_after_bad_input(self):
        """Verify that bad answers print a message and the human is asked again, in a real game."""
        scripted = ScriptedHuman(bad_answers=["hello", "99"])
        checked = CheckedAgent(scripted)
        play_game(checked, SafeAgent(make_agent("random", LUCARIO, [LUCARIO])), LUCARIO, LUCARIO, True)
        assert checked.illegal == []
        messages = [line for line in scripted.printed if "Type option numbers" in line or "must be between" in line]
        assert len(messages) == 2

    def test_scripted_human_finishes_a_game_legally(self):
        """Verify that a human typing legal numbers plays a full game with no illegal answers and readable options."""
        scripted = ScriptedHuman()
        checked = CheckedAgent(scripted)
        result, decisions, _ = play_game(checked, SafeAgent(make_agent("random", LUCARIO, [LUCARIO])),
                                         LUCARIO, LUCARIO, True)
        assert result in (0, 1, 2)
        assert checked.illegal == []
        option_lines = [line for line in scripted.printed if line.startswith("  ") and ". " in line]
        assert option_lines, "no options were printed"
        assert not [line for line in option_lines if "Option type" in line]
        assert any(line.startswith("\n======== Turn") for line in scripted.printed)


#========== Think-aloud (play_human --explain) ==========#

class TestExplanation:
    @pytest.mark.parametrize("name", ["planner", "mcts_k1"])
    def test_bot_explains_its_searched_choices(self, name):
        """Verify that a searching bot prints its top options in words, marks the one it chose, and plays legally."""
        printed = []
        bot = CheckedAgent(ExplainingBot(make_agent(name, LUCARIO, [LUCARIO], budget_s=0.02), write=printed.append))
        play_game(bot, SafeAgent(make_agent("random", LUCARIO, [LUCARIO])), LUCARIO, LUCARIO, True)
        assert bot.illegal == []
        searched = [text for text in printed if "Bot considered" in text or "Bot searched" in text]
        assert searched, "the bot never explained a searched decision"
        assert all("<- chosen" in text or "more option" in text for text in searched)
        assert not [text for text in printed if "Option type" in text]

    def test_rule_based_answer_is_named(self):
        """Verify that a decision answered without search is reported as a rule-based answer."""
        printed = []
        bot = ExplainingBot(make_agent("heuristic", LUCARIO, [LUCARIO]), write=printed.append)
        play_game(SafeAgent(bot), SafeAgent(make_agent("random", LUCARIO, [LUCARIO])), LUCARIO, LUCARIO, True)
        assert printed and all("rule-based answer" in text for text in printed)

    def test_explain_does_not_change_the_planners_answer(self):
        """Verify that asking the planner to explain returns the same answer, with one value per option played."""
        checked = []

        class Compare(PlannerAgent):
            def __call__(self, obs):
                if obs["select"] is not None and not checked and should_plan(to_observation_class(obs).select):
                    random.seed(7)
                    plain = plan(obs, self.my_deck, self.opp_lists, 1, 1.0)
                    random.seed(7)
                    explained = {}
                    answer = plan(obs, self.my_deck, self.opp_lists, 1, 1.0, explain=explained)
                    checked.append((plain, answer, explained))
                return super().__call__(obs)

        play_game(SafeAgent(Compare(LUCARIO, [LUCARIO], budget_s=0.02)),
                  SafeAgent(make_agent("random", LUCARIO, [LUCARIO])), LUCARIO, LUCARIO, True)
        plain, answer, explained = checked[0]
        assert plain == answer
        assert explained["kind"] == "planner" and explained["options"]
        assert tuple(answer) in explained["options"]
