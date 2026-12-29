"""One game in the UI, without any drawing (so it can be tested headless).

* A player per side: human, apex (with a level), and_or, greedy, random.
* AI moves are computed in a separate PROCESS (the frozen agent from apex/ai), so the
  window keeps animating at full speed while the agent thinks. Answers that arrive
  after an undo or a new game are ignored (request ids).
* Developer view: before an AI move is played it is "revealed" for a moment (candidates
  and choice on the board); when paused, it waits for Step.
* Every move is logged with a compact copy of the agent's decision, for the result card
  (statistics, evaluation chart).
"""

import multiprocessing
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from time import monotonic

from apex.ai.agents import GreedyAgent, RandomAgent
from apex.ai.alphabeta import AlphaBetaAgent, WIN
from apex.ai.eval import threatened
from apex.ai.search import TwoPlyAndOrAgent
from apex.core.board import BLACK, WHITE, DIR_NAMES
from apex.core.game import GameState
from apex.core.moves import Move, INLINE, to_str
from apex.ui.board_view import movement
from apex.ui.theme import T

LEVELS = {"easy": ("depth", 1), "medium": ("depth", 2), "hard": ("time", 1.0), "expert": ("time", 3.0)}
KINDS = ("human", "apex", "and_or", "greedy", "random")
FEATURES_SHOWN = ("material", "progress", "centre", "cohesion", "wedge", "threat")


# ---------------------------------------------------------------- AI (runs in a worker process)
def think(kind, level, state, seed, analyze=False, overrides=None):
    if kind == "apex":
        mode, v = LEVELS.get(level or "hard", LEVELS["hard"])
        flags = dict(overrides or {})
        agent = AlphaBetaAgent(max_depth=v, **flags) if mode == "depth" else AlphaBetaAgent(**flags)
        move, info = agent.choose(state, v if mode == "time" else 60.0)
        if analyze and move is not None:
            info["analysis"] = analyse(state, info)
        return move, info
    cls = {"and_or": TwoPlyAndOrAgent, "greedy": GreedyAgent, "random": RandomAgent}[kind]
    return cls(seed=seed).choose(state, 1.0)


def _exact(state, m, child_depth):
    """Exact value of root move m (Apex's side): search the reply at child_depth, full window, no LMR."""
    child = state.copy()
    child.make(m)
    replies = len(child.legal_moves()) if child.winner() is None else 0
    if child.winner() is not None or not replies:
        w = child.winner()
        value = 0 if not w else (WIN - 1 if w == state.to_move else -(WIN - 1))
        return {"move": m, "value": value, "breakdown": None, "reply": None, "replies": 0}
    if child_depth <= 0:
        from apex.ai.eval import explain
        ex = explain(child, state.to_move)
        return {"move": m, "value": ex["total"], "breakdown": ex["features"], "reply": None, "replies": replies}
    _, ci = AlphaBetaAgent(max_depth=child_depth, use_lmr=False).choose(child, 60.0)
    feats = (ci.get("eval_breakdown") or {}).get("features") or {}
    mine = {k: {"value": -v["value"], "weight": v["weight"], "points": -v["points"]} for k, v in feats.items()}
    pv = ci.get("pv") or []
    return {"move": m, "value": -(ci.get("score") or 0), "breakdown": mine or None,
            "reply": pv[0] if pv else None, "replies": replies}


def analyse(state, info, top=3, pool=5):
    """Developer view: Apex's choice and the two strongest alternatives, with exact values.

    Alpha-beta proves only that the other moves are "not better" (a bound), so their order
    after the first says little. Here every legal move is first scored by a short exact
    search; the best `pool` of them are then searched again at the main depth (full window,
    no late move reduction), and the two best become B and C."""
    depth = min(max(1, info.get("depth", 1)), 4)         # at most 4 moves deep: about a second at most
    info["analysis_depth"] = depth
    root = info.get("root_moves") or []
    if not root:
        return []
    chosen = root[0][0]
    others = [m for m in state.legal_moves() if m != chosen]
    quick = 0 if depth <= 2 else 1
    ranked = sorted(others, key=lambda m: -_exact(state, m, quick)["value"])[:pool]
    t0 = monotonic()
    out = [_exact(state, chosen, depth - 1)]
    deep = []
    for m in ranked:                                   # at most about a second; always at least two
        if len(deep) >= top - 1 and monotonic() - t0 > 1.0:
            break
        deep.append(_exact(state, m, depth - 1))
    deep.sort(key=lambda a: -a["value"])
    return out + deep[:top - 1]


