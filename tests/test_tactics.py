"""Tactics suite (experiments/tactics_suite.json): positions whose answers were proven by a
material-only referee search of depth 4 with quiescence (experiments/tactics.py).
Apex at depth 4 must solve all of them; this guards every later change to the evaluation."""

import json

from apex.ai.alphabeta import AlphaBetaAgent
from apex.core.moves import to_str
from experiments.tactics import SUITE, decode


def test_apex_solves_the_tactics_suite_at_depth_4():
    failed = []
    for i, p in enumerate(json.load(open(SUITE))["positions"]):
        move, _ = AlphaBetaAgent(max_depth=4).choose(decode(p))
        if to_str(move) not in set(p["answers"]):
            failed.append((i, p["category"], to_str(move)))
    assert not failed, failed
