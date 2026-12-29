"""Checks for foundational board geometry and search-state invariants."""

import unittest
from apex.ai.agents import GreedyAgent
from apex.core.board import BLACK, WHITE, COORDS, CENTER_DIST, NB, INDEX
from apex.core.game import GameState


class BoardTests(unittest.TestCase):
    def test_geometry(self):
        self.assertEqual(len(set(COORDS)), 61)
        self.assertTrue(all(distance <= 4 for distance in CENTER_DIST))
        self.assertEqual(sum(n != -1 for n in NB[INDEX[(0, 0)]]), 6)
        self.assertEqual(sum(n != -1 for n in NB[INDEX[(4, 0)]]), 3)

    def test_opening(self):
        state = GameState()
        self.assertEqual(len(state.marbles(BLACK)), 14)
        self.assertEqual(len(state.marbles(WHITE)), 14)
        self.assertEqual(GreedyAgent().score(state, BLACK), 0.0)
        self.assertEqual(state.board, GameState().board)
        self.assertEqual(state.hash, state.compute_hash())

    def test_layers_and_terminal_boundary(self):
        layers = {
            tuple(GameState(lost={BLACK: b, WHITE: w}).lost[c] for c in (BLACK, WHITE))
            for b in range(6) for w in range(6)
        }
        self.assertEqual(len(layers), 36)
        self.assertFalse(GameState(lost={BLACK: 5, WHITE: 5}).is_terminal())
        terminal = GameState(lost={BLACK: 6, WHITE: 0})
        self.assertTrue(terminal.is_terminal())
        self.assertEqual(terminal.winner(), WHITE)


if __name__ == "__main__":
    unittest.main()