class Worker:
    """One background worker. Processes keep the UI smooth; threads are the fallback."""

    def __init__(self, processes=True):
        self.processes = processes
        self.rid = 0
        self.jobs = {}
        self._start()

    def _start(self):
        self.ex = None
        if self.processes:
            try:
                self.ex = ProcessPoolExecutor(1, mp_context=multiprocessing.get_context("spawn"))
            except (OSError, ValueError, NotImplementedError):
                self.ex = None
        if self.ex is None:
            self.ex = ThreadPoolExecutor(1)

    def submit(self, kind, level, state, tag="move", analyze=False, overrides=None):
        self.rid += 1
        self.jobs[self.rid] = (tag, self.ex.submit(think, kind, level, state.copy(), state.ply,
                                                   analyze, overrides))
        return self.rid

    def poll(self):
        """Finished jobs: [(rid, tag, move, info, error)]."""
        out = []
        for rid in [r for r, (_, f) in self.jobs.items() if f.done()]:
            tag, fut = self.jobs.pop(rid)
            try:
                move, info = fut.result()
                out.append((rid, tag, move, info, None))
            except Exception as error:               # keep the UI alive
                out.append((rid, tag, None, None, error))
        return out

    def busy(self):
        return bool(self.jobs)

    def cancel(self):
        """Drop all running jobs (undo / new game): restart the worker if something is running."""
        if not self.jobs:
            return
        self.jobs.clear()
        old = self.ex
        old.shutdown(wait=False, cancel_futures=True)
        for p in list((getattr(old, "_processes", None) or {}).values()):
            try:
                p.terminate()
            except Exception:
                pass
        self._start()

    def close(self):
        self.cancel()
        self.ex.shutdown(wait=False, cancel_futures=True)


# ---------------------------------------------------------------- move <-> JSON
def move_to_list(m):
    return [m.kind, list(m.cells), m.d, m.m, list(m.dest) if isinstance(m.dest, tuple) else m.dest, m.after]


def move_from_list(x):
    kind, cells, d, m, dest, after = x
    return Move(kind, tuple(cells), d, m, tuple(dest) if isinstance(dest, list) else dest, after)


def compact_info(info):
    """The part of SearchInfo the UI shows, JSON-safe."""
    if not info:
        return None
    return {
        "agent": info.get("agent"), "depth": info.get("depth", 0), "score": info.get("score"),
        "time": round(info.get("time", 0.0), 3), "nodes": info.get("nodes", 0),
        "cutoffs": info.get("cutoffs", 0), "tt_hits": info.get("tt_hits", 0),
        "root": [[move_to_list(m), s] for m, s in info.get("root_moves", [])[:5]],
        "n_root": len(info.get("root_moves", [])),
        "pv": [move_to_list(m) for m in info.get("pv", [])[:4]],
        "iterations": info.get("iterations", [])[-8:],
        "breakdown": (info.get("eval_breakdown") or {}).get("features"),
        "analysis_depth": info.get("analysis_depth", info.get("depth", 1)),
        "analysis": [{"move": move_to_list(a["move"]), "value": a["value"], "breakdown": a["breakdown"],
                      "reply": move_to_list(a["reply"]) if a.get("reply") else None,
                      "replies": a.get("replies", 0)}
                     for a in info.get("analysis", [])],
    }


