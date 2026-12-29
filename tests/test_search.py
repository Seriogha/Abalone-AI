"""Search correctness and mutable-state restoration checks."""

import copy
import unittest
from math import inf

from apex.ai.agents import GreedyAgent
from apex.ai.search import TwoPlyAndOrAgent
from apex.core.board import BLACK, WHITE, N_CELLS, index_of
from apex.core.game import GameState


class SearchTests(unittest.TestCase):
    def test_opening_matches_copy_based_max_min(self):
        state = GameState()
        # Include pre-existing undo history in the restoration check.
        state.make(state.legal_moves()[0])
        before = copy.deepcopy(vars(state))
        me = state.to_move
        greedy = GreedyAgent()
        expected = {}
        nodes = 0
        for move in state.legal_moves():
            child = state.copy()
            child.make(move)
            nodes += 1
            values = []
            for reply in child.legal_moves():
                leaf = child.copy()
                leaf.make(reply)
                nodes += 1
                values.append(greedy.score(leaf, me))
            expected[move] = min(values)
        move, info = TwoPlyAndOrAgent(seed=7).choose(state)
        self.assertEqual(dict(info["root_moves"]), expected)
        self.assertEqual(expected[move], max(expected.values()))
        self.assertEqual(info["nodes"], nodes)
        self.assertEqual(info["depth"], 2)
        self.assertEqual(len(info["pv"]), 2)
        self.assertEqual(vars(state), before)

    def test_capture_win_overrides_heuristic_and_restores_state(self):
        board = [0] * N_CELLS
        for cell in ("E5", "E6", "E7"):
            board[index_of(cell)] = BLACK
        for cell in ("E8", "E9"):
            board[index_of(cell)] = WHITE
        state = GameState(board, lost={BLACK: 0, WHITE: 5})
        before = copy.deepcopy(vars(state))
        move, info = TwoPlyAndOrAgent(seed=1).choose(state)
        self.assertEqual(info["root_moves"][0][1], inf)
        self.assertEqual(len(info["pv"]), 1)
        self.assertEqual(vars(state), before)
        state.make(move)
        self.assertEqual(state.winner(), BLACK)

    def test_ply_limit_and_terminal_root(self):
        state = GameState(max_plies=1)
        _, info = TwoPlyAndOrAgent(seed=1).choose(state)
        self.assertTrue(all(score == 0 for _, score in info["root_moves"]))
        self.assertEqual(info["nodes"], 44)
        state = GameState(max_plies=0)
        self.assertIsNone(TwoPlyAndOrAgent().choose(state)[0])

    def test_repetition_and_no_moves_are_draws(self):
        agent = TwoPlyAndOrAgent()
        state = GameState()
        state.seen[state.hash] = 3
        self.assertEqual(agent._value(state, BLACK), 0)
        self.assertIsNone(agent.choose(state)[0])
        empty = GameState([0] * N_CELLS)
        self.assertEqual(agent._value(empty, BLACK), 0)
        self.assertIsNone(agent.choose(empty)[0])

    def test_exception_during_leaf_evaluation_restores_state(self):
        class BrokenAgent(TwoPlyAndOrAgent):
            def score(self, state, me):
                raise RuntimeError("evaluation failed")

        state = GameState()
        before = copy.deepcopy(vars(state))
        with self.assertRaises(RuntimeError):
            BrokenAgent().choose(state)
        self.assertEqual(vars(state), before)


if __name__ == "__main__":
    unittest.main()
