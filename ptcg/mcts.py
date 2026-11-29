"""MCTS with determinization: the core agent's search.

Monte Carlo Tree Search (Browne et al., 2012, "A Survey of Monte Carlo Tree Search Methods") builds a game
tree a little at a time and keeps, for every node, a visit count N and a total value W. Each iteration has
four steps:

1. Selection. Start at the root (the current decision) and walk down through nodes already in the tree,
   at each one taking the child with the best balance of "has looked good so far" and "hasn't been tried
   much". We use the PUCT rule:
       score(child) = Q + c * P * sqrt(N_parent) / (1 + N_child),   with Q = W / N
   Q is exploitation (average value of the child). The second term is exploration: large for children with
   a high prior P and few visits, shrinking as they are visited. c sets the balance (about 1.0).
2. Expansion. When the walk reaches a child that has never been visited, create its node by asking the
   engine for the position after that move (search_step). If the engine refuses the move, the child is
   marked invalid and selection picks again.
3. Evaluation. Estimate the new node's value: the heuristic plays both sides from there to a cutoff (the end
   of the opponent's next turn), and the evaluation function scores that position in [-1, 1]. A finished
   game is worth +1 or -1 exactly.
4. Backup. Add the value to W and 1 to N on every node along the path back to the root.

After the time budget runs out, the move played is the root child with the most visits: visits pile up on
moves that kept looking good, so the count is a sturdier choice than the noisy average.

Two players. Values are always stored from the searching player's point of view. At a node where the
opponent chooses, Q is negated before selection, so the opponent is assumed to pick its own best move. This
is the sampled version of minimax's MIN player (Slides 2.3 Adversarial Search).

Determinization (Cowling, Ward and Powley, 2012, "Ensemble Determinization in Monte Carlo Tree Search for
the Imperfect Information Card Game Magic: The Gathering"). The engine can only search a fully specified
game, but our deck order, our prizes and the opponent's hand, deck and prizes are hidden. So we sample one
complete guess of every hidden card (make_guess), which turns the game into a perfect-information one, and
build one tree on it. Repeating this for K guesses and summing the root visit counts by move gives the move
that does best across the guesses, an average over what the hidden cards might be.

Known weakness: strategy fusion. Inside each tree both players act as if the guess were true, so the
opponent "sees" our hand and we "see" theirs. Information Set MCTS (Cowling, Powley and Whitehouse, 2012)
fixes this by sharing one tree across guesses; see docs/report_notes_b.md.

Course links:
- Slides 1.2: the game is partially observable, stochastic, sequential, multi-agent and known, which is why
  hidden cards are sampled rather than searched with plain minimax. This is a utility-based agent.
- Slides 2.2: the heuristic's scores are the prior P, so visits go to promising moves first, like expanding
  the most desirable node in best-first search.
- Slides 2.4: keeping only the top 16 multi-pick combinations by heuristic score is value ordering, "most
  likely values first".
- Slides 2.3: the cutoff plus the linear evaluation function is "cutting off search" with Eval(s).
"""

import itertools
import math
import time
from collections import Counter

from cg.api import Observation, SearchState, SelectContext, SelectType, to_observation_class
from ptcg.evaluation import evaluate
from ptcg.heuristic import pick, score_options
from ptcg.search import open_search, playout, stop_turn, try_step

MAX_MULTI_CHILDREN = 16   # multi-pick selections keep only this many combinations
MULTI_TOP_OPTIONS = 8     # combinations are built from the best-scoring options only
PRIOR_TEMPERATURE = 100   # prior = softmax(score / 100)

# Sub-choices worth searching (besides the main phase): promotions, switches and attack or effect targets
SEARCHED_CONTEXTS = {
    SelectContext.TO_ACTIVE,
    SelectContext.SWITCH,
    SelectContext.DAMAGE,
    SelectContext.DAMAGE_COUNTER,
    SelectContext.DAMAGE_COUNTER_ANY,
    SelectContext.EFFECT_TARGET,
}

#===================== Tree ====================#

class Child:
    """One edge out of a node: the selection to send, its prior, and its node once visited."""

    __slots__ = ("select", "prior", "node", "invalid")

    def __init__(self, select: tuple[int, ...], prior: float):
        self.select = select
        self.prior = prior
        self.node = None
        self.invalid = False


class Node:
    """One engine position in the tree. Keeps its own searchId, so the search never replays moves."""

    __slots__ = ("state", "chooser", "N", "W", "children", "terminal")

    def __init__(self, state: SearchState, last_turn: int):
        current = state.observation.current
        self.state = state
        self.chooser = current.yourIndex  # who picks here, the opponent included
        self.N = 0
        self.W = 0.0
        self.children = None              # built the first time selection reaches this node
        self.terminal = current.result >= 0 or current.turn >= last_turn  # game over or cutoff


def softmax(scores: list[float]) -> list[float]:
    """Return softmax(score / PRIOR_TEMPERATURE), so the best heuristic moves get most of the prior."""
    top = max(scores)
    weights = [math.exp((s - top) / PRIOR_TEMPERATURE) for s in scores]
    total = sum(weights)
    return [w / total for w in weights]


