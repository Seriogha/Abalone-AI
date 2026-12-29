"""UI game logic without a display (apex/ui/session.py), using a thread worker."""

import time

from apex.core.board import BLACK, WHITE, EMPTY, N_CELLS, index_of as ix
from apex.core.game import GameState
from apex.ui import theme
from apex.ui.board_view import movement
from apex.ui.session import Session, Worker, move_from_list, move_to_list


def board_with(black=(), white=()):
    b = [EMPTY] * N_CELLS
    for n in black:
        b[ix(n)] = BLACK
    for n in white:
        b[ix(n)] = WHITE
    return b


def wait(session, cond, timeout=30):
    t0 = time.time()
    while not cond() and time.time() - t0 < timeout:
        session.update(can_move=True)
        time.sleep(0.01)
    assert cond()


def test_movement_of_a_capturing_push():
    g = GameState(board_with(black=["E5", "E6", "E7"], white=["E8", "E9"]))
    move = next(m for m in g.legal_moves() if m.m == 2)
    mv = movement(move, BLACK)
    assert (WHITE, ix("E9"), None, 0) in mv and (WHITE, ix("E8"), ix("E9"), None) in mv


def test_move_json_round_trip():
    for m in GameState().legal_moves():
        assert move_from_list(move_to_list(m)) == m


def test_human_vs_ai_plays_and_undo_returns_to_the_human():
    s = Session(("human", None), ("greedy", None), worker=Worker(processes=False))
    try:
        assert s.select(ix("C3")) == "ok" and s.selection_moves()
        assert s.play(s.selection_moves()[0])
        s.next_ai_at = 0
        wait(s, lambda: s.state.ply == 2)
        assert [r["kind"] for r in s.log] == ["human", "greedy"]
        assert s.undo() and s.state.ply == 0 and s.is_human_turn()
    finally:
        s.close()


def test_invalid_selections_are_reported():
    s = Session(("human", None), ("random", None), worker=Worker(processes=False))
    try:
        assert s.select(ix("I5")) == "invalid"                 # a white marble
        for c in ("C3", "C4", "C5"):
            s.select(ix(c))
        assert s.select(ix("B1")) == "invalid"                 # a fourth marble
        assert s.select_line([ix("A1"), ix("C5")]) == "partial"  # not a touching line
    finally:
        s.close()


def test_developer_reveal_waits_for_step_when_paused():
    s = Session(("apex", "easy"), ("human", None), dev=True, worker=Worker(processes=False))
    try:
        s.paused = True
        s.step()
        wait(s, lambda: s.pending is not None)
        assert s.state.ply == 0 and s.decision["info"]["depth"] == 1
        s.step()
        assert s.pending is None and s.state.ply == 1 and s.events
    finally:
        s.close()


def test_hint_comes_from_apex_and_is_legal():
    s = Session(("human", None), ("random", None), worker=Worker(processes=False))
    try:
        s.ask_hint()
        wait(s, lambda: s.hint is not None)
        assert s.hint in s.moves
    finally:
        s.close()


def test_finished_game_statistics():
    s = Session(("random", None), ("random", None), worker=Worker(processes=False), max_plies=6)
    try:
        s.next_ai_at = 0
        wait(s, lambda: s.result is not None)
        assert s.stats()["moves"] == 6 and len(s.log) == 6
    finally:
        s.close()


def test_on_click_mode_holds_the_decision_until_released():
    s = Session(("apex", "easy"), ("human", None), dev=True, worker=Worker(processes=False))
    try:
        s.wait_click = True
        s.next_ai_at = 0
        wait(s, lambda: s.pending is not None)
        for _ in range(5):
            s.update(now=10 ** 9)                  # long after any timer: still waiting
        assert s.waiting() and s.state.ply == 0
        s.step()
        assert s.state.ply == 1 and not s.waiting()
    finally:
        s.close()


def test_every_string_exists_in_both_languages():
    en, tr = theme.STRINGS["en"], theme.STRINGS["tr"]
    assert set(en) == set(tr)


def test_sound_effects_synthesize_without_an_audio_device():
    import numpy as np
    from apex.ui.fx import synthesize
    sounds = synthesize(44100)
    assert {"select", "move", "push", "capture", "invalid", "click", "win", "land"} <= set(sounds)
    for name, (wave, gain) in sounds.items():
        assert len(wave) > 1000 and np.all(np.isfinite(wave)) and np.max(np.abs(wave)) > 0, name


def test_experiment_switches_change_the_search():
    from apex.ui.session import think
    g = GameState()
    _, on = think("apex", "medium", g, 0, False, None)
    _, off = think("apex", "medium", g, 0, False, {"use_alphabeta": False})
    assert off["nodes"] > 5 * on["nodes"]


def test_analysis_gives_exact_values_for_the_top_moves():
    from apex.ui.session import think
    move, info = think("apex", "medium", GameState(), 0, True, None)
    a = info["analysis"]
    assert len(a) == 3 and a[0]["move"] == move and all(x["breakdown"] for x in a)


def test_board_is_flipped_for_a_human_playing_white():
    from apex.ui.board_view import BoardView
    s = Session(("apex", "easy"), ("human", None), worker=Worker(processes=False))
    try:
        assert s.flipped()
        v, f = BoardView((500, 500), 60), BoardView((500, 500), 60, flip=True)
        a1 = ix("A1")
        assert v.xy(a1)[1] > 500 and f.xy(a1)[1] < 500          # Black's home row moves to the top
    finally:
        s.close()


def test_explanations_name_the_reasons_and_the_runner_up():
    from apex.ui.explain import explain
    from apex.ui.session import think, compact_info
    theme.settings["language"] = "en"
    move, info = think("apex", "medium", GameState(), 0, True, None)
    ex = explain(compact_info(info), "M", "Apex", label=lambda ml: "X", kind="apex")
    assert ex["text"].startswith(("Apex plays M", "Several moves"))
    assert len(ex["candidates"]) == 3
    for kind in ("random", "greedy", "and_or"):
        assert explain({"nodes": 5, "root": []}, "M", "Agent", kind=kind)["text"]


def test_hint_comes_with_an_explanation():
    s = Session(("human", None), ("random", None), worker=Worker(processes=False))
    try:
        s.ask_hint()
        wait(s, lambda: s.hint is not None)
        assert s.hint_info.get("analysis")
    finally:
        s.close()


def test_the_math_view_adds_up():
    """Developer view, "The math": the feature points of each candidate sum to its value."""
    from apex.ui.session import think
    from experiments.baseline import midgame_positions
    for g in midgame_positions(2, 1):
        _, info = think("apex", "medium", g, 0, True, None)
        for a in info["analysis"]:
            if a["breakdown"]:
                assert sum(f["points"] for f in a["breakdown"].values()) == a["value"]


def test_b_and_c_are_the_strongest_alternatives():
    """B and C come from a ranking of every legal move, not from the alpha-beta bounds."""
    from apex.ui.session import think, _exact
    g = GameState()
    _, info = think("apex", "medium", g, 0, True, None)
    a = info["analysis"]
    assert len(a) == 3 and a[1]["value"] >= a[2]["value"]
    chosen = a[0]["move"]
    others = [m for m in g.legal_moves() if m != chosen]
    best_quick = max(_exact(g, m, 0)["value"] for m in others)
    assert any(_exact(g, x["move"], 0)["value"] == best_quick for x in a[1:]) or a[1]["value"] >= best_quick - 50
