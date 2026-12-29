"""Evaluation function (Ch6.3.1): a weighted linear function  eval = sum w_i * f_i.

Every feature is a DIFFERENCE "mine - opponent's", so for any position
    evaluate(state, me) == -evaluate(state, -me)          (zero-sum symmetry)
which is exactly what negamax needs (tests/test_eval.py checks it).

Ch6.3.1 asks two things of an evaluation function: it must be fast, and it
must correlate with the real chance of winning. All features below are simple
counts over the 61 cells (fast). Their correlation with winning is measured
later by the ablation experiment (E3) and by learning the weights from
self-play (E4, apex/learn/).

Features and their basis (rule = why it follows from the rules of Abalone,
lit = where it was used before; full references in docs/LITERATURE.md):

  material  marbles we pushed off - marbles we lost.
            rule: six pushed off wins; a lost marble never returns (Ch4).
            lit:  Lemmens 2005, f5/f6.
  centre    sum of (4 - ring distance to E5) over our marbles, minus theirs.
            rule: a marble can only be pushed off from the edge; a marble in
                  the centre is at least four pushes away from leaving.
            lit:  Lemmens 2005, f1 (distance to the centre E5);
                  Ozcan & Hulagu 2004 (ABLA).
  cohesion  number of friendly neighbours of each of our marbles, summed,
            minus theirs (each touching pair counts twice, as in Lemmens).
            rule: a push needs more marbles in line than the defender, and
                  equal lines block each other (pac): grouped marbles both
                  attack and defend.
            lit:  Lemmens 2005, f2; Ozcan & Hulagu 2004.
  wedge     our marbles standing between two opponent marbles on one line,
            minus theirs.
            rule: a wedged marble splits the opponent's line, and a line with
                  a foreign marble inside cannot push through it.
            lit:  Lemmens 2005, f3 ("break strong groups").
  progress  (marbles we pushed off)^2 - (marbles we lost)^2.
            rule: the game is won at six, so a 1-for-1 trade brings the side
                  that is ahead closer to winning (4-1 -> 5-2 -> 6-3). Without
                  this term a trade is neutral and a leading agent stalls
                  (Step 3 diagnosis: 83 plies without a capture at 4-1).
                  Symmetric, so the evaluation stays zero-sum.
  rim       opponent marbles on the edge ring minus ours. Candidate feature for the
            learning step (default weight 0, so it changes nothing by itself):
            rule: only a marble on the rim can be pushed off with one push.
  threat    opponent marbles we could push off with ONE move right now,
            minus our marbles they could push off with one move.
            rule: ejection only happens at the edge, by an in-line push with
                  numerical superiority (exact pattern check, see below).
            lit:  Lemmens 2005 reports his agent was weak because it noticed
                  marbles in danger at the edge too late.

Weights (starting point; learned weights replace them in E4):
  centre 3, cohesion 2, wedge 6 = Lemmens 2005, Table 2, modus 1 (his scale
  matches ours: one step to the centre = 1, one neighbour = 1).
  threat 15: our own choice, checked by ablation (E3).
  progress 100: a 1-for-1 trade when ahead by k is worth 2*100*k; before the game
  ends k is at most 4 (4-0 -> 5-1, worth 800), less than one marble, so a trade is preferred over a quiet move but a net marble is
  never given away for it.
  material 1000: a design rule, not a guess. It is larger than the largest
  possible sum of all positional terms (POSITIONAL_BOUND below, checked at
  import time), so the agent never gives up a marble for position.
  Price of that rule: the agent cannot play a deliberate sacrifice.
"""

from apex.core.board import NB, OPPOSITE, CENTER_DIST, EMPTY, EDGE_CELLS, N_CELLS, BIT, BIT_SHIFT

FEATURES = ("material", "progress", "centre", "cohesion", "wedge", "rim", "threat")

DEFAULT_WEIGHTS = {
    "material": 1000,
    "progress": 100,
    "centre": 3,
    "cohesion": 2,
    "wedge": 6,
    "rim": 0,
    "threat": 15,
}

# Largest possible absolute value of each positional feature (14 marbles a side):
#   centre   : 14 marbles closest to E5 -> 1*4 + 6*3 + 7*2 = 36
#   cohesion : at most 6 friendly neighbours per marble -> 14*6 = 84
#   wedge    : at most 3 lines (axes) per marble -> 14*3 = 42
#   rim      : at most 14 marbles
#   threat   : at most 14 marbles
FEATURE_BOUND = {"centre": 36, "cohesion": 84, "wedge": 42, "rim": 14, "threat": 14}


def positional_bound(weights):
    return sum(weights[f] * FEATURE_BOUND[f] for f in FEATURE_BOUND)


POSITIONAL_BOUND = positional_bound(DEFAULT_WEIGHTS)
assert POSITIONAL_BOUND < DEFAULT_WEIGHTS["material"], \
    "material must outweigh every possible positional swing"

# Off-board directions of each edge cell (for the threat pattern).
_EXITS = {i: [d for d in range(6) if NB[i][d] == -1] for i in EDGE_CELLS}


def capturable(board, color):
    """Number of `color` marbles the opponent could push off with one move."""
    return len(threatened(board, color))