def build_children(observation: Observation) -> list[Child]:
    """Return the children of a position: one per option (plus an empty pick if allowed), or the top multi-picks."""
    select = observation.select
    scores = score_options(observation)
    selections: list[tuple[int, ...]] = []
    sums: list[float] = []

    # 1) Single picks: one child per option, plus picking nothing when minCount is 0
    if select.maxCount <= 1:
        for i, s in enumerate(scores):
            selections.append((i,))
            sums.append(s)
        if select.minCount == 0:
            selections.append(())
            sums.append(0.0)

    # 2) Multi-picks: combinations of the best options, top 16 by summed score, always including the heuristic's pick
    else:
        order = sorted(range(len(scores)), key=lambda i: -scores[i])
        top = order[:max(MULTI_TOP_OPTIONS, select.minCount)]
        candidates = {}
        for k in range(select.minCount, min(select.maxCount, len(top)) + 1):
            for combo in itertools.islice(itertools.combinations(top, k), 2000):
                candidates[tuple(sorted(combo))] = sum(scores[i] for i in combo)
        best = sorted(candidates.items(), key=lambda kv: -kv[1])[:MAX_MULTI_CHILDREN]
        heuristic_pick = tuple(sorted(pick(select, scores)))
        if heuristic_pick not in dict(best):
            best.append((heuristic_pick, sum(scores[i] for i in heuristic_pick)))
        selections = [sel for sel, _ in best]
        sums = [s for _, s in best]

    return [Child(sel, p) for sel, p in zip(selections, softmax(sums))]


def select_child(node: Node, root_player: int, c: float) -> Child | None:
    """Return the child with the best PUCT score from the chooser's point of view, or None if all are invalid."""
    sign = 1.0 if node.chooser == root_player else -1.0  # flip Q at the opponent's nodes (sampled minimax)
    parent_mean = node.W / node.N if node.N else 0.0
    explore = c * math.sqrt(max(node.N, 1))
    best, best_score = None, -math.inf
    for child in node.children:
        if child.invalid:
            continue
        visits = child.node.N if child.node is not None else 0
        q = child.node.W / visits if visits else parent_mean  # unvisited children borrow the parent's average
        score = sign * q + explore * child.prior / (1 + visits)
        if score > best_score:
            best, best_score = child, score
    return best


def leaf_value(node: Node, root_player: int, last_turn: int, leaf: str) -> float:
    """Return the value of a new node: exact if the game ended, else a cutoff playout or Eval right here."""
    if node.terminal or leaf == "eval_only":
        return evaluate(node.state.observation, root_player)
    return playout(node.state, root_player, last_turn)


def run_iteration(root: Node, root_player: int, last_turn: int, c: float, leaf: str) -> None:
    """One MCTS iteration: selection, expansion, evaluation, backup."""
    path = [root]
    node = root
    while True:
        # 1) Cutoff or game over: score the position as it stands
        if node.terminal:
            value = evaluate(node.state.observation, root_player)
            break

        # 2) Selection with PUCT
        if node.children is None:
            node.children = build_children(node.state.observation)
        child = select_child(node, root_player, c)
        if child is None:
            value = evaluate(node.state.observation, root_player)
            break

        # 3) Expansion: step the engine once; a refused selection marks the child invalid and we pick again
        if child.node is None:
            state = try_step(node.state.searchId, list(child.select))
            if state is None:
                child.invalid = True
                continue
            child.node = Node(state, last_turn)
            path.append(child.node)
            value = leaf_value(child.node, root_player, last_turn, leaf)  # 4) Evaluation
            break
        node = child.node
        path.append(node)

    # 5) Backup: every node on the path gets the value (root player's point of view)
    for n in path:
        n.N += 1
        n.W += value

#===================== Core Functions ====================#

def should_search(select) -> bool:
    """Return True when a search is worth its time: at least two options, and a main-phase or target choice."""
    if select is None or len(select.option) < 2:
        return False
    return select.type == SelectType.MAIN or (select.context in SEARCHED_CONTEXTS and select.maxCount == 1)


def choose(obs: dict, my_deck: list[int], opp_lists: list[list[int]], guesses: int = 1, budget_s: float = 1.0,
           c: float = 1.0, cutoff: str = "opp_turn", leaf: str = "playout", stats: dict | None = None,
           mode: str = "known", explain: dict | None = None) -> list[int] | None:
    """Return the selection with the most root visits summed over K determinized trees, or None if nothing was visited.

    explain, if given, is filled with each root selection's visits and prior, for showing why."""
    observation = to_observation_class(obs)
    root_player = observation.current.yourIndex
    last_turn = stop_turn(observation, cutoff)
    visits: Counter = Counter()
    priors: dict = {}
    iterations = 0

    # 1) One tree per guess of the hidden cards, each with an equal share of the time
    for _ in range(guesses):
        deadline = time.perf_counter() + budget_s / guesses
        with open_search(obs, my_deck, opp_lists, mode) as start:
            root = Node(start, last_turn)
            root.terminal = False  # the root is the decision being made, whatever turn it is
            while True:
                run_iteration(root, root_player, last_turn, c, leaf)
                iterations += 1
                if time.perf_counter() >= deadline:
                    break

            # 2) Combine: root options are the same real options in every tree, so add visits by selection
            for child in root.children or []:
                if child.node is not None:
                    visits[child.select] += child.node.N
                priors[child.select] = max(priors.get(child.select, 0.0), child.prior)

    if stats is not None:
        stats["iterations"] = stats.get("iterations", 0) + iterations
        stats["searches"] = stats.get("searches", 0) + 1
    if explain is not None:
        explain.clear()
        explain.update({"kind": "mcts", "iterations": iterations, "options": {
            sel: {"visits": visits[sel], "prior": priors.get(sel, 0.0)} for sel in visits}})
    if not visits:
        return None

    # 3) Most visits; ties go to the higher prior
    best = max(visits, key=lambda sel: (visits[sel], priors.get(sel, 0.0)))
    return list(best)
