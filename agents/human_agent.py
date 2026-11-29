"""Human player: prints the board and the options in words, then reads the picks typed at the keyboard.

It is one more agent(obs) -> list[int], so it plays through the same play_game loop as any bot, with no clock.
"""

from typing import Callable

from cg.api import AreaType, EnergyType, LogType, Observation, OptionType, Pokemon, SelectContext, to_observation_class
from ptcg.engine import ATTACKS_BY_ID, CARDS_BY_ID

# Short energy names for the board, such as [Fighting, Fighting]
ENERGY_NAMES = {energy.value: energy.name.replace("_", " ").title() for energy in EnergyType}

# What each log line says happened, for the "Since your last choice" recap (other log types are skipped)
RECAP_TYPES = {LogType.PLAY, LogType.ATTACH, LogType.EVOLVE, LogType.ATTACK, LogType.SWITCH, LogType.COIN,
               LogType.TURN_START, LogType.RESULT}

#===================== Words for cards ====================#

def card_name(card_id: int | None) -> str:
    """Return a card's name, or "a card" when the engine gave no id."""
    if card_id is None or card_id not in CARDS_BY_ID:
        return "a card"
    return CARDS_BY_ID[card_id].name


def pokemon_text(pokemon: Pokemon | None) -> str:
    """Return a Pokémon as Name HP/MaxHP [energy types], plus its tools."""
    if pokemon is None:
        return "face-down"
    energies = ", ".join(ENERGY_NAMES.get(int(energy), "?") for energy in pokemon.energies)
    text = f"{card_name(pokemon.id)} {pokemon.hp}/{pokemon.maxHp} [{energies}]"
    if pokemon.tools:
        text += " tool: " + ", ".join(card_name(tool.id) for tool in pokemon.tools)
    return text


def card_at(observation: Observation, area: int, index: int, player: int | None) -> str:
    """Return the name of the card an option points at, by its area and index."""
    state = observation.current
    side = state.players[state.yourIndex if player is None else player]
    lists = {
        AreaType.DECK: observation.select.deck,
        AreaType.HAND: side.hand,
        AreaType.DISCARD: side.discard,
        AreaType.ACTIVE: side.active,
        AreaType.BENCH: side.bench,
        AreaType.PRIZE: side.prize,
        AreaType.STADIUM: state.stadium,
        AreaType.LOOKING: state.looking,
    }
    cards = lists.get(area)
    if cards is None or index is None or index >= len(cards) or cards[index] is None:
        return "a face-down card"
    name = card_name(cards[index].id)
    if area == AreaType.ACTIVE:
        return f"{name} (Active)"
    if area == AreaType.BENCH:
        return f"{name} (Bench {index + 1})"
    return name


def option_text(observation: Observation, option) -> str:
    """Return one option in words, such as "Attack: Aura Jab" or "Attach Fighting Energy to Riolu (Bench 1)"."""
    me = observation.current.yourIndex
    owner = option.playerIndex
    theirs = "Opponent's " if owner is not None and owner != me else ""
    match option.type:
        case OptionType.PLAY:
            return f"Play {card_at(observation, AreaType.HAND, option.index, me)}"
        case OptionType.ATTACH:
            return (f"Attach {card_at(observation, option.area, option.index, me)} to "
                    f"{card_at(observation, option.inPlayArea, option.inPlayIndex, me)}")
        case OptionType.EVOLVE:
            return (f"Evolve {card_at(observation, option.inPlayArea, option.inPlayIndex, me)} into "
                    f"{card_at(observation, option.area, option.index, me)}")
        case OptionType.ABILITY:
            return f"Use the ability of {card_at(observation, option.area, option.index, me)}"
        case OptionType.DISCARD:
            return f"Discard {card_at(observation, option.area, option.index, me)}"
        case OptionType.RETREAT:
            return "Retreat your Active Pokémon"
        case OptionType.ATTACK:
            attack = ATTACKS_BY_ID.get(option.attackId)
            if attack is None:
                return "Attack"
            return f"Attack: {attack.name} ({attack.damage} damage)"
        case OptionType.END:
            return "End your turn"
        case OptionType.CARD:
            return theirs + card_at(observation, option.area, option.index, owner)
        case OptionType.TOOL_CARD:
            return f"{theirs}tool on {card_at(observation, option.area, option.index, owner)}"
        case OptionType.ENERGY_CARD | OptionType.ENERGY:
            return f"{theirs}Energy on {card_at(observation, option.area, option.index, owner)}"
        case OptionType.NUMBER:
            return str(option.number)
        case OptionType.YES:
            return "Yes"
        case OptionType.NO:
            return "No"
        case OptionType.SKILL:
            return f"Effect of {card_name(option.cardId)}"
        case _:
            return f"Option type {int(option.type)}"

