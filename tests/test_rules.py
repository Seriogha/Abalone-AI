"""Rule tests for the Abalone engine. Run: python -m pytest -q"""

import random

from apex.core.board import (N_CELLS, NB, BLACK, WHITE, EMPTY, CENTER_DIST,
                             index_of as ix, standard_start)
from apex.core.game import GameState
from apex.core.moves import INLINE, BROADSIDE, generate


def board_with(black=(), white=()):
    b = [EMPTY] * N_CELLS
    for n in black:
        b[ix(n)] = BLACK
    for n in white:
        b[ix(n)] = WHITE
    return b


def find(moves, front, d, n):
    return [m for m in moves if m.kind == INLINE and m.cells[0] == ix(front)
            and m.d == d and len(m.cells) == n]


E = 0  # direction "east" (to higher column numbers on the same row)


# ---------------------------------------------------------------- geometry ---
def test_board_geometry():
    assert N_CELLS == 61
    assert sum(1 for x in NB[ix("E5")] if x != -1) == 6       # centre
    assert sum(1 for x in NB[ix("A1")] if x != -1) == 3       # corner
    assert sum(1 for x in NB[ix("A3")] if x != -1) == 4       # edge
    assert CENTER_DIST[ix("E5")] == 0 and CENTER_DIST[ix("I9")] == 4


def test_start_position():
    b = standard_start()
    assert b.count(BLACK) == 14 and b.count(WHITE) == 14
    assert len(generate(b, BLACK)) == 44          # exact count, same as Assignment 3
    assert len(generate(b, WHITE)) == 44          # symmetric


# ------------------------------------------------------------------- sumito ---
def test_two_push_one():
    g = GameState(board_with(black=["E3", "E4"], white=["E5"]))
    [mv] = find(g.legal_moves(), "E4", E, 2)
    assert mv.m == 1 and mv.after == ix("E6")
    g.make(mv)
    assert g.board[ix("E3")] == EMPTY
    assert g.board[ix("E4")] == BLACK and g.board[ix("E5")] == BLACK
    assert g.board[ix("E6")] == WHITE


def test_pac_equal_numbers_cannot_push():
    g = GameState(board_with(black=["E3", "E4"], white=["E5", "E6"]))
    assert find(g.legal_moves(), "E4", E, 2) == []
    g = GameState(board_with(black=["E2", "E3", "E4"], white=["E5", "E6", "E7"]))
    assert find(g.legal_moves(), "E4", E, 3) == []


def test_single_marble_never_pushes():
    g = GameState(board_with(black=["E4"], white=["E5"]))
    assert find(g.legal_moves(), "E4", E, 1) == []


def test_three_push_two_ejects():
    g = GameState(board_with(black=["E5", "E6", "E7"], white=["E8", "E9"]))
    [mv] = find(g.legal_moves(), "E7", E, 3)
    assert mv.m == 2 and mv.after == -1
    g.make(mv)
    assert g.lost[WHITE] == 1
    assert [g.board[ix(c)] for c in ("E5", "E6", "E7", "E8", "E9")] == \
           [EMPTY, BLACK, BLACK, BLACK, WHITE]
    g.unmake()
    assert g.lost[WHITE] == 0 and g.board[ix("E9")] == WHITE


def test_own_marble_behind_blocks_push():
    g = GameState(board_with(black=["E3", "E4", "E5", "E7"], white=["E6"]))
    assert find(g.legal_moves(), "E5", E, 3) == []
    assert find(g.legal_moves(), "E5", E, 2) == []


def test_four_in_a_row_moves_at_most_three():
    g = GameState(board_with(black=["E2", "E3", "E4", "E5"], white=["E6"]))
    pushes = [m for m in g.legal_moves() if m.kind == INLINE and m.d == E and m.m]
    assert sorted(len(m.cells) for m in pushes) == [2, 3]
    assert all(len(m.cells) <= 3 for m in g.legal_moves())


# ----------------------------------------------------------- other rules ---
def test_no_suicide():
    g = GameState(board_with(black=["A1"]))
    assert len(g.legal_moves()) == 3              # only the 3 on-board neighbours


def test_broadside_needs_empty_targets_and_never_pushes():
    g = GameState(board_with(black=["E4", "E5"], white=["D4"]))
    for m in g.legal_moves():
        if m.kind == BROADSIDE:
            assert m.m == 0 and all(g.board[t] == EMPTY for t in m.dest)


# ------------------------------------------------- invariants (random games) ---
def test_random_games_invariants_and_unmake():
    rng = random.Random(7)
    for _ in range(20):
        g = GameState(max_plies=300)
        start_board, start_hash = list(g.board), g.hash
        plies = 0
        while g.winner() is None:
            moves = g.legal_moves()
            if not moves:
                break
            for m in moves:                       # every generated move is legal-shaped
                if m.kind == BROADSIDE:
                    assert all(g.board[t] == EMPTY for t in m.dest)
                if m.m:
                    assert m.m < len(m.cells) <= 3
            g.make(rng.choice(moves))
            plies += 1
            assert g.hash == g.compute_hash()         # incremental hash is exact
            for c in (BLACK, WHITE):                  # marbles are conserved
                assert g.board.count(c) + g.lost[c] == 14
        for _ in range(plies):
            g.unmake()
        assert g.board == start_board and g.hash == start_hash
        assert g.lost == {BLACK: 0, WHITE: 0}


def test_threefold_repetition_is_draw():
    g = GameState(board_with(black=["E1"], white=["I9"]))
    def mv(front, d):
        return next(m for m in g.legal_moves() if m.cells == (ix(front),) and m.d == d)
    for _ in range(2):
        g.make(mv("E1", 0)); g.make(mv("I9", 3))   # both step away ...
        g.make(mv("E2", 3)); g.make(mv("I8", 0))   # ... and back
    assert g.winner() == 0