def score_text(score):
    if score is None:
        return "-"
    if score > WIN - 1000:
        return T("wins_in", n=WIN - score)
    if score < -(WIN - 1000):
        return T("loses_in", n=WIN + score)
    return f"{score:+d}"


def player_name(kind, level=None):
    return {"apex": "Apex", "human": T("you"), "and_or": T("opp_and_or"), "greedy": T("opp_greedy"),
            "random": T("opp_random")}[kind]


def player_detail(kind, level=None):
    if kind == "apex":
        return T(level or "hard") + " · " + T((level or "hard") + "_s")
    return {"human": "", "and_or": T("opp_and_or_s"), "greedy": T("opp_greedy_s"),
            "random": T("opp_random_s")}[kind]


def side_name(color):
    return T("black") if color == BLACK else T("white")


def move_label(move):
    """Readable move for the UI, e.g. 'E5-E7 E · pushes 2, 1 off' / 'A3-A5 NW · sideways'."""
    cells = sorted(move.cells)
    from apex.core.board import name as cell_name
    span = cell_name(cells[0]) if len(cells) == 1 else f"{cell_name(cells[0])}-{cell_name(cells[-1])}"
    d = T("dir_short").get(DIR_NAMES[move.d], DIR_NAMES[move.d])
    if move.kind != INLINE:
        return f"{span} {d} · {T('lbl_side')}"
    if move.m and move.after == -1:
        return f"{span} {d} · {T('lbl_out', m=move.m)}"
    if move.m:
        return f"{span} {d} · {T('lbl_push', m=move.m)}"
    return f"{span} {d}"


def secs(t):
    return f"{t:.2f}" if t < 1 else f"{t:.1f}"


def describe(move, color):
    d = T("dirs").get(DIR_NAMES[move.d], DIR_NAMES[move.d])
    side = side_name(color)
    if move.kind == INLINE and move.m and move.after == -1:
        return T("move_captured", side=side)
    if move.m:
        return T("move_pushed1" if move.m == 1 else "move_pushed", side=side, m=move.m, dir=d)
    return T("move_moved1" if len(move.cells) == 1 else "move_moved", side=side, n=len(move.cells), dir=d)