#===================== Board ====================#

def side_text(observation: Observation, seat: int, title: str) -> list[str]:
    """Return one player's lines: prizes, deck and hand counts, Active, Bench, and the hand when it's ours."""
    player = observation.current.players[seat]
    conditions = [name for name in ("poisoned", "burned", "asleep", "paralyzed", "confused") if getattr(player, name)]
    active = pokemon_text(player.active[0]) if player.active else "none"
    if conditions:
        active += " (" + ", ".join(conditions) + ")"
    lines = [f"{title}: prizes left {len(player.prize)}, deck {player.deckCount}, hand {player.handCount}, "
             f"discard {len(player.discard)}",
             f"  Active: {active}"]
    for number, pokemon in enumerate(player.bench, start=1):
        lines.append(f"  Bench {number}: {pokemon_text(pokemon)}")
    if not player.bench:
        lines.append("  Bench: empty")
    if player.hand is not None:
        lines.append("  Hand: " + (", ".join(card_name(card.id) for card in player.hand) or "empty"))
    return lines


def board_text(observation: Observation) -> str:
    """Return the board: the turn, the opponent's side, the stadium, then the human's side."""
    state = observation.current
    me = state.yourIndex
    lines = [f"======== Turn {state.turn} ========"]
    lines += side_text(observation, 1 - me, "Opponent")
    if state.stadium:
        lines.append(f"Stadium: {card_name(state.stadium[0].id)}")
    lines += side_text(observation, me, "You")
    return "\n".join(lines)


def recap_text(observation: Observation) -> str:
    """Return the main things that happened since the human's last choice, one per line."""
    me = observation.current.yourIndex
    lines = []
    for log in observation.logs or []:
        if log.type not in RECAP_TYPES:
            continue
        who = "You" if log.playerIndex == me else "Opponent"
        match log.type:
            case LogType.TURN_START:
                lines.append(f"-- {who}r turn starts --" if who == "You" else "-- Opponent's turn starts --")
            case LogType.PLAY:
                lines.append(f"{who} played {card_name(log.cardId)}")
            case LogType.ATTACH:
                lines.append(f"{who} attached {card_name(log.cardId)} to {card_name(log.cardIdTarget)}")
            case LogType.EVOLVE:
                lines.append(f"{who} evolved {card_name(log.cardIdTarget)} into {card_name(log.cardId)}")
            case LogType.ATTACK:
                attack = ATTACKS_BY_ID.get(log.attackId)
                lines.append(f"{who} attacked with {attack.name if attack else 'an attack'}")
            case LogType.SWITCH:
                lines.append(f"{who} switched {card_name(log.cardIdActive)} and {card_name(log.cardIdBench)}")
            case LogType.COIN:
                lines.append(f"{who} flipped {'heads' if log.head else 'tails'}")
            case LogType.RESULT:
                lines.append("Game over")
    return "\n".join(lines)

#===================== Bot's reasoning (think-aloud) ====================#

def selection_text(observation: Observation, selection) -> str:
    """Return a selection (a tuple of option indexes) in words, joined with "+"."""
    options = observation.select.option
    return " + ".join(option_text(observation, options[i]) for i in selection)


