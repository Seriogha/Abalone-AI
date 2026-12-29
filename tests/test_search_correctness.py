"""Step 1 (logic hardening): edge cases of the search that the first tests did not cover."""

import copy

from apex.ai.alphabeta import AlphaBetaAgent, EXACT, INF, WIN
from apex.core.board import BLACK, WHITE, EMPTY, N_CELLS, index_of as ix
from apex.core.game import GameState
from experiments.verify_search import small_positions


def board_with(black=(), white=()):
    b = [EMPTY] * N_CELLS
    for n in black:
        b[ix(n)] = BLACK
    for n in white:
        b[ix(n)] = WHITE
    return b


# ---------------------------------------------------------- transposition table
def test_tt_entry_of_another_depth_never_decides_a_node():
    """A stored value searched to a different depth must not replace the search
    (it would make the result differ from fixed-depth minimax)."""
    g = GameState()
    child = g.legal_moves()[0]
    g.make(child)
    truth = AlphaBetaAgent(max_depth=1, use_tt=False, use_quiescence=False)
    truth._reset(None)
    expected = truth._negamax(g, 1, -INF, INF, 1)

    agent = AlphaBetaAgent(max_depth=1, use_quiescence=False)
    agent._reset(None)
    agent.tt[g.hash] = (5, 123_456, EXACT, None)        # deeper entry, bogus value
    assert agent._negamax(g, 1, -INF, INF, 1) == expected

    agent._reset(None)
    agent.tt[g.hash] = (1, 123_456, EXACT, None)        # same depth: it is used
    assert agent._negamax(g, 1, -INF, INF, 1) == 123_456


def test_full_agent_keeps_the_value_with_repetition_history():
    """Small positions whose history already repeats the root once, so the
    threefold rule can fire inside the search (experiments/verify_search.py
    runs the same check at depth 8)."""
    plain = dict(use_tt=False, use_ordering=False, use_killers=False, use_quiescence=False,
                 use_pvs=False, use_lmr=False)
    for g in small_positions(3, seed=2):
        assert g.seen[g.hash] == 2
        a = AlphaBetaAgent(max_depth=5, **plain).choose(g)[1]["score"]
        b = AlphaBetaAgent(max_depth=5, use_quiescence=False, use_lmr=False).choose(g)[1]["score"]
        assert a == b


def test_forced_win_in_three_plies_survives_the_tt():
    # Black E6-E7 walks to E8; White's E9 is boxed in (E8, F9, D8 all black)
    # and cannot escape, so Black pushes it off on its second move (ply 3).
    g = GameState(board_with(black=["E6", "E7", "F9", "D8"], white=["E9", "I5"]),
                  lost={BLACK: 0, WHITE: 5})
    for flags in (dict(use_tt=False), dict(use_tt=True), dict(use_tt=True, use_lmr=False)):
        for depth in (3, 5):
            _, info = AlphaBetaAgent(max_depth=depth, **flags).choose(g)
            assert info["score"] == WIN - 3, (flags, depth, info["score"])


# ---------------------------------------------------------------- deadline
def test_tiny_time_limit_still_returns_a_legal_move():
    g = GameState()
    before = copy.deepcopy(vars(g))
    move, info = AlphaBetaAgent().choose(g, time_limit=1e-6)
    assert move in g.legal_moves()
    assert vars(g) == before


# ------------------------------------------------------------ ending rules
def test_no_move_limit_when_max_plies_is_none():
    g = GameState(max_plies=None)
    g.ply = 10 ** 6
    assert g.winner() is None and g.end_reason() is None


def test_end_reasons():
    assert GameState(lost={BLACK: 6, WHITE: 0}).end_reason() == "six"
    g = GameState(max_plies=0)
    assert g.end_reason() == "ply_limit"
    g = GameState()
    g.seen[g.hash] = 3
    assert g.end_reason() == "repetition"


def test_pvs_keeps_the_exact_value():
    from experiments.bench_search import sample_positions
    for g in sample_positions(5, 3):
        a = AlphaBetaAgent(max_depth=3, use_quiescence=False, use_pvs=False, use_lmr=False).choose(g)[1]
        b = AlphaBetaAgent(max_depth=3, use_quiescence=False, use_pvs=True, use_lmr=False).choose(g)[1]
        assert a["score"] == b["score"]