def threatened(board, color):
    """The `color` marbles (cells) the opponent could push off with one move.

    Exact pattern for an ejecting push in direction d: a run of k (1-2)
    `color` marbles ending at an edge cell whose d-neighbour is off the board,
    directly backed (against d) by a run of at least k+1 opponent marbles
    (the pusher uses at most 3). A run of 3+ `color` marbles cannot be pushed.
    """
    opp = -color
    cells = []
    for x in EDGE_CELLS:
        if board[x] != color:
            continue
        for d in _EXITS[x]:
            back = OPPOSITE[d]
            k, p = 0, x
            while p != -1 and board[p] == color:
                k += 1
                p = NB[p][back]
            if k > 2 or p == -1 or board[p] != opp:
                continue
            m = 0
            while p != -1 and board[p] == opp and m < 3:
                m += 1
                p = NB[p][back]
            if m > k:
                cells.append(x)
                break                       # count each marble once
    return cells


def features_reference(state, me):
    """Original, straightforward version of features(); kept as the reference that
    tests/test_eval.py compares the fast version with on random positions."""
    board = state.board
    centre = cohesion = wedge = 0
    for i in range(N_CELLS):
        c = board[i]
        if c == EMPTY:
            continue
        s = 1 if c == me else -1
        centre += s * (4 - CENTER_DIST[i])
        nb = NB[i]
        for d in range(6):
            n = nb[d]
            if n != -1 and board[n] == c:
                cohesion += s
        for a in (0, 1, 2):
            p, q = nb[a], nb[a + 3]
            if p != -1 and q != -1 and board[p] == -c and board[q] == -c:
                wedge += s
    mine, theirs = state.lost[-me], state.lost[me]
    rim = sum(1 if board[i] == -me else -1 for i in EDGE_CELLS if board[i] != EMPTY)
    return {
        "material": mine - theirs,
        "progress": mine * mine - theirs * theirs,
        "centre": centre,
        "cohesion": cohesion,
        "wedge": wedge,
        "rim": rim,
        "threat": capturable(board, -me) - capturable(board, me),
    }


# ---------------------------------------------------------------- fast version
# Step 4 (speed): the same features computed on bitboards (apex/core/board.py BIT).
# A pattern such as "a marble whose east neighbour is also mine" becomes one
# shift and one AND for all 61 cells at once.

_ones = int.bit_count            # population count (Python 3.10+)


def _at(mask, s):
    """Cells whose neighbour s steps away (shift s) is in mask."""
    return mask >> s if s > 0 else mask << -s


_RING = [sum(BIT[i] for i in range(N_CELLS) if CENTER_DIST[i] == k) for k in range(5)]
_AXES = [BIT_SHIFT[d] for d in (0, 1, 2)]                       # each line axis once
_EXIT = [(sum(BIT[i] for i in range(N_CELLS) if NB[i][d] == -1), BIT_SHIFT[d]) for d in range(6)]


def _danger(own, opp):
    """Bitmask of `own` marbles the opponent could push off with one move (rule of threatened())."""
    danger = 0
    for exit_mask, s in _EXIT:
        at_exit = own & exit_mask
        if not at_exit:
            continue
        one = at_exit & _at(opp, -s)                     # opponent right behind: 2 (or 3) push 1
        if one:
            danger |= one & _at(opp, -2 * s)
        two = at_exit & _at(own, -s)                     # two of ours, then 3 opponents: 3 push 2
        if two:
            two &= _at(opp, -2 * s)
            if two:
                danger |= two & _at(opp, -3 * s) & _at(opp, -4 * s)
    return danger


def features(state, me):
    """Raw feature values from `me`'s point of view (each one mine - theirs).

    Same values as features_reference() (checked on random positions by
    tests/test_eval.py), computed on the bitboards that GameState keeps."""
    mb, ob = state.bits[me], state.bits[-me]
    centre = 0
    for k in range(4):
        centre += (4 - k) * (_ones(mb & _RING[k]) - _ones(ob & _RING[k]))
    cohesion = wedge = 0
    for s in _AXES:
        cohesion += 2 * (_ones(mb & _at(mb, s)) - _ones(ob & _at(ob, s)))
        wedge += _ones(mb & _at(ob, s) & _at(ob, -s)) - _ones(ob & _at(mb, s) & _at(mb, -s))
    mine, theirs = state.lost[-me], state.lost[me]
    return {
        "material": mine - theirs,
        "progress": mine * mine - theirs * theirs,
        "centre": centre,
        "cohesion": cohesion,
        "wedge": wedge,
        "rim": _ones(ob & _RING[4]) - _ones(mb & _RING[4]),
        "threat": _ones(_danger(ob, mb)) - _ones(_danger(mb, ob)),
    }


def evaluate(state, me, weights=DEFAULT_WEIGHTS):
    """Score of a non-terminal position for player `me` (higher = better)."""
    if not (weights["centre"] or weights["cohesion"] or weights["wedge"] or weights["threat"]
            or weights.get("rim", 0)):
        mine, theirs = state.lost[-me], state.lost[me]             # material only (referee)
        return weights["material"] * (mine - theirs) + weights.get("progress", 0) * (mine * mine - theirs * theirs)
    f = features(state, me)
    return sum(weights[k] * f[k] for k in FEATURES)


def explain(state, me, weights=DEFAULT_WEIGHTS):
    """Feature-by-feature breakdown for the developer mode and the logs."""
    f = features(state, me)
    rows = {k: {"value": f[k], "weight": weights[k], "points": weights[k] * f[k]}
            for k in FEATURES}
    return {"total": sum(r["points"] for r in rows.values()), "features": rows}
