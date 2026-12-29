"""Legal move generation for Abalone (Ch3: ACTIONS(s)).

Rules implemented (official rules, see docs/DECISIONS.md):
  * 1, 2 or 3 own marbles in a straight, contiguous line move one step.
  * In-line move: the line moves along its own axis. The cell in front must be
    empty, or hold opponent marbles that can be pushed ("sumito"):
    3v2, 3v1, 2v1 only, and the cell behind the pushed marbles must be empty
    or off the board (that marble is ejected). Equal numbers cannot push (pac),
    and an own marble behind the opponent's line blocks the push.
  * Broadside (side-step) move: 2 or 3 marbles move sideways; every target
    cell must be empty. Broadside moves never push.
  * Moving an own marble off the board (suicide) is not allowed.

A move is a small immutable tuple, so it can be hashed (transposition table,
killer moves) and compared.
"""

from collections import namedtuple

from .board import NB, OPPOSITE, AXES, EMPTY, DIR_NAMES, name

INLINE, BROADSIDE = 0, 1

# kind: INLINE or BROADSIDE
# cells: own marbles that move (in-line: front first, tail last)
# d: direction 0..5
# m: number of opponent marbles pushed (0 = no push)
# dest: in-line -> cell entered by the front marble; broadside -> tuple of target cells
# after: in-line push -> cell the last pushed opponent marble moves to (-1 = ejected); else -1
Move = namedtuple("Move", "kind cells d m dest after")


def generate(board, color):
    """All legal moves for `color` on `board` (list of Move)."""
    moves = []
    opp = -color
    for f in range(len(board)):
        if board[f] != color:
            continue
        # ---- in-line moves with f as the front marble -----------------------
        for d in range(6):
            nxt = NB[f][d]
            if nxt == -1:
                continue                      # would leave the board (suicide)
            if board[nxt] == color:
                continue                      # f is not the front in direction d
            back = OPPOSITE[d]
            cells = [f]
            cur = f
            for n in (1, 2, 3):
                if n > 1:
                    cur = NB[cur][back]
                    if cur == -1 or board[cur] != color:
                        break
                    cells.append(cur)
                if board[nxt] == EMPTY:
                    moves.append(Move(INLINE, tuple(cells), d, 0, nxt, -1))
                elif board[nxt] == opp and n > 1:
                    m, p = 0, nxt
                    while p != -1 and board[p] == opp:
                        m += 1
                        p = NB[p][d]
                    if m < n and (p == -1 or board[p] == EMPTY):
                        moves.append(Move(INLINE, tuple(cells), d, m, nxt, p))
        # ---- broadside moves with f as the start of the line -----------------
        for a in AXES:
            c2 = NB[f][a]
            if c2 == -1 or board[c2] != color:
                continue
            line = [f, c2]
            c3 = NB[c2][a]
            lines = [tuple(line)]
            if c3 != -1 and board[c3] == color:
                lines.append((f, c2, c3))
            for ln in lines:
                for d in range(6):
                    if d == a or d == OPPOSITE[a]:
                        continue              # parallel = in-line, handled above
                    targets = []
                    for c in ln:
                        t = NB[c][d]
                        if t == -1 or board[t] != EMPTY:
                            break
                        targets.append(t)
                    else:
                        moves.append(Move(BROADSIDE, ln, d, 0, tuple(targets), -1))
    return moves


def is_capture(move):
    return move.kind == INLINE and move.m > 0 and move.after == -1


def is_push(move):
    return move.kind == INLINE and move.m > 0


def to_str(move):
    """Readable notation: moving cells, direction, push info. e.g. 'C3-C5 NE x2'"""
    cells = sorted(move.cells)
    span = name(cells[0]) if len(cells) == 1 else f"{name(cells[0])}-{name(cells[-1])}"
    kind = "" if move.kind == INLINE else " side"
    push = ""
    if move.m:
        push = f" push{move.m}" + (" OUT" if move.after == -1 else "")
    return f"{span} {DIR_NAMES[move.d]}{kind}{push}"
