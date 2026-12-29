"""Small glass widgets: Button, Segmented, Toggle, Slider and text helpers.

Every widget gets the mouse position (canvas coordinates) and dt each frame, eases
its hover/press state, and handles clicks in `event`. Labels are callables or
string keys, so a language change in Settings shows up immediately.
"""

import pygame

from apex.ui import aa

from apex.ui.fx import approach
from apex.ui.theme import TEXT, DIM, FAINT, T, font

SOUND = None          # set by the app: apex.ui.fx.Sound


def click_sound():
    if SOUND:
        SOUND.play("click", ui=True)


def label_of(label):
    return label() if callable(label) else T(label)


def text(surf, s, pos, color=TEXT, fnt=None, anchor="topleft", alpha=255):
    img = (fnt or font(17)).render(str(s), True, color)
    if alpha < 255:
        img.set_alpha(alpha)
    r = img.get_rect(**{anchor: pos})
    surf.blit(img, r)
    return r


def wrap(s, fnt, width):
    words, lines, line = str(s).split(), [], ""
    for w in words:
        cand = (line + " " + w).strip()
        if fnt.size(cand)[0] > width and line:
            lines.append(line)
            line = w
        else:
            line = cand
    if line:
        lines.append(line)
    return lines


def text_block(surf, s, pos, width, color=DIM, fnt=None, gap=4):
    fnt = fnt or font(16)
    x, y = pos
    for line in wrap(s, fnt, width):
        text(surf, line, (x, y), color, fnt)
        y += fnt.get_linesize() + gap - 4
    return y


def rrect(surf, color, rect, radius, width=0):
    """Rounded rect with real alpha on any surface."""
    aa.rrect(surf, color, rect, radius, width)


class Button:
    def __init__(self, rect, label, on_click, style="glass", enabled=None, size=18, hotkey=None, visible=None):
        self.visible = visible or (lambda: True)
        self.rect = pygame.Rect(rect)
        self.label, self.on_click, self.style = label, on_click, style
        self.enabled = enabled or (lambda: True)
        self.size, self.hotkey = size, hotkey
        self.hover = 0.0
        self.press = 0.0

    def update(self, mouse, dt):
        if not self.visible():
            return
        on = self.enabled() and self.rect.collidepoint(mouse)
        self.hover = approach(self.hover, 1.0 if on else 0.0, dt, 16)
        self.press = approach(self.press, 0.0, dt, 10)

    def draw(self, surf):
        if not self.visible():
            return
        en = self.enabled()
        grow = int(3 * self.hover - 4 * self.press)
        r = self.rect.inflate(grow, grow)
        h = self.hover
        if self.style == "primary":
            base = (52, 168, 160) if en else (70, 80, 100)
            col = tuple(min(255, int(c + 30 * h)) for c in base)
            rrect(surf, (*col, 235 if en else 120), r, r.h // 2)
            rrect(surf, (255, 255, 255, int(70 + 80 * h)), r, r.h // 2, 1)
            tc = TEXT if en else FAINT
        else:
            rrect(surf, (255, 255, 255, int((16 + 30 * h) if en else 8)), r, 14)
            rrect(surf, (255, 255, 255, int((55 + 90 * h) if en else 25)), r, 14, 1)
            tc = TEXT if en else FAINT
        text(surf, label_of(self.label), r.center, tc, font(self.size, "display"), "center")

    def event(self, e):
        if not self.visible():
            return False
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.rect.collidepoint(e.pos) and self.enabled():
            self.press = 1.0
            click_sound()
            self.on_click()
            return True
        if self.hotkey and e.type == pygame.KEYDOWN and e.key == self.hotkey and self.enabled():
            click_sound()
            self.on_click()
            return True
        return False


class Segmented:
    """Pill with options; the highlight slides to the chosen one."""

    def __init__(self, rect, options, get, set_, enabled=None, size=16):
        self.rect, self.options = pygame.Rect(rect), options       # [(value, label)]
        self.get, self.set, self.size = get, set_, size
        self.enabled = enabled or (lambda: True)
        self.pos = float(self._index())

    def _index(self):
        values = [v for v, _ in self.options]
        return values.index(self.get()) if self.get() in values else 0

    def _cell(self, i):
        w = self.rect.w / len(self.options)
        return pygame.Rect(int(self.rect.x + i * w), self.rect.y, int(w), self.rect.h)

    def update(self, mouse, dt):
        self.pos = approach(self.pos, self._index(), dt, 18)

    def draw(self, surf):
        en = self.enabled()
        rrect(surf, (0, 0, 0, 70), self.rect, self.rect.h // 2)
        rrect(surf, (255, 255, 255, 40), self.rect, self.rect.h // 2, 1)
        w = self.rect.w / len(self.options)
        hl = pygame.Rect(int(self.rect.x + self.pos * w) + 3, self.rect.y + 3, int(w) - 6, self.rect.h - 6)
        rrect(surf, (92, 232, 210, 200) if en else (120, 130, 150, 120), hl, hl.h // 2)
        for i, (_, lab) in enumerate(self.options):
            sel = i == self._index()
            col = (10, 20, 30) if sel and en else (TEXT if en else FAINT)
            text(surf, label_of(lab), self._cell(i).center, col, font(self.size, "display"), "center")

    def event(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.enabled() and self.rect.collidepoint(e.pos):
            for i in range(len(self.options)):
                if self._cell(i).collidepoint(e.pos):
                    if self.options[i][0] != self.get():
                        click_sound()
                        self.set(self.options[i][0])
                    return True
        return False


class Toggle:
    def __init__(self, rect, get, set_):
        self.rect, self.get, self.set = pygame.Rect(rect), get, set_
        self.pos = 1.0 if get() else 0.0

    def update(self, mouse, dt):
        self.pos = approach(self.pos, 1.0 if self.get() else 0.0, dt, 18)

    def draw(self, surf):
        r = self.rect
        on = self.pos
        track = (int(70 + (92 - 70) * on), int(80 + (232 - 80) * on), int(100 + (210 - 100) * on), 210)
        rrect(surf, track, r, r.h // 2)
        knob_x = int(r.x + r.h // 2 + on * (r.w - r.h))
        aa.circle(surf, (245, 248, 252), (knob_x, r.centery), r.h // 2 - 3)

    def event(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.rect.inflate(10, 10).collidepoint(e.pos):
            click_sound()
            self.set(not self.get())
            return True
        return False


class Slider:
    def __init__(self, rect, get, set_):
        self.rect, self.get, self.set = pygame.Rect(rect), get, set_
        self.drag = False

    def update(self, mouse, dt):
        if self.drag:
            if not pygame.mouse.get_pressed()[0]:
                self.drag = False
            else:
                self.set(min(1.0, max(0.0, (mouse[0] - self.rect.x) / self.rect.w)))

    def draw(self, surf):
        r = self.rect
        v = self.get()
        rrect(surf, (0, 0, 0, 90), (r.x, r.centery - 4, r.w, 8), 4)
        rrect(surf, (92, 232, 210, 220), (r.x, r.centery - 4, int(r.w * v), 8), 4)
        aa.circle(surf, (245, 248, 252), (int(r.x + r.w * v), r.centery), 10)

    def event(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.rect.inflate(0, 20).collidepoint(e.pos):
            self.drag = True
            self.set(min(1.0, max(0.0, (e.pos[0] - self.rect.x) / self.rect.w)))
            return True
        return False
