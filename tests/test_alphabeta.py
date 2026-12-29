"""Alpha-beta checks: same value as plain minimax, deadline, restoration, tactics."""

import copy
import random
import time

from apex.ai.alphabeta import AlphaBetaAgent, WIN
from apex.core.board import BLACK, WHITE, EMPTY, N_CELLS, index_of as ix
from apex.core.game import GameState
from apex.core.moves import is_capture


def positions(n, seed, max_moves=60):
    rng = random.Random(seed)
    out = []
    while len(out) < n:
        g = GameState(max_plies=400)
        for _ in range(rng.randint(4, max_moves)):
            moves = g.legal_moves()
            if g.winner() is not None or not moves:
                break
            g.make(rng.choice(moves))
        if g.winner() is None and g.legal_moves():
            out.append(g.copy())
    return out


def value(state, depth, **flags):
    agent = AlphaBetaAgent(max_depth=depth, **flags)
    _, info = agent.choose(state)
    return info["score"], info["nodes"]


PLAIN = dict(use_alphabeta=False, use_tt=False, use_ordering=False,
             use_killers=False, use_quiescence=False, use_pvs=False, use_lmr=False)


def test_alphabeta_equals_minimax():
    # Ch6.2.3: alpha-beta computes the minimax value without visiting every node.
    # Depth 1-2 on 8 positions, depth 3 on 2 (plain minimax at depth 3 is slow;
    # experiments/bench_search.py repeats the check on more positions).
    cases = [(g, d) for g in positions(8, seed=1) for d in (1, 2)]
    cases += [(g, 3) for g in positions(2, seed=1)]
    for g, d in cases:
        v_mm, n_mm = value(g, d, **PLAIN)
        v_ab, n_ab = value(g, d, **dict(PLAIN, use_alphabeta=True))
        assert v_ab == v_mm
        assert n_ab <= n_mm


def test_ordering_killers_and_tt_keep_the_value():
    cases = [(g, 2) for g in positions(6, seed=2)] + [(positions(1, seed=2)[0], 3)]
    for g, d in cases:
        v_mm, _ = value(g, d, **PLAIN)
        v_full, _ = value(g, d, use_quiescence=False, use_lmr=False)   # PVS on: still exact
        assert v_full == v_mm


def test_ordering_reduces_nodes():
    total_plain = total_ordered = 0
    for g in positions(6, seed=4):
        total_plain += value(g, 3, use_tt=False, use_ordering=False, use_killers=False,
                             use_quiescence=False, use_pvs=False, use_lmr=False)[1]
        total_ordered += value(g, 3, use_tt=False, use_quiescence=False,
                               use_pvs=False, use_lmr=False)[1]
    assert total_ordered < total_plain


def test_state_is_restored_including_timeouts():
    g = positions(1, seed=5)[0]
    before = copy.deepcopy(vars(g))
    AlphaBetaAgent(max_depth=2).choose(g)
    assert vars(g) == before
    AlphaBetaAgent().choose(g, time_limit=0.05)        # interrupted mid-search
    assert vars(g) == before


def test_deadline_is_respected():
    g = GameState()
    t0 = time.perf_counter()
    move, info = AlphaBetaAgent().choose(g, time_limit=0.5)
    elapsed = time.perf_counter() - t0
    assert move in g.legal_moves()
    assert elapsed < 0.5 + 0.25          # small overrun: checks every 512 nodes + PV/eval
    assert info["depth"] >= 1


def test_fixed_depth_mode():
    _, info = AlphaBetaAgent(max_depth=2).choose(GameState())
    assert info["depth"] == 2 and len(info["iterations"]) == 2


def board_with(black=(), white=()):
    b = [EMPTY] * N_CELLS
    for n in black:
        b[ix(n)] = BLACK
    for n in white:
        b[ix(n)] = WHITE
    return b


def test_takes_the_winning_capture():
    g = GameState(board_with(black=["E5", "E6", "E7", "A1"], white=["E8", "E9", "I5"]),
                  lost={BLACK: 0, WHITE: 5})
    move, info = AlphaBetaAgent(max_depth=2).choose(g)
    assert is_capture(move)
    assert info["score"] == WIN - 1                    # win in one ply


def test_defends_against_losing_the_sixth_marble():
    # Black has lost 5; White threatens to push E9 off (2 vs 1 at the edge).
    g = GameState(board_with(black=["E9", "A1", "A2"], white=["E7", "E8", "I5"]),
                  lost={BLACK: 5, WHITE: 0})
    safe = []
    for m in g.legal_moves():
        g.make(m)
        if not any(is_capture(r) for r in g.legal_moves()):
            safe.append(m)
        g.unmake()
    assert safe, "the test position must allow a defence"
    move, info = AlphaBetaAgent(max_depth=2).choose(g)
    assert move in safe
    assert info["score"] > -(WIN - 1000)
