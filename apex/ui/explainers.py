"""Cards that show, with a looping animation and a caption that follows it, what each
switchable part of Apex's search does (opened with the (i) buttons):

  alphabeta   the Chapter 6 example tree (3 12 8 / 2 4 6 / 14 5 2): two leaves are pruned
  tt          two move orders reach the same position; the second time it is read from the table
  ordering    the same moves unsorted and sorted: sorted, the best is found first and the rest is cut
  quiescence  the search stops right after taking a marble; following the captures shows the recapture
"""

import math

import pygame

from apex.ui import aa
from apex.ui.fx import ease_in_out
from apex.ui.theme import AMBER, COBALT, DANGER, SELECT, TEXT, DIM, FAINT, T, font
from apex.ui.widgets import rrect, text, text_block

KEYS = ("alphabeta", "tt", "ordering", "quiescence")
GREY, EDGE, DARK = (34, 40, 62), (110, 120, 150), (14, 16, 26)


def node(surf, pos, label, fill, edge=(255, 255, 255), r=17, col=DARK, size=14):
    aa.circle(surf, fill, pos, r)
    aa.circle(surf, edge, pos, r, 2)
    if label != "":
        text(surf, str(label), pos, col, font(size, "display", True), "center")


def cross(surf, pos, r=9):
    aa.line(surf, DANGER, (pos[0] - r, pos[1] - r), (pos[0] + r, pos[1] + r), 3)
    aa.line(surf, DANGER, (pos[0] - r, pos[1] + r), (pos[0] + r, pos[1] - r), 3)


def star(surf, c, r, col):
    pts = [(c[0] + (r if k % 2 == 0 else r * 0.45) * math.sin(k * math.pi / 5),
            c[1] - (r if k % 2 == 0 else r * 0.45) * math.cos(k * math.pi / 5)) for k in range(10)]
    aa.polygon(surf, col, pts)


