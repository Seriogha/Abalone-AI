"""Screens of the app. Each scene has update(dt, mouse), draw(surface) and event(e).
Mouse positions are already in canvas coordinates (1600 x 900)."""

import math
import random
from time import monotonic

import pygame

from apex.ai.agents import GreedyAgent
from apex.core.board import BLACK, WHITE, EMPTY, N_CELLS, index_of
from apex.core.game import GameState
from apex.core.moves import INLINE
from apex.ui import aa, theme
from apex.ui.board_view import BoardView, movement
from apex.ui.explain import explain
from apex.ui import explainers
from apex.ui.fx import blur, ease_out, ease_back, glass
from apex.ui.session import (Session, compact_info, move_from_list,
                             player_name, player_detail, score_text, side_name, move_label, secs)
from apex.ui.theme import W, H, TEXT, DIM, FAINT, AMBER, COBALT, DANGER, SELECT, T, font
from apex.ui.widgets import Button, Segmented, Toggle, Slider, text, text_block, rrect, wrap


class Scene:
    def __init__(self, app):
        self.app = app
        self.widgets = []
        self.t0 = monotonic()

    def age(self):
        return monotonic() - self.t0

    def update(self, dt, mouse):
        for w in self.widgets:
            w.update(mouse, dt)

    def draw(self, surf):
        for w in self.widgets:
            w.draw(surf)

    def event(self, e):
        for w in self.widgets:
            if w.event(e):
                return True
        return False

    def leave(self):
        pass


def marble_icon(surf, pos, color, r=11, view=[]):
    if not view:
        view.append(BoardView((0, 0), 30))
    spr = view[0].sprites[color]
    spr = pygame.transform.smoothscale(spr, (2 * r + 6, 2 * r + 6))
    surf.blit(spr, spr.get_rect(center=pos))


def title_block(surf, x, y, size=64, alpha=255):
    text(surf, T("title"), (x, y), TEXT, font(size, "display", True), alpha=alpha)
    text(surf, T("subtitle"), (x + 4, y + size + 8), DIM, font(20), alpha=alpha)


