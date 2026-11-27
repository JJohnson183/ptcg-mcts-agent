"""Replay: plays one game between two registry agents and writes a step-through HTML replay to results/.

Every decision is recorded by the engine with full information (both hands, prizes), so the page shows what
each bot saw, the options it had, the one it chose, and what happened next. For demos and for debugging bots.

Use (from the repo root):
    python -m experiments.replay mcts_k1 heuristic
    python -m experiments.replay heuristic random --deck-b dragapult_ex --budget 0.5
Then open results/replay.html in a browser.

Live: watch a game while it is played. Serve results/ and open the live page, then start the game:
    python -m http.server -d results 8765          (in another terminal)
    open http://localhost:8765/live.html?live
    python -m experiments.replay mcts_k1 heuristic --live --delay 1
"""

import argparse
import json
import os
import random
import time
from pathlib import Path

from agents.registry import AGENTS, make_agent
from cg.game import battle_finish, battle_select, battle_start, visualize_data
from ptcg.engine import ATTACKS_BY_ID, CARDS_BY_ID, SafeAgent

VIEWER = Path(__file__).with_name("replay_viewer.html")
OUT_DIR = Path("results")

#===================== Helpers ====================#

def load_deck(name: str) -> list[int]:
    """Return a deck from decks/<name>.csv, one card ID per line."""
    return [int(x) for x in Path(f"decks/{name}.csv").read_text().split()]


def slim(entry: dict) -> dict:
    """Return a decision without the deck contents, which the page never shows and which make the file large."""
    entry = json.loads(json.dumps(entry))
    for player in entry["current"]["players"]:
        player.pop("deck", None)
    return entry


def write_json(path: Path, data: dict) -> None:
    """Write JSON through a temporary file and a rename, so a page polling the file never reads half of it."""
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def play_recorded(agent_a, agent_b, deck_a: list[int], deck_b: list[int], a_is_player0: bool,
                  on_move=None, delay: float = 0.0) -> list[dict]:
    """Play one full game and return the engine's record of every decision (visualize_data), finishing the game once.

    on_move(record) is called after every decision with the record so far (live mode); delay pauses between moves.
    """
    deck0, deck1 = (deck_a, deck_b) if a_is_player0 else (deck_b, deck_a)
    agents = (agent_a, agent_b) if a_is_player0 else (agent_b, agent_a)
    obs, start = battle_start(deck0, deck1)
    try:
        if start.errorPlayer >= 0:
            raise ValueError(f"deck error type {start.errorType} in seat {start.errorPlayer}")
        while obs["current"]["result"] < 0:
            if on_move is not None:
                on_move(json.loads(visualize_data()))
                time.sleep(delay)
            obs = battle_select(agents[obs["current"]["yourIndex"]](obs))
        return json.loads(visualize_data())
    finally:
        battle_finish()

#===================== Main ====================#

def main():
    """Play the game, then write the replay page with the record embedded."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("agent_a", choices=sorted(AGENTS))
    parser.add_argument("agent_b", choices=sorted(AGENTS))
    parser.add_argument("--deck-a", default="mega_lucario_ex")
    parser.add_argument("--deck-b", default="mega_lucario_ex")
    parser.add_argument("--budget", type=float, help="seconds per searched decision for search agents")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--a-second", action="store_true", help="seat agent A second (player 1)")
    parser.add_argument("--live", action="store_true", help="write results/live.json after every move for live.html")
    parser.add_argument("--delay", type=float, default=0.0, help="seconds to pause after each move in live mode")
    args = parser.parse_args()
    random.seed(args.seed)

    # 1) Build both bots (search settings only for search agents) and play
    deck_a, deck_b = load_deck(args.deck_a), load_deck(args.deck_b)
    settings = lambda name: {"budget_s": args.budget} if args.budget and (name == "planner" or name.startswith("mcts")) else {}
    bot_a = SafeAgent(make_agent(args.agent_a, deck_a, [deck_b], **settings(args.agent_a)))
    bot_b = SafeAgent(make_agent(args.agent_b, deck_b, [deck_a], **settings(args.agent_b)))
    a_is_player0 = not args.a_second

    # 2) Names for every card and attack the page may need, and who sits where
    ids = {c.cardId: c.name for c in CARDS_BY_ID.values() if c.cardId in set(deck_a + deck_b)}
    attacks = {a: ATTACKS_BY_ID[a].name for cid in ids for a in CARDS_BY_ID[cid].attacks}
    seats = [f"{args.agent_a} ({args.deck_a})", f"{args.agent_b} ({args.deck_b})"]
    if not a_is_player0:
        seats.reverse()
    OUT_DIR.mkdir(exist_ok=True)
    live_file = OUT_DIR / "live.json"
    header = {"seats": seats, "cards": ids, "attacks": attacks}

    # 3) Play; in live mode publish the record after every move
    on_move = None
    if args.live:
        (OUT_DIR / "live.html").write_text(VIEWER.read_text(encoding="utf-8"), encoding="utf-8")
        write_json(live_file, {**header, "record": [], "done": False})
        on_move = lambda record: write_json(live_file, {**header, "record": [slim(e) for e in record], "done": False})
        print("live: open http://localhost:8765/live.html?live (serve results/ with python -m http.server -d results 8765)")
    record = [slim(e) for e in play_recorded(bot_a, bot_b, deck_a, deck_b, a_is_player0, on_move, args.delay)]
    data = {**header, "record": record, "done": True,
            "fallbacks": {args.agent_a: bot_a.fallbacks, args.agent_b: bot_b.fallbacks}}
    if args.live:
        write_json(live_file, data)

    # 4) Embed the data in the viewer page for a saved replay
    page = VIEWER.read_text(encoding="utf-8").replace("/*REPLAY_DATA*/null", json.dumps(data, ensure_ascii=False))
    out = OUT_DIR / "replay.html"
    out.write_text(page, encoding="utf-8")
    result = record[-1]["current"]["result"]
    winner = seats[result] if result in (0, 1) else "draw"
    print(f"{len(record)} decisions, turn {record[-1]['current']['turn']}, winner: {winner}")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
