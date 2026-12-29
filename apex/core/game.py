"""Game state for Abalone (Ch3: initial state, RESULT, terminal test).

make()/unmake() change the board in place and record exactly what changed,
so the search never copies boards. The Zobrist hash (Zobrist, 1970) is
updated incrementally on every change; it identifies positions for the
transposition table and for the repetition rule.

Game-ending rules (docs/DECISIONS.md):
  * a side that has lost 6 marbles loses;
  * the same position (board + side to move) for the 3rd time -> draw;
  * a ply limit (`max_plies`) -> the side with more captures wins, else draw;
    max_plies=None means no limit (human games); experiments use 200;
  * a side with no legal move -> draw (never seen in normal play; Lemmens 2005
    notes the rules do not cover it).
"""

import random

from .board import N_CELLS, EMPTY, BLACK, WHITE, NB, BIT, standard_start
from .moves import INLINE, generate

WIN_CAPTURES = 6

_rng = random.Random(20261104)            # fixed seed: hashes are reproducible
ZOBRIST = [[_rng.getrandbits(64) for _ in range(2)] for _ in range(N_CELLS)]
ZOBRIST_SIDE = _rng.getrandbits(64)       # XORed in when White is to move


def _z(cell, color):
    return ZOBRIST[cell][0 if color == BLACK else 1]


class GameState:
    def __init__(self, board=None, to_move=BLACK, lost=None, max_plies=200):
        self.board = list(board) if board is not None else standard_start()
        self.to_move = to_move
        # lost[BLACK] = black marbles pushed off so far (same for WHITE)
        self.lost = dict(lost) if lost else {BLACK: 0, WHITE: 0}
        self.max_plies = max_plies
        self.ply = 0
        self.hash = self.compute_hash()
        # bitboards of each colour (apex/core/board.py BIT), kept in step by make/unmake
        self.bits = {BLACK: 0, WHITE: 0}
        for i, c in enumerate(self.board):
            if c != EMPTY:
                self.bits[c] |= BIT[i]
        self.history = []                 # undo records
        self.seen = {self.hash: 1}        # position -> times seen (repetition rule)

    # ------------------------------------------------------------------ hashing
    def compute_hash(self):
        h = 0
        for i, c in enumerate(self.board):
            if c != EMPTY:
                h ^= _z(i, c)
        if self.to_move == WHITE:
            h ^= ZOBRIST_SIDE
        return h

    def _set(self, cell, color, changes):
        old = self.board[cell]
        if old == color:
            return
        changes.append((cell, old))
        if old != EMPTY:
            self.hash ^= _z(cell, old)
            self.bits[old] ^= BIT[cell]
        if color != EMPTY:
            self.hash ^= _z(cell, color)
            self.bits[color] ^= BIT[cell]
        self.board[cell] = color

    # ------------------------------------------------------------------- moves
    def legal_moves(self):
        return generate(self.board, self.to_move)

    def make(self, move):
        c = self.to_move
        changes = []
        captured = False
        if move.kind == INLINE:
            if move.m and move.after == -1:
                captured = True               # last pushed opponent marble leaves the board
            elif move.m:
                self._set(move.after, -c, changes)
            self._set(move.dest, c, changes)  # front moves into dest (empty or first opponent)
            self._set(move.cells[-1], EMPTY, changes)  # tail cell empties
        else:
            for cell in move.cells:
                self._set(cell, EMPTY, changes)
            for t in move.dest:
                self._set(t, c, changes)
        if captured:
            self.lost[-c] += 1
        self.to_move = -c
        self.hash ^= ZOBRIST_SIDE
        self.ply += 1
        self.seen[self.hash] = self.seen.get(self.hash, 0) + 1
        self.history.append((move, changes, captured))

    def unmake(self):
        move, changes, captured = self.history.pop()
        self.seen[self.hash] -= 1
        if not self.seen[self.hash]:
            del self.seen[self.hash]
        self.ply -= 1
        self.hash ^= ZOBRIST_SIDE
        self.to_move = -self.to_move
        if captured:
            self.lost[-self.to_move] -= 1
        for cell, old in reversed(changes):
            cur = self.board[cell]
            if cur != EMPTY:
                self.hash ^= _z(cell, cur)
                self.bits[cur] ^= BIT[cell]
            if old != EMPTY:
                self.hash ^= _z(cell, old)
                self.bits[old] ^= BIT[cell]
            self.board[cell] = old
        return move

    # ---------------------------------------------------------------- terminal
    def winner(self):
        """BLACK / WHITE / 0 (draw) if the game is over, else None.

        The 'no legal move' case is checked by the game loop, not here,
        because generating moves at every node would be wasteful.
        """
        if self.lost[WHITE] >= WIN_CAPTURES:
            return BLACK
        if self.lost[BLACK] >= WIN_CAPTURES:
            return WHITE
        if self.seen.get(self.hash, 0) >= 3:
            return 0
        if self.max_plies is not None and self.ply >= self.max_plies:
            diff = self.lost[WHITE] - self.lost[BLACK]
            return BLACK if diff > 0 else WHITE if diff < 0 else 0
        return None

    def end_reason(self):
        """Why the game is over: 'six', 'repetition', 'ply_limit', or None if not over.

        ('no legal move' is decided by the caller, as in winner().)"""
        if max(self.lost.values()) >= WIN_CAPTURES:
            return "six"
        if self.seen.get(self.hash, 0) >= 3:
            return "repetition"
        if self.max_plies is not None and self.ply >= self.max_plies:
            return "ply_limit"
        return None

    def is_terminal(self):
        return self.winner() is not None

    def copy(self):
        g = GameState(self.board, self.to_move, self.lost, self.max_plies)
        g.ply = self.ply
        g.seen = dict(self.seen)
        return g

    def marbles(self, color):
        return [i for i in range(N_CELLS) if self.board[i] == color]