# ---------------------------------------------------------------- the session
class Session:
    def __init__(self, black=("human", None), white=("apex", "hard"), dev=False, worker=None,
                 max_plies=None, reveal=1.4):
        self.players = {BLACK: tuple(black), WHITE: tuple(white)}
        self.dev = dev
        self.overrides = {}            # developer view experiment: parts of Apex's search switched off
        self.wait_click = False        # developer view: hold Apex's decision until the user lets it move
        self.reveal = reveal
        self.worker = worker or Worker()
        self.max_plies = max_plies
        self.paused = False
        self.new_game()

    # ------------------------------------------------------------ setup / status
    def new_game(self):
        self.worker.cancel()
        self.state = GameState(max_plies=self.max_plies)
        self.selected = []
        self.pending = None            # (move, info) waiting to be revealed / played
        self.reveal_until = 0.0
        self.decision = None           # last AI decision for the developer view
        self.request = None            # rid of the move being computed
        self.hint_rid = None
        self.hint = None
        self.log = []
        self.events = []               # ("move", movers, sound) for the renderer
        self.message = "pick_marbles"
        self.next_ai_at = monotonic() + 0.6
        self.started = monotonic()
        self.ended_at = None
        self.saved = False
        self.refresh()

    def refresh(self):
        self.result = self.state.winner()
        self.moves = self.state.legal_moves() if self.result is None else []
        if self.result is None and not self.moves:
            self.result = 0
        if self.result is not None and self.ended_at is None:
            self.ended_at = monotonic()

    def kind(self, color=None):
        return self.players[self.state.to_move if color is None else color][0]

    def level(self, color=None):
        return self.players[self.state.to_move if color is None else color][1]

    def is_human_turn(self):
        return self.result is None and self.kind() == "human"

    def has_human(self):
        return any(k == "human" for k, _ in self.players.values())

    def thinking(self):
        return self.request is not None

    def busy(self):
        return self.request is not None or self.pending is not None

    def end_reason(self):
        r = self.state.end_reason()
        return {"six": "why_six", "repetition": "why_rep", "ply_limit": "why_limit"}.get(r, "why_nomove")

    def status(self):
        if self.result is not None:
            if self.result == 0:
                return T("draw") + " · " + T(self.end_reason())
            return T("wins", side=side_name(self.result)) + " · " + T(self.end_reason())
        if self.paused and not self.is_human_turn():
            return T("paused")
        if self.thinking():
            return T("thinking", name=player_name(self.kind(), self.level()))
        if self.is_human_turn():
            return T("your_turn")
        return T("to_move", side=side_name(self.state.to_move))

    def danger(self):
        b = self.state.board
        return set(threatened(b, BLACK)) | set(threatened(b, WHITE))

    # ------------------------------------------------------------ AI
    def update(self, now=None, can_move=True):
        """Advance AI and reveal timers. can_move=False while the board is animating."""
        now = monotonic() if now is None else now
        for rid, tag, move, info, error in self.worker.poll():
            if error is not None:
                self.paused = True
                self.message = f"AI error: {error}"
                continue
            if tag == "hint":
                if rid == self.hint_rid and move in self.moves:
                    self.hint, self.hint_rid = move, None
                    self.hint_info = info
                    self.selected = list(move.cells)          # show it with the direction buttons
                    self.message = "hint_shown"
                continue
            if rid != self.request:
                continue                                      # stale (after undo / new game)
            self.request = None
            if move is None or move not in self.moves:
                self.refresh()
                continue
            color = self.state.to_move
            prev = self.decision["info"].get("nodes") if (self.decision and self.decision["kind"] == "apex") else None
            self.decision = {"move": move, "info": info, "color": color, "kind": self.kind(), "board": list(self.state.board),
                             "level": self.level(), "ply": self.state.ply, "prev_nodes": prev,
                             "off": [k for k, v in getattr(self, "request_overrides", {}).items() if v is False]}
            self.pending = (move, info)
            self.reveal_until = now + (self.reveal if self.dev else 0.0)
        if self.pending is not None:
            if (self.paused and self.dev) or not can_move or self.waiting():
                return
            if now >= self.reveal_until:
                move, info = self.pending
                self.pending = None
                self.apply(move, info, now)
            return
        if (self.request is None and not self.paused and can_move and self.result is None
                and not self.is_human_turn() and now >= self.next_ai_at):
            self.request = self._submit()

    def _submit(self):
        apex = self.kind() == "apex"
        self.request_at = monotonic()
        mode, v = LEVELS.get(self.level() or "hard", ("depth", 1)) if apex else ("depth", 0)
        self.request_budget = v if mode == "time" else None
        self.request_overrides = dict(self.overrides) if apex else {}
        return self.worker.submit(self.kind(), self.level(), self.state, analyze=apex,
                                  overrides=self.request_overrides or None)

    def waiting(self):
        """True while a revealed decision waits for a click (developer view, 'On click')."""
        return self.pending is not None and self.dev and self.wait_click

    def step(self):
        if self.pending is not None:
            move, info = self.pending
            self.pending = None
            self.apply(move, info)
        elif self.request is None and self.result is None and not self.is_human_turn():
            self.request = self._submit()

    def toggle_pause(self):
        self.paused = not self.paused
        if not self.paused:
            self.next_ai_at = monotonic() + 0.25

    def ask_hint(self):
        """Hint button: ask Apex for a suggestion; pressing it again hides the suggestion."""
        if self.hint is not None or self.hint_rid is not None:
            self.hint = self.hint_rid = None
            self.selected = []
            self.message = "pick_marbles"
            return
        if self.is_human_turn() and not self.busy():
            self.hint = None
            self.hint_rid = self.worker.submit("apex", "medium", self.state, tag="hint", analyze=True)
            self.message = "hint_wait"

    # ------------------------------------------------------------ moves
    def apply(self, move, info=None, now=None):
        if move not in self.moves:
            raise ValueError("illegal move")
        color = self.state.to_move
        movers = movement(move, color)
        sound = "capture" if (move.m and move.after == -1) else ("push" if move.m else "move")
        self.events.append(("move", movers, sound, color))
        self.log.append({"ply": self.state.ply + 1, "color": color, "move": move_to_list(move),
                         "notation": to_str(move), "kind": self.kind(), "level": self.level(),
                         "text": describe(move, color), "info": compact_info(info)})
        self.state.make(move)
        self.selected = []
        self.hint = None
        self.hint_rid = None
        self.message = ""
        self.refresh()
        self.next_ai_at = (monotonic() if now is None else now) + 0.35

    def my_color(self):
        """Whose side the sounds and the board view take: the human, else Black."""
        humans = [c for c, (k, _) in self.players.items() if k == "human"]
        return humans[0] if len(humans) == 1 else BLACK

    def flipped(self):
        """Draw the board upside down when a human plays White alone (own marbles near the player)."""
        return self.players[WHITE][0] == "human" and self.players[BLACK][0] != "human"

    def selection_moves(self):
        sel = set(self.selected)
        return [m for m in self.moves if set(m.cells) == sel] if sel else []

    def select(self, cell):
        """Click on a cell: add/remove one of your marbles. Returns 'ok' or a message key."""
        if not self.is_human_turn() or self.busy():
            return None
        if self.state.board[cell] != self.state.to_move:
            self.message = "not_yours"
            return "invalid"
        if cell in self.selected:
            self.selected.remove(cell)
        elif len(self.selected) >= 3:
            self.message = "too_many"
            return "invalid"
        else:
            self.selected.append(cell)
        if self.selected and not self.selection_moves():
            self.message = "not_line"
            return "partial"
        self.message = "pick_dir" if self.selected else "pick_marbles"
        return "ok"

    def select_line(self, cells):
        """Drag selection: replace the selection with these cells (if they are all yours)."""
        if not self.is_human_turn() or self.busy():
            return None
        cells = [c for c in dict.fromkeys(cells) if self.state.board[c] == self.state.to_move][:3]
        self.selected = cells
        self.message = "pick_dir" if self.selection_moves() else ("not_line" if cells else "pick_marbles")
        return "ok" if self.selection_moves() else "partial"

    def play(self, move):
        if self.is_human_turn() and not self.busy() and move in self.moves:
            self.apply(move)
            return True
        return False

    def clear(self):
        self.selected = []

    def undo(self):
        """Back to the previous human turn (one ply if no human plays)."""
        if not self.state.history:
            return False
        self.worker.cancel()
        self.request = self.pending = self.hint_rid = self.hint = None
        self.state.unmake()
        self.log.pop()
        if self.has_human():
            while self.state.history and self.kind() != "human":
                self.state.unmake()
                self.log.pop()
        self.decision = None
        self.selected = []
        self.ended_at = None
        self.saved = False
        self.refresh()
        self.next_ai_at = monotonic() + 0.6
        return True

    # ------------------------------------------------------------ results
    def stats(self):
        apex_rows = [r for r in self.log if r["kind"] == "apex" and r["info"]]
        depths = [r["info"]["depth"] for r in apex_rows]
        times = [r["info"]["time"] for r in apex_rows]
        curve = []
        for r in apex_rows:
            s = r["info"]["score"]
            if s is not None:
                s = max(-3000, min(3000, s))
                curve.append((r["ply"], s if r["color"] == BLACK else -s))   # always from Black's side
        return {"moves": len(self.log), "lost": dict(self.state.lost),
                "avg_depth": round(sum(depths) / len(depths), 2) if depths else None,
                "avg_time": round(sum(times) / len(times), 2) if times else None, "curve": curve}

    def close(self):
        self.worker.close()
