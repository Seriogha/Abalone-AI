"""Fixed two-ply AND-OR search using the existing mutable engine.

Our move is an OR choice (maximize); the opponent's replies form an AND
node (take the worst score). This is bounded adversarial evaluation, not a
full contingent-plan solver. No pruning or transposition table is added.
"""

import time
from math import inf

from apex.ai.agents import GreedyAgent, new_info


class TwoPlyAndOrAgent(GreedyAgent):
    """Reply-aware baseline with the unchanged GreedyAgent.score heuristic.

    Inherits seeded tie-breaking and choose(state, time_limit) compatibility.
    Like the existing baselines, time_limit is not enforced: every candidate
    and reply is examined to complete the fixed two-ply search.
    """

    name = "and_or"

    def _value(self, state, me):
        """Honor all engine ending rules before using the heuristic."""
        winner = state.winner()
        if winner is not None:
            if winner == 0:
                return 0.0
            return inf if winner == me else -inf
        # As in the arena, no legal move is a draw (not tested by winner()).
        if not state.legal_moves():
            return 0.0
        return self.score(state, me)

    def choose(self, state, time_limit=1.0):
        """Return (move, SearchInfo), restoring the entire input state.

        Return (None, info) when already terminal or without a legal move.
        nodes counts visited successors, excluding the root. pv records our
        selected move followed by its worst reply, if a reply was available.
        """
        started = time.perf_counter()
        info = new_info(self.name)
        me = state.to_move
        if state.winner() is not None:
            info["time"] = time.perf_counter() - started
            return None, info

        scored = []
        for move in state.legal_moves():
            state.make(move)
            try:
                info["nodes"] += 1
                worst_reply = None
                if state.winner() is not None:
                    value = self._value(state, me)
                else:
                    replies = state.legal_moves()
                    value = inf if replies else 0.0
                    for reply in replies:
                        state.make(reply)
                        try:
                            info["nodes"] += 1
                            reply_value = self._value(state, me)
                        finally:
                            state.unmake()
                        # Include a reply even when every reply is +infinity.
                        if worst_reply is None or reply_value < value:
                            value = reply_value
                            worst_reply = reply
            finally:
                state.unmake()
            scored.append((value, self.rng.random(), move, worst_reply))

        scored.sort(key=lambda row: (row[0], row[1]), reverse=True)
        info["time"] = time.perf_counter() - started
        if not scored:
            return None, info
        value, _, best_move, worst_reply = scored[0]
        info.update(
            depth=2,
            root_moves=[(move, score) for score, _, move, _ in scored],
            pv=[best_move] + ([worst_reply] if worst_reply is not None else []),
        )
        return best_move, info
