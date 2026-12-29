"""Agents. Every agent answers choose(state, time_limit) -> (move, SearchInfo).

SearchInfo is the single record of *why* a move was chosen. The developer
mode of the UI and the experiment logs both read this same dict, so what is
shown on screen and what is reported in tables come from one source.

Baseline agents (test opponents, not the final agent):
  RandomAgent  - uniform random legal move.
  GreedyAgent  - one ply, no opponent model (Ch2 'utility-based', Ch3 view
                 without the opponent): material first, centre as tie-break.
The final agent (alpha-beta, Ch6) lives in apex/ai/search.py.
"""

import random
import time

from apex.core.board import CENTER_DIST


def new_info(agent_name):
    return {
        "agent": agent_name,
        "depth": 0,            # deepest fully completed search depth
        "nodes": 0,            # positions visited
        "cutoffs": 0,          # alpha-beta cutoffs
        "tt_hits": 0,          # transposition-table hits
        "time": 0.0,           # seconds spent
        "root_moves": [],      # [(move, score)] best first
        "pv": [],              # principal variation (expected line)
        "eval_breakdown": {},  # feature -> contribution, for the chosen line
        "iterations": [],      # per-depth summary (iterative deepening)
    }


class Agent:
    name = "agent"

    def choose(self, state, time_limit=1.0):
        raise NotImplementedError


class RandomAgent(Agent):
    name = "random"

    def __init__(self, seed=None):
        self.rng = random.Random(seed)

    def choose(self, state, time_limit=1.0):
        info = new_info(self.name)
        moves = state.legal_moves()
        info["nodes"] = len(moves)
        return self.rng.choice(moves), info


class GreedyAgent(Agent):
    """Scores the board after each own move and plays the best (1 ply)."""
    name = "greedy"

    def __init__(self, seed=None):
        self.rng = random.Random(seed)

    def score(self, state, me):
        material = state.lost[-me] - state.lost[me]
        centre = sum(4 - CENTER_DIST[i] for i, c in enumerate(state.board) if c == me) \
               - sum(4 - CENTER_DIST[i] for i, c in enumerate(state.board) if c == -me)
        return 100 * material + centre

    def choose(self, state, time_limit=1.0):
        t0 = time.perf_counter()
        info = new_info(self.name)
        me = state.to_move
        scored = []
        for m in state.legal_moves():
            state.make(m)
            scored.append((self.score(state, me), self.rng.random(), m))
            state.unmake()
        scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
        info.update(depth=1, nodes=len(scored), time=time.perf_counter() - t0,
                    root_moves=[(m, s) for s, _, m in scored])
        return scored[0][2], info
