"""Board geometry for Abalone (Ch3: state representation).

The 61-cell hexagonal board is stored in axial coordinates (q, r) with the
implicit third cube coordinate s = -q - r. A cell is on the board when
max(|q|, |r|, |s|) <= 4. Every cell gets an integer index 0..60 so that a
board position is just a list of 61 ints, and all geometry is precomputed
once into lookup tables (no coordinate math inside the search).

Orientation (as drawn): row A (r = +4) is at the bottom, row I (r = -4) at
the top. Standard notation: row letter A..I and diagonal number 1..9, with
column = q + 5. E5 is the centre (q = 0, r = 0).
"""

RADIUS = 4
EMPTY, BLACK, WHITE = 0, 1, -1

# Six directions in axial coordinates, ordered so that d and d+3 are opposite.
DIRS = [(1, 0), (1, -1), (0, -1), (-1, 0), (-1, 1), (0, 1)]
DIR_NAMES = ["E", "NE", "NW", "W", "SW", "SE"]
OPPOSITE = [(d + 3) % 6 for d in range(6)]
AXES = (0, 1, 2)  # one representative direction per line axis (E-W, NE-SW, NW-SE)

# Cell list, ordered top row (I) to bottom row (A), left to right.
COORDS = [
    (q, r)
    for r in range(-RADIUS, RADIUS + 1)
    for q in range(max(-RADIUS, -r - RADIUS), min(RADIUS, -r + RADIUS) + 1)
]
N_CELLS = len(COORDS)  # 61
INDEX = {qr: i for i, qr in enumerate(COORDS)}


def _neighbor(i, d):
    q, r = COORDS[i]
    dq, dr = DIRS[d]
    return INDEX.get((q + dq, r + dr), -1)


# NB[i][d] = index of the neighbour of cell i in direction d, or -1 (off board).
NB = [[_neighbor(i, d) for d in range(6)] for i in range(N_CELLS)]

# Ring distance to the centre E5: 0 (centre) .. 4 (edge).
CENTER_DIST = [max(abs(q), abs(r), abs(q + r)) for q, r in COORDS]
EDGE_CELLS = frozenset(i for i in range(N_CELLS) if CENTER_DIST[i] == RADIUS)


# Bitboards (used by the fast evaluation): cell (q, r) -> bit (r + 5) * 11 + (q + 5) on an
# 11 x 11 grid with an empty border, so that a step in direction d is a constant shift
# BIT_SHIFT[d] and never wraps onto another board cell.
GRID = 11
BIT = [1 << ((r + 5) * GRID + (q + 5)) for q, r in COORDS]
BIT_SHIFT = [dq + GRID * dr for dq, dr in DIRS]          # E +1, NE -10, NW -11, W -1, SW +10, SE +11


def name(i):
    """Index -> standard notation, e.g. 0 -> 'I5', centre -> 'E5'."""
    q, r = COORDS[i]
    return "ABCDEFGHI"[RADIUS - r] + str(q + 5)


def index_of(cell_name):
    """Standard notation -> index, e.g. 'E5' -> centre index."""
    row = "ABCDEFGHI".index(cell_name[0].upper())
    col = int(cell_name[1:])
    return INDEX[(col - 5, RADIUS - row)]


def standard_start():
    """Standard starting position (as in Assignments 1-3). Black moves first.

    Black: A1-A5, B1-B6, C3-C5.  White: I5-I9, H4-H9, G5-G7.
    """
    board = [EMPTY] * N_CELLS
    black = [f"A{c}" for c in range(1, 6)] + [f"B{c}" for c in range(1, 7)] + ["C3", "C4", "C5"]
    white = [f"I{c}" for c in range(5, 10)] + [f"H{c}" for c in range(4, 10)] + ["G5", "G6", "G7"]
    for n in black:
        board[index_of(n)] = BLACK
    for n in white:
        board[index_of(n)] = WHITE
    return board


def render(board, highlight=()):
    """ASCII picture of a board (for tests, logs and debugging)."""
    sym = {EMPTY: ".", BLACK: "B", WHITE: "W"}
    lines = []
    for r in range(-RADIUS, RADIUS + 1):
        row_cells = [i for i in range(N_CELLS) if COORDS[i][1] == r]
        letter = "ABCDEFGHI"[RADIUS - r]
        cells = " ".join(
            ("*" if i in highlight else sym[board[i]]) for i in row_cells
        )
        lines.append(f"{letter} " + " " * abs(r) + cells)
    return "\n".join(lines)
