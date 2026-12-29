"""Evaluation checks: zero-sum symmetry, threat pattern, breakdown, material bound."""

import random

from apex.ai.eval import (DEFAULT_WEIGHTS, POSITIONAL_BOUND, capturable,
                          evaluate, explain, features, features_reference)
from apex.core.board import BLACK, WHITE, EMPTY, N_CELLS, index_of as ix
from apex.core.game import GameState


def board_with(black=(), white=()):
    b = [EMPTY] * N_CELLS
    for n in black:
        b[ix(n)] = BLACK
    for n in white:
        b[ix(n)] = WHITE
    return b


def random_positions(n=200, seed=3):
    rng = random.Random(seed)
    out = []
    while len(out) < n:
        g = GameState(max_plies=400)
        for _ in range(rng.randint(0, 120)):
            moves = g.legal_moves()
            if g.winner() is not None or not moves:
                break
            g.make(rng.choice(moves))
        out.append(g)
    return out


def test_opening_is_balanced():
    assert evaluate(GameState(), BLACK) == 0


def test_zero_sum_symmetry():
    # negamax requires eval(s, me) == -eval(s, opponent) for every position
    for g in random_positions():
        assert evaluate(g, BLACK) == -evaluate(g, WHITE)


def test_breakdown_adds_up():
    for g in random_positions(50):
        ex = explain(g, g.to_move)
        assert ex["total"] == evaluate(g, g.to_move)
        assert sum(r["points"] for r in ex["features"].values()) == ex["total"]


def test_material_outweighs_all_positional_terms():
    assert POSITIONAL_BOUND < DEFAULT_WEIGHTS["material"]
    for g in random_positions():
        f = features(g, BLACK)
        positional = sum(DEFAULT_WEIGHTS[k] * f[k] for k in f if k not in ("material", "progress"))
        assert abs(positional) <= POSITIONAL_BOUND


# ------------------------------------------------------- threat pattern ---
def test_two_push_one_off_the_edge_is_a_threat():
    b = board_with(black=["E9"], white=["E7", "E8"])     # white 2 vs black 1 at the edge
    assert capturable(b, BLACK) == 1
    assert capturable(b, WHITE) == 0


def test_equal_numbers_are_no_threat():
    b = board_with(black=["E8", "E9"], white=["E6", "E7"])   # 2 vs 2 (pac)
    assert capturable(b, BLACK) == 0


def test_three_push_two_off_the_edge_is_a_threat():
    b = board_with(black=["E8", "E9"], white=["E5", "E6", "E7"])
    assert capturable(b, BLACK) == 1


def test_three_defenders_cannot_be_pushed():
    b = board_with(black=["E7", "E8", "E9"], white=["E4", "E5", "E6"])
    assert capturable(b, BLACK) == 0


def test_gap_means_no_threat():
    b = board_with(black=["E9"], white=["E6", "E7"])         # empty E8 between them
    assert capturable(b, BLACK) == 0


def test_threat_matches_real_capturing_moves():
    # the pattern must agree with the move generator: a threatened marble
    # exists exactly when the opponent has a move that ejects a marble
    from apex.core.moves import is_capture
    for g in random_positions(150, seed=11):
        me = g.to_move
        ejecting = any(is_capture(m) for m in g.legal_moves())
        assert (capturable(g.board, -me) > 0) == ejecting


def test_progress_rewards_trades_only_for_the_side_ahead():
    ahead = GameState(lost={BLACK: 1, WHITE: 4})            # black has pushed off 4, lost 1
    after_trade = GameState(lost={BLACK: 2, WHITE: 5})
    assert features(after_trade, BLACK)["material"] == features(ahead, BLACK)["material"]
    assert features(after_trade, BLACK)["progress"] > features(ahead, BLACK)["progress"]
    assert features(after_trade, WHITE)["progress"] < features(ahead, WHITE)["progress"]


def test_progress_never_pays_for_a_net_marble_loss():
    # a trade that does not end the game: from (mine m, theirs t) to (m+1, t+1), m, t <= 4.
    # Its largest progress gain (4-0 -> 5-1) must stay below the value of one marble.
    w = DEFAULT_WEIGHTS
    best = max((m + 1) ** 2 - m * m - ((t + 1) ** 2 - t * t) for m in range(5) for t in range(5))
    assert best == 8 and w["progress"] * best < w["material"]


def test_fast_features_equal_the_reference_version():
    for g in random_positions(400, seed=21):
        for me in (BLACK, WHITE):
            assert features(g, me) == features_reference(g, me)