def pill(surf, center, label, fill, col=DARK, size=14, pad=(18, 10)):
    img = font(size, "display", True).render(label, True, col)
    r = img.get_rect(center=center).inflate(*pad)
    rrect(surf, fill, r, r.h // 2)
    surf.blit(img, img.get_rect(center=r.center))
    return r


def _travel(path, k):
    seg = min(int(k * (len(path) - 1)), len(path) - 2)
    f = k * (len(path) - 1) - seg
    (x0, y0), (x1, y1) = path[seg], path[seg + 1]
    return (x0 + (x1 - x0) * f, y0 + (y1 - y0) * f)


# ---------------------------------------------------------------- alpha-beta
def _alphabeta(surf, r, t):
    step = min(int((t % 9.0) / 0.85), 8)
    leaves = [3, 12, 8, 2, 4, 6, 14, 5, 2]
    root = (r.x + r.w * 0.62, r.y + 22)
    mins = [(r.x + r.w * k, r.y + 92) for k in (0.38, 0.62, 0.86)]
    lx = [(m[0] + dx, r.y + 156) for m in mins for dx in (-36, 0, 36)]
    for i, m in enumerate(mins):
        aa.line(surf, EDGE, root, m, 2)
        for j in range(3):
            aa.line(surf, EDGE, m, lx[3 * i + j], 2)
    seen = {0: 1, 1: 2, 2: 2, 3: 3, 4: 3, 5: 6, 6: 7, 7: 8, 8: 8}[step]
    for k, (pos, v) in enumerate(zip(lx, leaves)):
        if k in (4, 5) and step >= 4:
            node(surf, pos, "", (60, 30, 40), DANGER, 15)
            cross(surf, pos)
        elif k <= seen and k not in (4, 5):
            node(surf, pos, v, SELECT, r=15)
        else:
            node(surf, pos, "?", GREY, EDGE, 15, FAINT)
    vals = ["3" if step >= 2 else "", "2" if step >= 3 else "", "2" if step >= 7 else ""]
    for k, (m, v) in enumerate(zip(mins, vals)):
        if k == 1 and v and step < 9:                 # "at most 2": the sign is drawn (not every font has it)
            node(surf, m, "", COBALT, (255, 255, 255), 18)
            cx, cy = m
            aa.line(surf, DARK, (cx - 3, cy - 6), (cx - 10, cy - 2), 2)
            aa.line(surf, DARK, (cx - 10, cy - 2), (cx - 3, cy + 2), 2)
            aa.line(surf, DARK, (cx - 10, cy + 6), (cx - 3, cy + 6), 2)
            text(surf, "2", (cx + 5, cy), DARK, font(14, "display", True), "center")
        else:
            node(surf, m, v, COBALT if v else GREY, (255, 255, 255) if v else EDGE, 18)
    node(surf, root, "3" if step >= 8 else "", AMBER if step >= 8 else GREY, (255, 255, 255), 19)
    text(surf, T("ab_apex"), (r.x, root[1]), DIM, font(13, "display", True), "midleft")
    text(surf, T("ab_you"), (r.x, mins[0][1]), DIM, font(13, "display", True), "midleft")
    return T("ab_step%d" % step)


# ---------------------------------------------------------------- transposition table
def _tt(surf, r, t):
    t = t % 8.0
    start = (r.x + 50, r.centery - 6)
    top = (r.x + 165, r.centery - 58)
    bot = (r.x + 165, r.centery + 46)
    goal = (r.x + 285, r.centery - 6)
    for a, b in ((start, top), (start, bot), (top, goal), (bot, goal)):
        aa.line(surf, EDGE, a, b, 2)
    node(surf, start, "", GREY, (255, 255, 255), 14)
    pill(surf, top, T("tt_path1"), (*COBALT, 230), TEXT, 13)
    pill(surf, bot, T("tt_path2"), (*COBALT, 230), TEXT, 13)
    table = pygame.Rect(r.right - 150, r.y + 14, 140, 118)
    rrect(surf, (0, 0, 0, 95), table, 12)
    text(surf, T("tt_table"), (table.centerx, table.y + 8), DIM, font(13, "display", True), "midtop")
    if t < 1.8:
        aa.disc(surf, AMBER, _travel([start, top, goal], ease_in_out(t / 1.8)), 7)
        cap = "tt_step0"
    elif t < 2.8:
        cap = "tt_step1"
    elif t < 4.8:
        aa.disc(surf, AMBER, _travel([start, bot, goal], ease_in_out((t - 2.8) / 2.0)), 7)
        cap = "tt_step2"
    else:
        cap = "tt_step3"
    busy = 1.8 <= t < 2.8
    node(surf, goal, "P", SELECT if t >= 1.8 else GREY, (255, 255, 255), 20)
    if busy:
        for j in range(8):
            a0 = t * 7 + j * 0.62
            aa.disc(surf, (255, 255, 255, 60 + 24 * j), (goal[0] + 30 * math.cos(a0), goal[1] + 30 * math.sin(a0)), 2)
    if t >= 2.5:
        row = pygame.Rect(table.x + 12, table.y + 38, table.w - 24, 28)
        rrect(surf, (*SELECT, 210), row, 8)
        text(surf, "P = +24", row.center, DARK, font(13, "display", True), "center")
    if t >= 4.8:
        pill(surf, (goal[0], goal[1] + 48), T("anim_from_table"), (*AMBER, 240))
    return T(cap)


# ---------------------------------------------------------------- move ordering
def _ordering(surf, r, t):
    t = t % 9.0
    moves = [("anim_quiet", GREY, 1), ("anim_push", COBALT, 3), ("anim_quiet", GREY, 1),
             ("anim_capture", AMBER, 9), ("anim_killer", SELECT, 5)]
    lists = [(r.x + r.w * 0.27, "ord_unsorted", moves, 3, 0.0),
             (r.x + r.w * 0.73, "ord_sorted", sorted(moves, key=lambda m: -m[2]), 0, 4.0)]
    for cx, key, lst, best_at, t0 in lists:
        text(surf, T(key), (cx, r.y + 2), DIM, font(14, "display", True), "midtop")
        local = t - t0
        scan = int(local / 0.6) if local >= 0 else -1
        for i, (lbl, col, _) in enumerate(lst):
            box = pygame.Rect(0, 0, 176, 28)
            box.center = (cx, r.y + 40 + i * 33)
            pruned = key == "ord_sorted" and scan >= 1 and i > best_at
            checked = 0 <= i <= scan and not pruned
            rrect(surf, (*col, 225) if checked else (40, 46, 68, 200), box, 9)
            text(surf, T(lbl), box.center, DARK if checked else FAINT, font(13, "display", True), "center")
            if pruned:
                cross(surf, (box.right + 14, box.centery), 7)
            if checked and i == best_at:
                star(surf, (box.left - 15, box.centery), 8, AMBER)
        if scan >= (4 if key == "ord_unsorted" else 2):
            n = 5 if key == "ord_unsorted" else 1
            text(surf, T("ord_count", n=n), (cx, r.y + 40 + 5 * 33 - 6), TEXT, font(14, "display", True), "midtop")
    return T("ord_step0" if t < 4.0 else ("ord_step1" if t < 6.0 else "ord_step2"))


# ---------------------------------------------------------------- quiescence
def _quiescence(surf, r, t):
    t = t % 9.0
    ys = r.y + 64
    xs = [r.x + 40 + i * (r.w - 80) / 4 for i in range(5)]
    labels = ["q_now", "q_move", "q_take", "q_retake", "q_quiet"]
    limit_x = (xs[2] + xs[3]) / 2
    with_q = t >= 4.2
    reach = 2 if not with_q else min(4, 2 + int((t - 4.2) / 0.9) + 1)
    for i in range(4):
        col = EDGE if i < 2 else ((150, 110, 255) if with_q else (60, 66, 90))
        aa.line(surf, col, (xs[i], ys), (xs[i + 1], ys), 3 if i < 2 else 2)
    aa.line(surf, DANGER, (limit_x, ys - 44), (limit_x, ys + 28), 2)
    text(surf, T("anim_depth"), (limit_x, ys - 48), DANGER, font(13, "display", True), "midbottom")
    for i, x in enumerate(xs):
        on = i <= reach
        fill = (AMBER if i == 2 else (DANGER if i == 3 else SELECT)) if on else GREY
        node(surf, (x, ys), "", fill, (255, 255, 255) if on else EDGE, 14)
        text_block(surf, T(labels[i]), (x - 48, ys + 22), 96, TEXT if on else FAINT, font(12, "display"))
    score, good = None, False
    if 1.0 < t < 4.2:
        score = "+1000"
    elif t >= 6.4:
        score, good = "-1000", True
    if score:
        box = pygame.Rect(0, 0, 250, 34)
        box.midtop = (r.centerx, ys + 74)
        rrect(surf, (*(SELECT if good else DANGER), 225), box, 10)
        text(surf, T("q_score", s=score), box.center, DARK, font(14, "display", True), "center")
    return T("q_step0" if t < 1.0 else ("q_step1" if t < 4.2 else ("q_step2" if t < 6.4 else "q_step3")))


DRAW = {"alphabeta": _alphabeta, "tt": _tt, "ordering": _ordering, "quiescence": _quiescence}


def draw_card(surf, card, key, t, backdrop_glass):
    """Title, two sentences, the animation, and a caption that follows the animation."""
    backdrop_glass(card)
    x, w = card.x + 30, card.w - 60
    text(surf, T("info_" + key + "_t"), (x, card.y + 24), TEXT, font(25, "display", True))
    y = text_block(surf, T("info_" + key), (x, card.y + 64), w, DIM, font(16)) + 14
    area = pygame.Rect(card.x + 26, y, card.w - 52, card.bottom - y - 106)
    height = {"alphabeta": 180, "tt": 170, "ordering": 215, "quiescence": 160}[key]
    area = pygame.Rect(area.x, area.y + max(0, (area.h - height) // 2), area.w, min(area.h, height))
    caption = DRAW[key](surf, area, t)
    bar = pygame.Rect(card.x + 26, card.bottom - 96, card.w - 52, 62)
    rrect(surf, (0, 0, 0, 85), bar, 14)
    text_block(surf, caption, (bar.x + 16, bar.y + 10), bar.w - 32, TEXT, font(15))
    text(surf, T("close"), (card.right - 28, card.bottom - 12), FAINT, font(13), "bottomright")