# ======================================================================== intro
class Intro(Scene):
    DUR = 3.4

    def __init__(self, app):
        super().__init__(app)
        self.view = BoardView((W // 2, H // 2 + 30), 62)
        self.board = GameState().board
        rng = random.Random(7)
        self.marbles = [(i, c, rng.uniform(0, 2 * math.pi), rng.uniform(0.0, 0.9))
                        for i, c in enumerate(self.board) if c]
        self.landed = set()

    def update(self, dt, mouse):
        a = self.age()
        for i, c, ang, delay in self.marbles:
            if i not in self.landed and a > delay + 0.75:
                self.landed.add(i)
                if len(self.landed) % 4 == 1:
                    self.app.sound.play("land")
        if a > self.DUR + 1.2:
            self.app.go(Menu(self.app))

    def draw(self, surf):
        a = self.age()
        tray_alpha = min(1.0, a / 0.6)
        empty = [EMPTY] * N_CELLS
        layer = pygame.Surface((W, H), pygame.SRCALPHA)
        self.view.draw(layer, empty, coords=False)
        layer.set_alpha(int(255 * tray_alpha))
        surf.blit(layer, (0, 0))
        for i, c, ang, delay in self.marbles:
            t = ease_back(min(1.0, max(0.0, (a - delay) / 0.75)))
            x1, y1 = self.view.xy(i)
            x0, y0 = W / 2 + 900 * math.cos(ang), H / 2 + 700 * math.sin(ang)
            if a > delay:
                self.view._marble(surf, (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t), c, 1.0, 1.0, 255)
        k = ease_out((a - 1.6) / 0.8)
        if k > 0:
            veil = pygame.Surface((W, 230), pygame.SRCALPHA)
            veil.fill((9, 12, 26, int(150 * k)))
            surf.blit(veil, (0, H // 2 - 115 + 30))
            text(surf, T("title"), (W // 2, H // 2 - 20 + 30 * (1 - k)), TEXT, font(86, "display", True), "center",
                 int(255 * k))
            text(surf, T("subtitle"), (W // 2, H // 2 + 50), DIM, font(22), "center", int(255 * k))
        if a > 2.4:
            text(surf, T("continue"), (W // 2, H - 60), FAINT, font(16), "center",
                 int(160 + 80 * math.sin(a * 3)))

    def event(self, e):
        if e.type in (pygame.MOUSEBUTTONDOWN, pygame.KEYDOWN):
            self.app.go(Menu(self.app))
            return True
        return False


# ======================================================================== menu
class Menu(Scene):
    def __init__(self, app):
        super().__init__(app)
        x, y, w, h, gap = 110, 330, 380, 58, 16
        items = [("play", lambda: app.go(Setup(app, "play")), "primary"),
                 ("watch", lambda: app.go(Setup(app, "watch")), "glass"),
                 ("howto", lambda: app.go(HowTo(app)), "glass"),
                 ("settings", lambda: app.go(Settings(app, Menu)), "glass"),
                 ("quit", app.quit, "glass")]
        for k, (label, fn, style) in enumerate(items):
            self.widgets.append(Button((x, y + k * (h + gap), w, h), label, fn, style, size=21))
        self.view = BoardView((1010, 470), 46)
        self.demo = GameState(max_plies=160)
        self.agents = {BLACK: GreedyAgent(seed=3), WHITE: GreedyAgent(seed=4)}
        self.rng = random.Random(5)
        self.next_move = monotonic() + 1.0

    def update(self, dt, mouse):
        super().update(dt, mouse)
        now = monotonic()
        if now >= self.next_move and not self.view.busy():
            g = self.demo
            if g.winner() is not None or not g.legal_moves():
                self.demo = GameState(max_plies=160)
            else:
                moves = g.legal_moves()
                m = self.rng.choice(moves) if self.rng.random() < 0.25 else self.agents[g.to_move].choose(g)[0]
                self.view.animate(movement(m, g.to_move))
                g.make(m)
            self.next_move = now + 1.1

    def draw(self, surf):
        if not hasattr(self, "layer"):
            self.layer = pygame.Surface((W, H), pygame.SRCALPHA)
        layer = self.layer
        layer.fill((0, 0, 0, 0))
        self.view.draw(layer, self.demo.board, coords=False)
        layer.set_alpha(150)
        surf.blit(layer, (0, 0))
        title_block(surf, 106, 150, 74)
        super().draw(surf)
        text(surf, T("team"), (112, H - 70), FAINT, font(15))
        text(surf, T("keys"), (W - 40, H - 40), FAINT, font(14), "bottomright")


# ======================================================================== setup
class Setup(Scene):
    def __init__(self, app, mode):
        super().__init__(app)
        self.mode = mode
        self.cfg = {"colour": "black", "level": "hard", "opp": "apex",
                    "b": "apex", "b_level": "hard", "w": "and_or", "w_level": "hard"}
        g = self.cfg
        get = lambda k: (lambda: g[k])
        put = lambda k: (lambda v: g.__setitem__(k, v))
        cx, top = W // 2 - 360, 250
        self.card = pygame.Rect(cx - 40, top - 110, 800, 560)
        if mode == "play":
            self.rows = [("your_colour", Segmented((cx + 230, top - 20, 490, 46),
                          [("black", "black"), ("white", "white"), ("random", "random")], get("colour"), put("colour"))),
                         ("opponent", Segmented((cx + 230, top + 56, 490, 46),
                          [("apex", "opp_apex"), ("and_or", "opp_and_or"), ("greedy", "opp_greedy"),
                           ("random", "opp_random")], get("opp"), put("opp"), size=14)),
                         ("difficulty", Segmented((cx + 230, top + 132, 490, 46),
                          [("easy", "easy"), ("medium", "medium"), ("hard", "hard"), ("expert", "expert")],
                          get("level"), put("level"), enabled=lambda: g["opp"] == "apex"))]
        else:
            agents = [("apex", "opp_apex"), ("and_or", "opp_and_or"), ("greedy", "opp_greedy"), ("random", "opp_random")]
            levels = [("easy", "easy"), ("medium", "medium"), ("hard", "hard"), ("expert", "expert")]
            self.rows = [("black_side", Segmented((cx + 230, top - 30, 490, 44), agents, get("b"), put("b"))),
                         ("level_short", Segmented((cx + 230, top + 22, 490, 38), levels, get("b_level"), put("b_level"),
                                                   enabled=lambda: g["b"] == "apex", size=14)),
                         ("white_side", Segmented((cx + 230, top + 96, 490, 44), agents, get("w"), put("w"))),
                         ("level_short", Segmented((cx + 230, top + 148, 490, 38), levels, get("w_level"), put("w_level"),
                                                   enabled=lambda: g["w"] == "apex", size=14))]
        self.widgets = [w for _, w in self.rows]
        self.widgets.append(Button((self.card.right - 260, self.card.bottom - 86, 220, 54), "start", self.start,
                                   "primary", size=21, hotkey=pygame.K_RETURN))
        self.widgets.append(Button((self.card.x + 40, self.card.bottom - 86, 160, 54), "back",
                                   lambda: app.go(Menu(app)), hotkey=pygame.K_ESCAPE))

    def start(self):
        g = self.cfg
        reveal = theme.reveal_seconds()
        if self.mode == "play":
            colour = g["colour"] if g["colour"] != "random" else random.choice(["black", "white"])
            opp = ("apex", g["level"]) if g["opp"] == "apex" else (g["opp"], None)
            black, white = (("human", None), opp) if colour == "black" else (opp, ("human", None))
            sess = Session(black, white, dev=False, worker=self.app.worker, max_plies=None, reveal=reveal)
        else:
            side = lambda k: (g[k], g[k + "_level"]) if g[k] == "apex" else (g[k], None)
            sess = Session(side("b"), side("w"), dev=True, worker=self.app.worker, max_plies=200, reveal=reveal)
        self.app.go(Game(self.app, sess))

    def draw(self, surf):
        glass(surf, self.card, self.app.nacre.blurred, 28)
        text(surf, T("setup_play" if self.mode == "play" else "setup_watch"), (self.card.x + 40, self.card.y + 34),
             TEXT, font(34, "display", True))
        for label, w in self.rows:
            text(surf, T(label), (self.card.x + 40, w.rect.centery), DIM if w.enabled() else FAINT,
                 font(19, "display"), "midleft")
        g = self.cfg
        y = self.rows[-1][1].rect.bottom + 34
        x = self.card.x + 270
        if self.mode == "play":
            desc = T(g["level"] + "_d") if g["opp"] == "apex" else T("opp_" + g["opp"] + "_d")
            y = text_block(surf, desc, (x, y), 480, TEXT, font(18)) + 6
            text_block(surf, T("first_move"), (x, y), 480, DIM, font(16))
        else:
            for k in ("b", "w"):
                d = T(g[k + "_level"] + "_d") if g[k] == "apex" else T("opp_" + g[k] + "_d")
                y = text_block(surf, f"{T('black_side' if k == 'b' else 'white_side')}: {d}", (x, y), 480, TEXT,
                               font(16)) + 4
            text_block(surf, T("watch_note"), (x, y + 4), 480, DIM, font(15))
        super().draw(surf)


# ======================================================================== game
LETTERS = ("A", "B", "C")
LETTER_COLORS = (AMBER, COBALT, (236, 120, 170))


def decision_rows(info):
    """[(move, value, exact)] for the candidates shown: Apex's exact analysis, else the agent's own scores."""
    if info.get("analysis"):
        return [(move_from_list(a["move"]), a["value"], True) for a in info["analysis"]]
    return [(move_from_list(ml), sc, True) for ml, sc in (info.get("root") or [])[:3]]


def make_thumb(board, move, mover, reply, flip, size=(116, 104), color=AMBER):
    """A small picture of the position with the candidate move drawn on it."""
    surf = pygame.Surface(size, pygame.SRCALPHA)
    view = BoardView((size[0] / 2, size[1] / 2), 10.6, flip=flip)
    view.draw(surf, board, coords=False)
    p0, p1 = view.arrow_points(move, 0.9)
    aa.arrow(surf, (*color[:3], 255), p0, p1, 3)
    if reply is not None:
        for col, _, c1, _ in movement(reply, -mover):
            if c1 is not None and col == -mover:
                x, y = view.xy(c1)
                for j in range(8):
                    a = j * math.pi / 4
                    aa.disc(surf, (220, 224, 240, 230), (x + 6 * math.cos(a), y + 6 * math.sin(a)), 1)
    return surf


KEY_DIR = {pygame.K_d: 0, pygame.K_e: 1, pygame.K_q: 2, pygame.K_a: 3, pygame.K_z: 4, pygame.K_c: 5}
LAB = [("use_alphabeta", "lab_alphabeta"), ("use_tt", "lab_tt"), ("use_ordering", "lab_ordering"),
       ("use_quiescence", "lab_quiescence")]


class Game(Scene):
    LEFT = pygame.Rect(28, 96, 320, 776)
    RIGHT = pygame.Rect(W - 28 - 450, 96, 450, 776)

    def __init__(self, app, session):
        super().__init__(app)
        self.s = session
        self.view = BoardView(((self.LEFT.right + self.RIGHT.x) // 2, 500), 62, flip=session.flipped())
        self.view.on_landed = self.landed
        self.sound_next = "move"
        self.overlay = None          # None | "pause" | "result"
        self.result_at = None
        self.drag = None
        self.mouse = (0, 0)
        self.info_open, self.info_t0, self.info_rects = None, 0.0, []
        self.tree_ui, self.tree_for, self.thumbs = {"sel": None, "rects": []}, None, []
        L, R = self.LEFT, self.RIGHT
        bx, bw = L.x + 20, L.w - 40
        s = self.s
        play, watch = (lambda: s.has_human()), (lambda: not s.has_human())
        self.widgets = [
            Button((bx, L.bottom - 136, bw // 2 - 6, 48), "undo", self.undo, visible=play,
                   enabled=lambda: bool(s.state.history) and not self.view.busy(), hotkey=pygame.K_u),
            Button((bx + bw // 2 + 6, L.bottom - 136, bw // 2 - 6, 48),
                   lambda: T("hide_hint") if (s.hint is not None or s.hint_rid is not None) else T("hint"),
                   s.ask_hint, visible=play, size=16,
                   enabled=lambda: s.is_human_turn() and not (s.request or s.pending), hotkey=pygame.K_h),
            Button((bx, L.bottom - 136, bw // 2 - 6, 48), lambda: T("resume") if s.paused else T("pause"),
                   s.toggle_pause, visible=watch, enabled=lambda: s.result is None, hotkey=pygame.K_SPACE),
            Button((bx + bw // 2 + 6, L.bottom - 136, bw // 2 - 6, 48), "step", s.step, visible=watch,
                   enabled=lambda: s.paused and s.result is None, hotkey=pygame.K_s),
            Button((bx, L.bottom - 76, bw, 48), "menu", lambda: self.open("pause"), hotkey=pygame.K_ESCAPE),
            Segmented((R.x + 20, R.y + 20, R.w - 40, 44), [(False, "player_view"), (True, "dev_view")],
                      lambda: s.dev, self.set_dev),
        ]
        self.lab = []
        if any(k == "apex" for k, _ in s.players.values()):
            for k, (flag, _) in enumerate(LAB):
                self.lab.append(Toggle((L.right - 76, L.y + 372 + k * 36, 52, 26),
                                       (lambda f=flag: s.overrides.get(f, True)),
                                       (lambda v, f=flag: self.set_flag(f, v))))
        self.pause_buttons = self._card_buttons([("resume", self.close_overlay), ("restart", self.restart),
                                                 ("settings", lambda: app.go(Settings(app, lambda a: self))),
                                                 ("menu", self.to_menu)])
        self.result_buttons = self._card_buttons([("rematch", self.restart), ("menu", self.to_menu)], top=650)

    def _card_buttons(self, items, top=None):
        out = []
        n = len(items)
        y0 = top or (H // 2 - (n * 66) // 2 + 40)
        for k, (label, fn) in enumerate(items):
            if top:
                w = 200
                x = W // 2 - (n * w + (n - 1) * 16) // 2 + k * (w + 16)
                out.append(Button((x, y0, w, 52), label, fn, "primary" if k == n - 1 else "glass", size=19))
            else:
                out.append(Button((W // 2 - 170, y0 + k * 66, 340, 52), label, fn, "primary" if k == 0 else "glass",
                                  size=19))
        return out

    # ------------------------------------------------------------ actions
    def set_dev(self, v):
        self.s.dev = v

    def set_flag(self, flag, on):
        if on:
            self.s.overrides.pop(flag, None)
        else:
            self.s.overrides[flag] = False

    def undo(self):
        self.view.anim = None
        self.s.undo()

    def restart(self):
        old = self.s
        old.worker.cancel()
        sess = Session(old.players[BLACK], old.players[WHITE], dev=old.dev, worker=self.app.worker,
                       max_plies=old.max_plies, reveal=theme.reveal_seconds())
        self.app.go(Game(self.app, sess))

    def to_menu(self):
        self.s.worker.cancel()
        self.app.go(Menu(self.app))

    def open(self, which):
        self.overlay = which
        snap = blur(self.app.canvas.copy(), 14)
        veil = pygame.Surface((W, H), pygame.SRCALPHA)
        veil.fill((6, 8, 18, 160))
        snap.blit(veil, (0, 0))
        self.snapshot = snap
        self.auto_paused = which == "pause" and not self.s.paused and not self.s.has_human()
        if self.auto_paused:
            self.s.toggle_pause()

    def close_overlay(self):
        if getattr(self, "auto_paused", False) and self.s.paused:
            self.s.toggle_pause()
        self.overlay = None

    def landed(self, kind):
        self.app.sound.play(self.sound_next)

    def compass(self):
        s = self.s
        if not (s.is_human_turn() and not self.view.busy() and not self.drag):
            return []
        return self.view.compass(s.selected, s.selection_moves())

    # ------------------------------------------------------------ loop
    def update(self, dt, mouse):
        self.mouse = mouse
        s = self.s
        s.reveal = theme.reveal_seconds()
        s.wait_click = theme.settings["reveal_mode"] == "click"
        if self.overlay is None:
            widgets = self.widgets + (self.lab if s.dev else [])
        else:
            widgets = self.pause_buttons if self.overlay == "pause" else self.result_buttons
        for w in widgets:
            w.update(mouse, dt)
        if self.overlay == "pause":
            return
        s.update(can_move=not self.view.busy())
        while s.events:
            _, movers, snd, color = s.events.pop(0)
            if snd in ("push", "capture"):                 # your pushes and captures sound different
                snd += "_me" if color == s.my_color() else "_opp"
            self.sound_next = snd
            self.view.animate(movers)
        if s.result is not None and not self.view.busy() and self.overlay is None:
            if self.result_at is None:
                self.result_at = monotonic()
            elif monotonic() - self.result_at > 0.8:
                self.open("result")
                self.app.sound.play("win")

    def event(self, e):
        if self.overlay == "pause":
            if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
                self.close_overlay()
                return True
            return any(b.event(e) for b in self.pause_buttons)
        if self.overlay == "result":
            return any(b.event(e) for b in self.result_buttons)
        s = self.s
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and s.dev:
            for rect, key in self.info_rects:
                if rect.collidepoint(e.pos):
                    self.info_open = None if self.info_open == key else key
                    self.info_t0 = monotonic()
                    self.app.sound.play("click", ui=True)
                    return True
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and s.dev:
            for rect, key in self.tree_ui.get("mode_rects", []):
                if rect.collidepoint(e.pos):
                    self.tree_ui["mode"] = key
                    self.app.sound.play("click", ui=True)
                    return True
            for rect, k in self.tree_ui.get("rects", []):
                if rect.collidepoint(e.pos):
                    self.tree_ui["sel"] = k
                    self.app.sound.play("click", ui=True)
                    return True
        if self.info_open is not None and (e.type == pygame.MOUSEBUTTONDOWN or
                                           (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE)):
            self.info_open = None
            return True
        if s.waiting():
            board_click = (e.type == pygame.MOUSEBUTTONDOWN and e.button == 1
                           and self.LEFT.right < e.pos[0] < self.RIGHT.x)
            if board_click or (e.type == pygame.KEYDOWN and e.key in (pygame.K_SPACE, pygame.K_RETURN)):
                s.step()
                return True
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_v:
                s.dev = not s.dev
                return True
            if e.key in KEY_DIR and s.is_human_turn() and not self.view.busy():
                d = KEY_DIR[e.key] if not s.flipped() else (KEY_DIR[e.key] + 3) % 6   # keys follow the screen
                m = next((m for m in s.selection_moves() if m.d == d), None)
                if m is not None:
                    s.play(m)
                elif s.selected:
                    self.app.sound.play("invalid")
                return True
        if s.dev and any(t.event(e) for t in self.lab):
            return True
        if super().event(e):
            return True
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 3:
            s.clear()
            return True
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and s.is_human_turn() and not self.view.busy():
            m = self.view.compass_hit(e.pos, self.compass())
            if m is not None:
                s.play(m)
                return True
            cell = self.view.cell_at(e.pos)
            if cell is not None and s.state.board[cell] == s.state.to_move:
                self.drag = [cell]
            elif cell is not None and s.state.board[cell]:
                s.message = "not_yours"
                self.app.sound.play("invalid")
            else:
                s.clear()
            return True
        if e.type == pygame.MOUSEMOTION and self.drag:
            cell = self.view.cell_at(e.pos)
            if cell is not None and cell not in self.drag and s.state.board[cell] == s.state.to_move \
                    and len(self.drag) < 3:
                self.drag.append(cell)
            return True
        if e.type == pygame.MOUSEBUTTONUP and e.button == 1 and self.drag:
            cells, self.drag = self.drag, None
            res = s.select(cells[0]) if len(cells) == 1 else s.select_line(cells)
            self.app.sound.play("invalid" if res == "invalid" else "select")
            return True
        return False

    # ------------------------------------------------------------ drawing
    def decision_overlay(self):
        """On the main board: Apex's choice (A) and the candidate being compared, with letters."""
        s = self.s
        d = s.decision
        out = {"candidates": (), "chosen": None, "chips": (), "reply": None}
        if not (s.dev and d):
            return out
        info = compact_info(d["info"]) or {}
        if s.pending is not None:
            rows = decision_rows(info)
            if not rows:
                return out
            chosen = s.pending[0]
            sel = self.tree_ui.get("sel") if self.tree_for is d else None
            sel = sel if sel and sel < len(rows) else None      # A selected: only A's arrow
            chips, cands = [], []
            _, p1 = self.view.arrow_points(chosen)
            chips.append((p1, "A", AMBER))
            if sel:
                m = rows[sel][0]
                cands = [(m, LETTER_COLORS[sel])]
                _, q1 = self.view.arrow_points(m)
                chips.append((q1, LETTERS[sel], LETTER_COLORS[sel]))
            out.update(candidates=cands, chosen=chosen, chips=chips)
        elif s.state.ply == d["ply"] + 1 and s.result is None:
            pv = info.get("pv") or []
            if len(pv) > 1:
                m = move_from_list(pv[1])
                if m in s.moves:
                    out["reply"] = (m, s.state.to_move, T("reply_tag"))
        return out

    def draw(self, surf):
        if self.overlay is not None:
            surf.blit(self.snapshot, (0, 0))
            self.draw_overlay(surf)
            return
        s = self.s
        hum = s.is_human_turn() and not self.view.busy()
        comp = self.compass()
        key = tuple(s.selected) if comp else ()
        if key != getattr(self, "sel_key", None):
            self.sel_key, self.sel_time = key, monotonic()
        hover_move = self.view.compass_hit(self.mouse, comp) if comp else None
        hover_cell = None
        if hum and not self.drag:
            c = self.view.cell_at(self.mouse)
            if c is not None and s.state.board[c] == s.state.to_move:
                hover_cell = c
        danger = s.danger() if s.result is None else ()
        last_from, last_to = set(), set()
        if s.log:
            mv = movement(move_from_list(s.log[-1]["move"]), s.log[-1]["color"])
            last_to = {c1 for _, _, c1, _ in mv if c1 is not None}
            last_from = {c0 for _, c0, _, _ in mv} - last_to
        ov = self.decision_overlay()
        self.view.draw(surf, s.state.board, selected=(self.drag or s.selected) if hum else (),
                       compass=comp, hover_move=hover_move, mover=s.state.to_move,
                       candidates=ov["candidates"], chosen=ov["chosen"], chips=ov["chips"], reply=ov["reply"],
                       danger=danger, hint=s.hint if hum else None, compass_age=monotonic() - self.sel_time,
                       last_from=last_from, last_to=last_to,
                       hover_cell=hover_cell)
        cx = self.view.cx
        text(surf, s.status(), (cx, 40), TEXT, font(28, "display", True), "midtop")
        if s.waiting():
            text(surf, T("click_to_play"), (cx, 84), AMBER, font(18, "display"), "midtop")
        elif s.dev and s.pending is not None:
            text(surf, T("compared", name=player_name(s.decision["kind"])), (cx, 84), AMBER,
                 font(18, "display"), "midtop")
        elif hum and s.message:
            msg = T(s.message) if s.message in theme.STRINGS["en"] else s.message
            text(surf, msg, (cx, 84), DIM, font(18), "midtop")
        if s.dev:
            self.legend(surf, cx)
        self.left_panel(surf)
        self.right_panel(surf)
        super().draw(surf)
        if self.info_open and s.dev:
            card = pygame.Rect(0, 0, 640, 560)
            card.center = (self.view.cx, self.view.cy)
            veil = pygame.Surface((card.w + 40, card.h + 40), pygame.SRCALPHA)
            veil.fill((6, 8, 18, 150))
            surf.blit(veil, (card.x - 20, card.y - 20))
            explainers.draw_card(surf, card, self.info_open, monotonic() - self.info_t0,
                                 lambda rc: glass(surf, rc, self.app.nacre.blurred, 24, tint=60))

    def legend(self, surf, cx):
        items = [(AMBER, "legend_choice"), (COBALT, "legend_cand"), (DANGER, "legend_danger"),
                 ((210, 214, 230), "legend_reply")]
        widths = [font(15).size(T(k))[0] + 22 for _, k in items]
        x = cx - (sum(widths) + 22 * (len(items) - 1)) // 2
        y = H - 46
        for (c, k), w in zip(items, widths):
            aa.circle(surf, c, (x + 7, y + 10), 7)
            text(surf, T(k), (x + 22, y), DIM, font(15))
            x += w + 22

    def left_panel(self, surf):
        s, L = self.s, self.LEFT
        glass(surf, L, self.app.nacre.blurred, 24)
        y = L.y + 22
        for color in (BLACK, WHITE):
            kind, level = s.players[color]
            active = s.result is None and s.state.to_move == color
            card = pygame.Rect(L.x + 14, y, L.w - 28, 136)
            rrect(surf, (255, 255, 255, 34 if active else 12), card, 18)
            if active:
                rrect(surf, (*SELECT, 160), card, 18, 2)
            marble_icon(surf, (card.x + 32, card.y + 34), color, 15)
            text(surf, player_name(kind, level), (card.x + 58, card.y + 16), TEXT, font(21, "display", True))
            detail = side_name(color) + (" · " + player_detail(kind, level) if kind != "human" else "")
            text(surf, detail, (card.x + 58, card.y + 44), DIM, font(14))
            if active and s.thinking():
                bar = pygame.Rect(card.x + 58, card.y + 66, card.w - 80, 5)
                rrect(surf, (255, 255, 255, 30), bar, 3)
                el = monotonic() - getattr(s, "request_at", monotonic())
                budget = getattr(s, "request_budget", None)
                if budget:
                    rrect(surf, (*AMBER, 230), (bar.x, bar.y, max(6, int(bar.w * min(1.0, el / budget))), bar.h), 3)
                else:
                    seg = bar.w // 4
                    off = int((el * 0.9 % 1.0) * (bar.w + seg)) - seg
                    r = pygame.Rect(bar.x + max(0, off), bar.y, seg - max(0, -off), bar.h).clip(bar)
                    if r.w > 0:
                        rrect(surf, (*AMBER, 230), r, 3)
            lost = s.state.lost[color]
            text(surf, T("lost_short", n=lost), (card.x + 18, card.y + 78), DIM, font(14))
            for k in range(6):
                p = (card.x + 30 + k * 34, card.y + 112)
                rrect(surf, (0, 0, 0, 80), (p[0] - 13, p[1] - 13, 26, 26), 13)
                if k < lost:
                    marble_icon(surf, p, color, 11)
            y += 150
        if s.dev and self.lab:                     # experiment switches (developer view)
            x, w = L.x + 22, L.w - 44
            top = L.y + 316
            text_block(surf, T("dev_lab_h"), (x, top), w, SELECT, font(14, "display", True))
            self.info_rects = []
            for t, (flag, key) in zip(self.lab, LAB):
                lines = wrap(T(key), font(14), w - 100)[:2]
                y0 = t.rect.centery - 9 * len(lines)
                for k, ln in enumerate(lines):
                    text(surf, ln, (x, y0 + k * 18), TEXT, font(14))
                ic = (L.right - 100, t.rect.centery)
                hover = (self.mouse[0] - ic[0]) ** 2 + (self.mouse[1] - ic[1]) ** 2 < 144
                on = self.info_open == flag[4:]
                aa.circle(surf, SELECT if (hover or on) else (60, 70, 96), ic, 11)
                text(surf, "i", ic, (12, 16, 26) if (hover or on) else TEXT, font(14, "display", True), "center")
                self.info_rects.append((pygame.Rect(ic[0] - 13, ic[1] - 13, 26, 26), flag[4:]))
                t.draw(surf)
            y3 = text_block(surf, T("dev_lab_note"), (x, self.lab[-1].rect.bottom + 12), w, FAINT, font(12)) + 10
            d = s.decision
            if d and d["kind"] == "apex" and d["info"]:
                info = compact_info(d["info"]) or {}
                clip = pygame.Rect(L.x, y3, L.w, (L.bottom - 146) - y3)
                surf.set_clip(clip)
                text(surf, T("stats_h"), (x, y3), SELECT, font(13, "display", True))
                y3 += 19
                y3 = text_block(surf, T("dev_stats", d=info.get("depth", 0), n=info.get("nodes", 0),
                                        t=secs(info.get("time", 0.0))), (x, y3), w, DIM, font(13))
                if d.get("off"):
                    names = ", ".join(T(dict(LAB)[k]) for k in d["off"] if k in dict(LAB))
                    y3 = text_block(surf, T("dev_off", parts=names), (x, y3), w, DANGER, font(13))
                if d.get("prev_nodes"):
                    y3 = text_block(surf, T("stats_prev", n=d["prev_nodes"]), (x, y3), w, FAINT, font(13))
                surf.set_clip(None)

    def hint_card(self, surf, x, y, w):
        s = self.s
        if s.hint is None or not getattr(s, "hint_info", None):
            return y
        ex = explain(compact_info(s.hint_info), move_label(s.hint), "Apex",
                     label=lambda ml: move_label(move_from_list(ml)), kind="hint")
        lines = wrap(ex["text"], font(15), w - 28)
        h = 46 + 20 * len(lines)
        rrect(surf, (150, 110, 255, 40), (x, y, w, h), 14)
        rrect(surf, (150, 110, 255, 200), (x, y, w, h), 14, 2)
        text(surf, T("hint_title"), (x + 14, y + 10), (190, 165, 255), font(15, "display", True))
        yy = y + 34
        for line in lines:
            text(surf, line, (x + 14, yy), TEXT, font(15))
            yy += 20
        return y + h + 16

    def right_panel(self, surf):
        s, R = self.s, self.RIGHT
        glass(surf, R, self.app.nacre.blurred, 24)
        x, y, w = R.x + 24, R.y + 86, R.w - 48
        y = self.hint_card(surf, x, y, w)
        if s.dev:
            surf.set_clip(R.inflate(-8, -8))
            d = s.decision
            if d is None:
                text_block(surf, T("dev_waiting"), (x, y), w, DIM, font(16))
            else:
                if self.tree_for is not d:
                    self.tree_for, self.tree_ui = d, {"sel": None, "rects": [], "mode": self.tree_ui.get("mode", "compare")}
                    info = compact_info(d["info"]) or {}
                    replies = {k: move_from_list(a["reply"]) if a.get("reply") else None
                               for k, a in enumerate(info.get("analysis") or [])}
                    self.thumbs = [make_thumb(d["board"], m, d["color"], replies.get(k), self.s.flipped(),
                                              color=LETTER_COLORS[k])
                                   for k, (m, _, _) in enumerate(decision_rows(info)[:3])]
                draw_decision(surf, (x, y, w), d["move"], d["color"], d["kind"], d["level"], compact_info(d["info"]),
                              off=d.get("off"), prev=d.get("prev_nodes"), ui=self.tree_ui, thumbs=self.thumbs)
            surf.set_clip(None)
            for rect, key in self.tree_ui.get("tips", []):
                if rect.collidepoint(self.mouse):
                    lines = wrap(T("tip_" + key), font(14), 300)
                    box = pygame.Rect(0, 0, 324, 20 * len(lines) + 20)
                    box.topright = (rect.x - 8, rect.y - 6)
                    box.clamp_ip(pygame.Rect(0, 0, W, H))
                    rrect(surf, (16, 20, 34, 245), box, 12)
                    rrect(surf, (*SELECT, 200), box, 12, 1)
                    for i, ln in enumerate(lines):
                        text(surf, ln, (box.x + 12, box.y + 10 + 20 * i), TEXT, font(14))
                    break
            return
        text(surf, T("last_move"), (x, y), DIM, font(15, "display"))
        y += 24
        if s.log:
            y = text_block(surf, s.log[-1]["text"], (x, y), w, TEXT, font(19, "display")) + 14
        else:
            y = text_block(surf, T("no_moves_yet"), (x, y), w, DIM, font(17)) + 14
        aa.line(surf, (255, 255, 255, 40), (x, y), (x + w, y))
        y += 14
        text(surf, T("moves"), (x, y), DIM, font(15, "display"))
        y += 28
        for row in s.log[-22:][::-1]:
            marble_icon(surf, (x + 8, y + 10), row["color"], 7)
            text(surf, f"{row['ply']:>3}", (x + 24, y + 1), FAINT, font(14, "mono"))
            text(surf, move_label(move_from_list(row["move"])), (x + 64, y), TEXT, font(15))
            text(surf, player_name(row["kind"], row["level"]), (x + w, y), FAINT, font(13), "topright")
            y += 24
            if y > R.bottom - 30:
                break

    def draw_overlay(self, surf):
        if self.overlay == "pause":
            card = pygame.Rect(W // 2 - 220, H // 2 - 210, 440, 420)
            glass(surf, card, self.snapshot, 28, tint=56)
            text(surf, T("paused"), (W // 2, card.y + 36), TEXT, font(30, "display", True), "midtop")
            for b in self.pause_buttons:
                b.draw(surf)
            return
        s = self.s
        card = pygame.Rect(W // 2 - 380, 110, 760, 640)
        glass(surf, card, self.snapshot, 30, tint=56)
        title = T("draw") if s.result == 0 else T("wins", side=side_name(s.result))
        text(surf, T("game_over"), (W // 2, card.y + 28), DIM, font(18, "display"), "midtop")
        text(surf, title, (W // 2, card.y + 56), TEXT, font(46, "display", True), "midtop")
        text(surf, T(s.end_reason()), (W // 2, card.y + 116), DIM, font(18), "midtop")
        st = s.stats()
        rows = [(T("moves_played"), str(st["moves"])),
                (T("captures"), f"{side_name(BLACK)} {st['lost'][WHITE]}  ·  {side_name(WHITE)} {st['lost'][BLACK]}")]
        if st["avg_depth"] is not None:
            rows += [(T("avg_depth"), str(st["avg_depth"])), (T("avg_time"), f"{st['avg_time']} s")]
        y = card.y + 168
        for k, v in rows:
            text(surf, k, (card.x + 70, y), DIM, font(17))
            text(surf, v, (card.right - 70, y), TEXT, font(17, "display"), "topright")
            y += 32
        if st["curve"]:
            chart = pygame.Rect(card.x + 70, y + 30, card.w - 140, 170)
            text(surf, T("eval_chart"), (chart.x, chart.y - 26), DIM, font(15, "display"))
            rrect(surf, (0, 0, 0, 70), chart, 12)
            mid = chart.centery
            aa.line(surf, (120, 130, 160), (chart.x + 8, mid), (chart.right - 8, mid), 1)
            plies = max(1, max(p for p, _ in st["curve"]))
            pts = [(chart.x + 8 + (chart.w - 16) * p / plies, mid - (chart.h / 2 - 10) * v / 3000)
                   for p, v in st["curve"]]
            for a_, b_ in zip(pts, pts[1:]):
                aa.line(surf, SELECT, a_, b_, 3)
            text(surf, side_name(BLACK) + " +", (chart.right - 10, chart.y + 6), FAINT, font(13), "topright")
            text(surf, side_name(WHITE) + " +", (chart.right - 10, chart.bottom - 22), FAINT, font(13), "topright")
        for b in self.result_buttons:
            b.draw(surf)


def big_number(x):
    tr = theme.settings["language"] == "tr"
    for v, en, trw in ((1e12, "trillion", "trilyon"), (1e9, "billion", "milyar"), (1e6, "million", "milyon"),
                       (1e3, "thousand", "bin")):
        if x >= v:
            n = x / v
            num = f"{n:.0f}" if n >= 10 else f"{n:.1f}"
            return f"{num} {trw if tr else en}"
    return f"{x:.0f}"


def draw_math(surf, x, y, w, info, analysis, sel=0, ui=None):
    """The two formulas of Chapter 6 with the real numbers of A, B and C side by side."""
    depth = info.get("analysis_depth") or info.get("depth", 1)
    y = text_block(surf, T("math_intro", d=depth), (x, y), w, DIM, font(13)) + 8
    rows = analysis[:3]
    c0 = x + int(w * 0.30)
    cw = (x + w - c0) / len(rows)
    for k in range(len(rows)):
        cx = c0 + cw * (k + 0.5)
        aa.disc(surf, LETTER_COLORS[k], (cx, y + 9), 10)
        text(surf, LETTERS[k], (cx, y + 9), (14, 16, 26), font(13, "display", True), "center")
    y += 26
    zero = []
    for key in ("material", "progress", "centre", "cohesion", "wedge", "threat"):
        if not any((a.get("breakdown") or {}).get(key, {}).get("points") for a in rows):
            zero.append(T("f_" + key))
            continue
        text(surf, T("f_" + key), (x, y), TEXT, font(14))
        if ui is not None:
            ui.setdefault("tips", []).append((pygame.Rect(x, y, int(w * 0.30), 20), key))
        for k, a in enumerate(rows):
            f = (a.get("breakdown") or {}).get(key)
            cx = c0 + cw * (k + 0.5)
            if f and f["points"]:
                text(surf, f"{f['value']:+}×{f['weight']} = {f['points']:+,}", (cx, y + 1), TEXT, font(13), "midtop")
            else:
                text(surf, "0", (cx, y + 1), FAINT, font(13), "midtop")
        y += 22
    aa.line(surf, (255, 255, 255, 90), (x, y + 3), (x + w, y + 3), 1, caps=False)
    y += 9
    text(surf, "V = Σ", (x, y), DIM, font(14, "display", True))
    for k, a in enumerate(rows):
        cx = c0 + cw * (k + 0.5)
        text(surf, score_text(a["value"]), (cx, y), LETTER_COLORS[k], font(15, "display", True), "midtop")
    y += 26
    if zero:
        y = text_block(surf, T("math_zero", names=", ".join(zero)), (x, y), w, FAINT, font(12)) + 6
    y = text_block(surf, T("math_root", v=score_text(analysis[0]["value"])), (x, y), w, TEXT, font(14)) + 6
    b = max(2, info.get("n_root", 2))
    y = text_block(surf, T("math_ab", n=info.get("nodes", 0), x=big_number(b ** max(depth, 1)), b=b, d=depth),
                   (x, y), w, FAINT, font(12)) + 6
    return y


def section(surf, x, y, key, label=None):
    text(surf, label if label is not None else T(key), (x, y), SELECT, font(14, "display", True))
    return y + 22


def draw_decision(surf, box, move, color, kind, level, info, off=None, prev=None, ui=None, thumbs=()):
    """Developer view of one decision: a sentence, the candidates as lettered pictures, why not B/C, the search."""
    x, y, w = box
    if info is None:
        text_block(surf, T("dev_waiting"), (x, y), w, DIM, font(16))
        return
    name = player_name(kind, level)
    rows = decision_rows(info)
    letter = {repr(m): LETTERS[k] for k, (m, _, _) in enumerate(rows)}
    lab = lambda ml: letter.get(repr(move_from_list(ml)), move_label(move_from_list(ml)))
    text(surf, T("dec_title", name=name), (x, y), TEXT, font(21, "display", True))
    y += 30
    if info.get("n_root"):
        text(surf, T("dec_sub", n=info["n_root"] - 1), (x, y), DIM, font(14))
        y += 24
    ex = explain(info, T("dec_letter", l="A"), name, label=lab, kind=kind)
    y = text_block(surf, ex["text"], (x, y), w, TEXT, font(16)) + 12
    # lettered candidate cards
    if rows:
        if ui is not None:
            ui["rects"] = []
            if ui.get("sel") is None:
                ui["sel"] = 0
        gap = 10
        cw = (w - gap * 2) // 3
        best = rows[0][1]
        for k, (m, v, _) in enumerate(rows[:3]):
            card = pygame.Rect(x + k * (cw + gap), y, cw, 178)
            col = LETTER_COLORS[k]
            focus = ui is not None and ui.get("sel") == k
            rrect(surf, (*col, 46 if k == 0 or focus else 22), card, 14)
            rrect(surf, (255, 255, 255, 255) if focus else (*col, 210), card, 14, 2)
            aa.disc(surf, col, (card.x + 18, card.y + 18), 12)
            text(surf, LETTERS[k], (card.x + 18, card.y + 18), (14, 16, 26), font(15, "display", True), "center")
            text(surf, score_text(v), (card.right - 10, card.y + 9), TEXT, font(15, "display", True), "topright")
            if k < len(thumbs or ()):
                img = thumbs[k]
                surf.blit(img, img.get_rect(midtop=(card.centerx, card.y + 34)))
            tag = T("dec_chosen") if k == 0 else (T("dec_equal") if v == best else
                                                  (T("dec_better", gap=v - best) if v > best else T("dec_behind", gap=best - v)))
            text(surf, tag, (card.centerx, card.bottom - 34), AMBER if k == 0 else TEXT, font(13, "display", True), "midtop")
            text(surf, move_label(m), (card.centerx, card.bottom - 17), FAINT, font(11), "midtop")
            if ui is not None:
                ui["rects"].append((card.copy(), k))
        y += 178 + 8
        note = (T("dec_click") + "  " if len(rows) > 1 and kind == "apex" else "") + \
               (T("dec_reply") if kind == "apex" else "")
        if note.strip() and (ui or {}).get("mode", "compare") == "compare":
            y = text_block(surf, note, (x, y), w, FAINT, font(12)) + 10
    analysis = info.get("analysis") or []
    mode = (ui or {}).get("mode", "compare")
    if kind == "apex" and analysis and ui is not None:
        ui["mode_rects"] = []
        bx = x
        for key in ("compare", "math"):
            label = T("mode_" + key)
            wd = font(14, "display", True).size(label)[0] + 28
            r = pygame.Rect(bx, y, wd, 30)
            on = mode == key
            rrect(surf, (*SELECT, 235) if on else (255, 255, 255, 22), r, 15)
            text(surf, label, r.center, (12, 16, 26) if on else TEXT, font(14, "display", True), "center")
            ui["mode_rects"].append((r, key))
            bx += wd + 8
        y += 42
    sel = (ui or {}).get("sel") or 0
    if kind == "apex" and mode == "math" and sel < len(analysis):
        if ui is not None:
            ui["tips"] = []
        y = draw_math(surf, x, y, w, info, analysis, sel, ui)
    if ui is not None and mode == "compare":
        ui["tips"] = []
    if kind == "apex" and mode == "compare" and len(analysis) > 1:
        from apex.ui.explain import reasons
        targets = range(1, min(3, len(analysis))) if sel == 0 else [sel]
        y = section(surf, x, y, None, T("dec_whya") if sel == 0 else T("dec_whynot", l=LETTERS[sel]))
        for j in targets:
            mine, other = analysis[0], analysis[j]
            gapv = mine["value"] - other["value"]
            if gapv < 0:
                y = text_block(surf, T("dec_lmr", l=LETTERS[j], gap=-gapv), (x, y), w, AMBER, font(14)) + 8
                continue
            if sel == 0:
                aa.disc(surf, LETTER_COLORS[j], (x + 8, y + 9), 8)
                text(surf, LETTERS[j], (x + 8, y + 9), (14, 16, 26), font(12, "display", True), "center")
                text(surf, T("dec_ahead", l=LETTERS[j], gap=gapv) if gapv else T("dev_whynot_tie"),
                     (x + 24, y), TEXT, font(15, "display", True))
                y += 22
            else:
                y = text_block(surf, T("dec_ahead_of", l=LETTERS[j], gap=gapv) if gapv > 0 else T("dev_whynot_tie"),
                               (x, y), w, TEXT, font(15)) + 2
                y = text_block(surf, T("dec_diff_note", l=LETTERS[j]), (x, y), w, FAINT, font(13)) + 6
            diffs = reasons(mine, other)[2] if gapv > 0 else []
            scale = max([abs(v) for _, v in diffs] + [1])
            for k, v in diffs[:3]:
                lbl = T("f_" + k)
                text(surf, lbl, (x + (24 if sel == 0 else 0), y), TEXT, font(14))
                if ui is not None:
                    ui["tips"].append((pygame.Rect(x, y, w // 2, 20), k))
                ln = int((w * 0.30) * abs(v) / scale)
                rrect(surf, (*SELECT, 230) if v > 0 else (*DANGER, 230), (x + int(w * 0.52), y + 5, max(ln, 3), 10), 5)
                text(surf, f"{v:+,}", (x + w, y), TEXT, font(14), "topright")
                y += 20
            y += 8
        if sel == 0:
            y = text_block(surf, T("dec_diff_note", l="B / C"), (x, y), w, FAINT, font(12)) + 4
        y = text_block(surf, T("dec_scale"), (x, y), w, FAINT, font(12)) + 6

# ======================================================================== settings
class Settings(Scene):
    def __init__(self, app, back):
        super().__init__(app)
        self.back = back
        self.preview_due = None
        S = theme.settings
        get = lambda k: (lambda: S[k])

        def put(k):
            def f(v):
                S[k] = v
                theme.save_settings()
                if k == "fullscreen":
                    app.apply_window()
                if k == "volume":
                    self.preview_due = monotonic() + 0.12
                if k == "sound" and v:
                    app.sound.play("select")
            return f

        x, y0, gap = W // 2 + 30, 200, 62
        self.card = pygame.Rect(W // 2 - 420, 110, 840, 680)
        self.rows = [("language", Segmented((x, y0, 300, 44), [("en", lambda: "English"), ("tr", lambda: "Türkçe")],
                                            get("language"), put("language"))),
                     ("sound", Toggle((x, y0 + gap, 64, 34), get("sound"), put("sound"))),
                     ("volume", Slider((x, y0 + 2 * gap, 300, 34), get("volume"), put("volume"))),
                     ("ui_sounds", Toggle((x, y0 + 3 * gap, 64, 34), get("ui_sounds"), put("ui_sounds"))),
                     ("reveal", Segmented((x, y0 + 4 * gap, 330, 44),
                                          [("short", "reveal_short"), ("long", "reveal_long"), ("click", "reveal_click")],
                                          get("reveal_mode"), put("reveal_mode"))),
                     ("coordinates", Toggle((x, y0 + 6 * gap, 64, 34), get("coordinates"), put("coordinates"))),
                     ("fullscreen", Toggle((x, y0 + 7 * gap, 64, 34), get("fullscreen"), put("fullscreen")))]
        self.widgets = [w for _, w in self.rows]
        self.widgets.append(Button((self.card.x + 40, self.card.bottom - 76, 180, 50), "back", self.go_back,
                                   hotkey=pygame.K_ESCAPE))

    def go_back(self):
        self.app.go(self.back(self.app) if callable(self.back) else self.back)

    def update(self, dt, mouse):
        super().update(dt, mouse)
        if self.preview_due is not None and monotonic() >= self.preview_due:
            self.preview_due = None
            self.app.sound.play("move")          # hear the new volume

    def draw(self, surf):
        glass(surf, self.card, self.app.nacre.blurred, 28)
        text(surf, T("settings_title"), (self.card.x + 40, self.card.y + 28), TEXT, font(34, "display", True))
        for label, w in self.rows:
            text(surf, T(label), (self.card.x + 60, w.rect.centery), DIM, font(19, "display"), "midleft")
        rv = self.rows[4][1].rect
        text_block(surf, T("reveal_note"), (self.card.x + 60, rv.bottom + 10), self.card.w - 120, FAINT, font(14))
        if not self.app.sound.ok:
            text(surf, T("no_audio"), (W // 2 + 110, self.rows[1][1].rect.centery), DANGER, font(15), "midleft")
        super().draw(surf)


# ======================================================================== how to play
def _setup_board(black, white):
    b = [EMPTY] * N_CELLS
    for n in black:
        b[index_of(n)] = BLACK
    for n in white:
        b[index_of(n)] = WHITE
    return b


HOWTO_PAGES = [
    ("h1_t", "h1", (["E5", "E6", "E7", "C3", "C4", "D4"], ["E8", "E9", "G5", "G6"]), {BLACK: 1, WHITE: 5},
     [("E7", 0, 3)]),
    ("h2_t", "h2", (["C3", "C4", "C5"], ["G5", "G6", "G7"]), None,
     [("C5", 0, 3), ("G5", 3, 3), ("C4", "side", 1)]),
    ("h3_t", "h3", (["E3", "E4", "E5", "C3"], ["E6", "E7", "G6"]), None, [("E5", 0, 3)]),
    ("h4_t", "h4", (["E6", "E7", "C2"], ["E9", "G5"]), None, [("E7", 0, 2), ("G5", 3, 1), ("E8", 0, 2)]),
    ("h5_t", "h5", (["C3", "C4", "C5", "B2"], ["G5", "G6"]), None, [("C5", 0, 3), ("G5", 3, 2)]),
]


class HowTo(Scene):
    def __init__(self, app):
        super().__init__(app)
        self.page = 0
        self.view = BoardView((int(W * 0.31), 480), 56)
        self.card = pygame.Rect(int(W * 0.57), 190, 560, 520)
        self.widgets = [Button((self.card.x + 30, self.card.bottom - 80, 140, 50), "prev", self.prev,
                               enabled=lambda: self.page > 0, hotkey=pygame.K_LEFT),
                        Button((self.card.right - 170, self.card.bottom - 80, 140, 50),
                               lambda: T("done") if self.page == len(HOWTO_PAGES) - 1 else T("next"), self.next,
                               "primary", hotkey=pygame.K_RIGHT),
                        Button((40, H - 80, 140, 50), "back", lambda: app.go(Menu(app)), hotkey=pygame.K_ESCAPE)]
        self.reset()

    def reset(self):
        _, _, (bl, wh), lost, steps = HOWTO_PAGES[self.page]
        self.g = GameState(_setup_board(bl, wh), lost=lost, max_plies=None)
        self.steps = list(steps)
        self.k = 0
        self.next_at = monotonic() + 1.2

    def prev(self):
        self.page -= 1
        self.reset()

    def next(self):
        if self.page == len(HOWTO_PAGES) - 1:
            self.app.go(Menu(self.app))
        else:
            self.page += 1
            self.reset()

    def find(self, front, d, n):
        g = self.g
        for m in g.legal_moves():
            if d == "side":
                if m.kind != INLINE and index_of(front) in m.cells and len(m.cells) == 3:
                    return m
            elif m.kind == INLINE and m.cells[0] == index_of(front) and m.d == d and len(m.cells) == n:
                return m
        return None

    def update(self, dt, mouse):
        super().update(dt, mouse)
        if monotonic() < self.next_at or self.view.busy():
            return
        if self.k >= len(self.steps) or self.g.winner() is not None:
            self.reset()
            return
        front, d, n = self.steps[self.k]
        m = self.find(front, d, n)
        self.k += 1
        if m is not None:
            self.view.animate(movement(m, self.g.to_move))
            self.app.sound.play("capture" if (m.m and m.after == -1) else ("push" if m.m else "move"))
            self.g.make(m)
        self.next_at = monotonic() + 1.4

    def draw(self, surf):
        text(surf, T("howto_title"), (60, 50), TEXT, font(38, "display", True))
        from apex.ai.eval import threatened
        danger = set(threatened(self.g.board, BLACK)) | set(threatened(self.g.board, WHITE))
        self.view.draw(surf, self.g.board, danger=danger, coords=False)
        glass(surf, self.card, self.app.nacre.blurred, 28)
        t_key, b_key = HOWTO_PAGES[self.page][:2]
        text(surf, f"{self.page + 1} / {len(HOWTO_PAGES)}", (self.card.x + 34, self.card.y + 30), FAINT, font(15))
        text(surf, T(t_key), (self.card.x + 34, self.card.y + 60), TEXT, font(30, "display", True))
        text_block(surf, T(b_key), (self.card.x + 34, self.card.y + 120), self.card.w - 68, DIM, font(19))
        lost = self.g.lost
        text(surf, f"{T('black')}: {T('lost_short', n=lost[BLACK])}   ·   {T('white')}: {T('lost_short', n=lost[WHITE])}",
             (self.card.x + 34, self.card.bottom - 130), FAINT, font(15))
        super().draw(surf)