def explanation_text(observation: Observation, explanation: dict | None, answer: list[int], top: int = 3) -> str:
    """Return why a bot chose its answer: its top options with their values, or that a rule answered.

    explanation is a planner's or MCTS agent's last_explanation: {"kind": "planner" | "mcts", "options": {...}}.
    """
    chosen = tuple(answer)
    if not explanation or not explanation.get("options"):
        return f"Bot chose: {selection_text(observation, chosen)} (rule-based answer, no search)"
    options = explanation["options"]
    if explanation["kind"] == "planner":
        ranked = sorted(options, key=lambda sel: -options[sel]["mean"])
        lines = ["Bot considered (outlook after your next turn, -1 = losing, +1 = winning):"]
        for rank, sel in enumerate(ranked[:top], start=1):
            value = options[sel]
            mark = "  <- chosen" if sel == chosen else ""
            lines.append(f"  {rank}. {selection_text(observation, sel)}: {value['mean']:+.2f} "
                         f"over {value['guesses']} guesses of your hidden cards{mark}")
    else:
        total = sum(value["visits"] for value in options.values()) or 1
        ranked = sorted(options, key=lambda sel: -options[sel]["visits"])
        lines = [f"Bot searched {total:,} simulations (it plays the option it explored most):"]
        for rank, sel in enumerate(ranked[:top], start=1):
            mark = "  <- chosen" if sel == chosen else ""
            lines.append(f"  {rank}. {selection_text(observation, sel)}: "
                         f"{100 * options[sel]['visits'] / total:.0f}% of simulations{mark}")
    if len(ranked) > top:
        more = len(ranked) - top
        lines.append(f"  ... and {more} more option{'s' if more > 1 else ''}")
    return "\n".join(lines)

#===================== Input ====================#

def question_text(observation: Observation) -> str:
    """Return what the engine is asking and how many picks it wants."""
    select = observation.select
    what = SelectContext(select.context).name.replace("_", " ").lower()
    if select.minCount == select.maxCount:
        count = f"pick {select.minCount}"
    else:
        count = f"pick {select.minCount} to {select.maxCount}"
    return f"Choose ({what}), {count}:"


def parse_picks(text: str, min_count: int, max_count: int, option_count: int) -> list[int] | str:
    """Return the typed option numbers as indexes, or a message saying what's wrong with them."""
    words = text.replace(",", " ").split()
    if not all(word.isdigit() for word in words):
        return "Type option numbers separated by spaces, such as: 1 3"
    picks = [int(word) - 1 for word in words]  # Options are shown from 1, the engine counts from 0
    if any(pick < 0 or pick >= option_count for pick in picks):
        return f"Each number must be between 1 and {option_count}."
    if len(set(picks)) != len(picks):
        return "Pick each option at most once."
    if not min_count <= len(picks) <= max_count:
        return f"Pick between {min_count} and {max_count} options." if min_count != max_count \
            else f"Pick exactly {min_count}."
    return picks


class HumanAgent:
    """A player at the keyboard: shows the board and options, and asks again until the picks are legal."""

    def __init__(self, my_deck: list[int], read: Callable[[str], str] = input, write: Callable[[str], None] = print):
        self.my_deck = my_deck
        self.read = read
        self.write = write

    def __call__(self, obs: dict) -> list[int]:
        """Return the human's picks for this decision, or the deck when the engine asks for it."""
        if obs.get("select") is None:
            return list(self.my_deck)
        observation = to_observation_class(obs)
        recap = recap_text(observation)
        if recap:
            self.write("\nSince your last choice:\n" + recap)
        self.write("\n" + board_text(observation))
        self.write("\n" + question_text(observation))
        options = observation.select.option
        for number, option in enumerate(options, start=1):
            self.write(f"  {number}. {option_text(observation, option)}")

        # Ask until the picks are legal; an empty answer is fine when the engine allows picking nothing
        select = observation.select
        while True:
            picks = parse_picks(self.read("> "), select.minCount, select.maxCount, len(options))
            if isinstance(picks, list):
                return picks
            self.write(picks)
