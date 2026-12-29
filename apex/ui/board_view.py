"""Drawing the board: tray with a nacre rim, onyx and pearl marbles, move and capture
animations, move arrows, danger rings and the agent's expected continuation as ghost
marbles. Used by the game, menu and how-to screens, so they all look the same.
"""

import math
from time import monotonic

import numpy as np
import pygame

from apex.core.board import BLACK, WHITE, COORDS, DIRS, NB, N_CELLS, name
from apex.core.moves import INLINE
from apex.ui import aa, theme
from apex.ui.fx import ease_in_out, ease_back
from apex.ui.theme import AMBER, COBALT, DANGER, SELECT, font

SQ3 = math.sqrt(3) / 2


def movement(move, color):
    """Marbles that move: [(color, from_cell, to_cell or None, exit_dir or None)]."""
    out = []
    if move.kind == INLINE:
        for c in move.cells:
            out.append((color, c, NB[c][move.d], None))
        p = move.dest
        for _ in range(move.m):
            nxt = NB[p][move.d]
            out.append((-color, p, nxt if nxt != -1 else None, move.d if nxt == -1 else None))
            p = nxt
    else:
        for c, t in zip(move.cells, move.dest):
            out.append((color, c, t, None))
    return out


LIGHT = np.array([-0.45, -0.65, 0.62]) / np.linalg.norm([-0.45, -0.65, 0.62])   # from the top left


def _marble_sprite(color, r):
    """A glossy sphere lit from the top left: onyx (black) or pearl (white)."""
    size = 2 * r + 8
    c = size / 2 - 0.5
    yy, xx = np.mgrid[0:size, 0:size]
    dx, dy = (xx - c) / r, (yy - c) / r
    d = np.sqrt(dx ** 2 + dy ** 2)
    z = np.sqrt(np.clip(1 - d ** 2, 0, 1))
    n = np.stack([dx, dy, z], -1)
    lam = np.clip(n @ LIGHT, 0, 1)
    half = LIGHT + np.array([0, 0, 1.0])
    half /= np.linalg.norm(half)
    spec = np.clip(n @ half, 0, 1)
    fres = (1 - z) ** 2.5
    if color == BLACK:                                           # onyx: dark, sharp highlight, cool rim
        col = np.array([14, 15, 22]) + lam[..., None] * np.array([46, 50, 66])
        col = col + (spec ** 90)[..., None] * 255 * 0.95 + (spec ** 12)[..., None] * np.array([30, 34, 48])
        col = col + fres[..., None] * np.array([40, 52, 86])
        band = np.clip(1 - np.abs(dy - 0.6) / 0.22, 0, 1) * np.clip(1 - d, 0, 1) * 2.0   # faint table reflection
        col = col + band[..., None] * np.array([8, 10, 16])
    else:                                                        # pearl: warm body, soft highlight, nacre rim
        col = np.array([150, 150, 158]) + lam[..., None] * np.array([92, 90, 86])
        col = col + (1 - d)[..., None] * np.array([10, 8, 4])
        col = col + (spec ** 40)[..., None] * 255 * 0.7
        tint = np.stack([np.sin(dx * 3) * 14, np.sin(dy * 3 + 1) * 10, np.cos((dx - dy) * 2.5) * 16], -1)
        col = col + fres[..., None] * (np.array([24, 30, 40]) + tint)
    col = np.clip(col, 0, 255)
    alpha = np.clip((1 - d) * r, 0, 1) * 255
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    arr = pygame.surfarray.pixels3d(s)
    arr[...] = col.transpose(1, 0, 2).astype(np.uint8)
    del arr
    al = pygame.surfarray.pixels_alpha(s)
    al[...] = alpha.T.astype(np.uint8)
    del al
    return s


def _contact_shadow(r):
    """Soft shadow under a marble resting in its dimple (slightly toward the bottom right)."""
    size = 2 * r + 16
    c = size / 2
    yy, xx = np.mgrid[0:size, 0:size]
    d = np.sqrt((xx - c) ** 2 + (yy - c) ** 2) / (r * 1.02)
    a = np.clip(1.15 - d, 0, 1) ** 1.6 * 170
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    al = pygame.surfarray.pixels_alpha(s)
    al[...] = a.T.astype(np.uint8)
    del al
    return s


def _halo(r):
    """Red glow around a marble that can be pushed off next move."""
    size = 2 * r + 34
    c = size / 2
    yy, xx = np.mgrid[0:size, 0:size]
    d = np.sqrt((xx - c) ** 2 + (yy - c) ** 2)
    a = np.exp(-((d - (r + 3)) / 7.0) ** 2) * 200
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    s.fill((*DANGER, 0))
    al = pygame.surfarray.pixels_alpha(s)
    al[...] = a.T.astype(np.uint8)
    del al
    return s


def _dimple(hr):
    """A shallow round hollow in the tray: dark at the top-left lip, lit at the bottom-right."""
    size = 2 * hr + 6
    c = size / 2 - 0.5
    yy, xx = np.mgrid[0:size, 0:size]
    dx, dy = (xx - c) / hr, (yy - c) / hr
    d = np.sqrt(dx ** 2 + dy ** 2)
    inside = d <= 1
    nz = np.sqrt(np.clip(1 - (d * 0.75) ** 2, 0, 1))
    n = np.stack([-dx * 0.75, -dy * 0.75, nz], -1)               # concave: normals point inward
    lam = np.clip(n @ LIGHT, 0, 1)
    col = np.array([4, 5, 10]) + lam[..., None] ** 2 * np.array([16, 18, 30])
    lip = np.clip(1 - np.abs(d - 0.96) / 0.07, 0, 1) * np.clip((dx + dy) * 0.8, 0, 1)   # lit lower-right edge
    col = col + lip[..., None] * np.array([34, 38, 58])
    col = np.clip(col, 0, 255)
    alpha = np.clip((1 - d) * hr, 0, 1) * 255
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    arr = pygame.surfarray.pixels3d(s)
    arr[...] = col.transpose(1, 0, 2).astype(np.uint8)
    del arr
    al = pygame.surfarray.pixels_alpha(s)
    al[...] = (alpha * inside).T.astype(np.uint8)
    del al
    return s


class BoardView:
    def __init__(self, center, cell, flip=False):
        self.flip = -1 if flip else 1        # flip: White's side at the bottom
        self.cx, self.cy = center
        self.s = cell
        self.r = int(cell * 0.41)
        self.hole = int(cell * 0.46)
        self.sprites = {BLACK: _marble_sprite(BLACK, self.r), WHITE: _marble_sprite(WHITE, self.r)}
        self.shadow = _contact_shadow(self.r)
        self.halo = _halo(self.r)
        self.trays = {}
        self.anim = None
        self.on_landed = None             # callback(kind) when an animation ends: "move" | "capture"
        self._layers = {}

    def _layer(self, size, k):
        key = (size, k)
        if key not in self._layers:
            self._layers[key] = pygame.Surface(size, pygame.SRCALPHA)
        layer = self._layers[key]
        layer.fill((0, 0, 0, 0))
        return layer

    # ------------------------------------------------------------ geometry
    def xy(self, i):
        q, r = COORDS[i]
        f = self.flip
        return (self.cx + f * self.s * (q + r / 2), self.cy + f * self.s * SQ3 * r)

    def dxy(self, d):
        dq, dr = DIRS[d]
        f = self.flip
        return (f * self.s * (dq + dr / 2), f * self.s * SQ3 * dr)

    def cell_at(self, pos):
        for i in range(N_CELLS):
            x, y = self.xy(i)
            if (pos[0] - x) ** 2 + (pos[1] - y) ** 2 <= (self.s * 0.47) ** 2:
                return i
        return None

    def arrow_points(self, move, scale=0.85):
        pts = [self.xy(c) for c in move.cells]
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        dx, dy = self.dxy(move.d)
        if move.kind == INLINE and len(move.cells) > 1:
            tail, front = self.xy(move.cells[-1]), self.xy(move.cells[0])
            return ((tail[0] * 0.65 + cx * 0.35, tail[1] * 0.65 + cy * 0.35),
                    (front[0] + dx * scale, front[1] + dy * scale))
        return (cx, cy), (cx + dx * scale, cy + dy * scale)

    # ------------------------------------------------------------ tray
    def _tray(self, coords):
        """The board: a raised hexagonal tray with a lit bevel, a thin nacre inlay and dimples."""
        if coords in self.trays:
            return self.trays[coords]
        R = 4 * self.s + self.s * 0.95                  # centre to vertex
        pad = 44
        size = int(2 * R + 2 * pad)
        c = size / 2 - 0.5
        yy, xx = np.mgrid[0:size, 0:size]
        X, Y = xx - c, yy - c
        normals = [(math.cos(math.radians(t)), math.sin(math.radians(t))) for t in (30, 90, 150, 210, 270, 330)]
        proj = np.stack([X * nx + Y * ny for nx, ny in normals])
        edge = np.argmax(proj, axis=0)
        dist = R * math.cos(math.pi / 6) - np.max(proj, axis=0)    # distance to the nearest edge
        rim_w = self.s * 0.42
        rr = np.sqrt(X ** 2 + Y ** 2) / R
        col = np.array([36, 40, 62]) * (1.08 - 0.20 * rr)[..., None]
        col = col + np.random.default_rng(3).normal(0, 1.4, (size, size))[..., None]   # faint texture
        facing = np.array([-(nx * LIGHT[0] + ny * LIGHT[1]) for nx, ny in normals])[edge]   # lit: top-left
        t = np.clip(dist / rim_w, 0, 1)
        bevel = (1 - t) * (t < 1)
        col = col + (bevel * facing * 48)[..., None] + (bevel * 8)[..., None]
        groove = np.clip(1 - np.abs(t - 1.0) / 0.08, 0, 1) * (dist > 0)
        col = col - groove[..., None] * 18
        ang = (np.arctan2(Y, X) / (2 * math.pi)) % 1.0
        inlay = np.clip(1 - np.abs(t - 0.55) / 0.09, 0, 1) * (dist > 0)
        nac = np.zeros_like(col)
        cols = list(theme.NACRE) + [theme.NACRE[0]]
        k = ang * (len(cols) - 1)
        i0 = np.floor(k).astype(int)
        f = (k - i0)[..., None]
        ca, cb = np.array(cols)[i0], np.array(cols)[np.minimum(i0 + 1, len(cols) - 1)]
        nac = ca + (cb - ca) * f
        col = col * (1 - 0.55 * inlay[..., None]) + nac * 0.55 * inlay[..., None]
        col = np.clip(col, 0, 255)
        alpha = np.clip(dist + 0.5, 0, 1) * 255
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        shadow_a = np.clip((np.clip(dist + 14, 0, 30) / 30), 0, 1) * 150
        sh = pygame.Surface((size, size), pygame.SRCALPHA)
        a2 = pygame.surfarray.pixels_alpha(sh)
        a2[...] = shadow_a.T.astype(np.uint8)
        del a2
        sh = pygame.transform.smoothscale(pygame.transform.smoothscale(sh, (size // 10, size // 10)), (size, size))
        surf.blit(sh, (8, 16))
        body = pygame.Surface((size, size), pygame.SRCALPHA)
        arr = pygame.surfarray.pixels3d(body)
        arr[...] = col.transpose(1, 0, 2).astype(np.uint8)
        del arr
        a3 = pygame.surfarray.pixels_alpha(body)
        a3[...] = alpha.T.astype(np.uint8)
        del a3
        surf.blit(body, (0, 0))
        dimple = _dimple(self.hole)
        ox, oy = c - self.cx, c - self.cy
        for i in range(N_CELLS):
            x, y = self.xy(i)
            surf.blit(dimple, dimple.get_rect(center=(int(x + ox), int(y + oy))))
            if coords:
                lab = font(11).render(name(i), True, (70, 78, 108))
                surf.blit(lab, lab.get_rect(center=(x + ox, y + oy + 1)))
        self.trays[coords] = (surf, (int(self.cx - c), int(self.cy - c)))
        return self.trays[coords]

    # ------------------------------------------------------------ animation
    def animate(self, movers):
        """Slide the moving marbles; pushed marbles follow with a short delay; a marble pushed
        off the board slides over the edge, then drops away."""
        m = theme.motion_scale()
        if m == 0:
            if self.on_landed:
                self.on_landed("capture" if any(t is None for _, _, t, _ in movers) else "move")
            return
        dur = 0.32 * m
        items, hidden, k_push = [], set(), 0
        mover = movers[0][0] if movers else None
        for color, c0, c1, exit_dir in movers:
            p0 = self.xy(c0)
            delay = 0.0
            if color != mover:                      # pushed opponent marbles: a small chain delay
                k_push += 1
                delay = 0.045 * k_push * m
            if c1 is None:
                dx, dy = self.dxy(exit_dir)
                items.append((color, p0, (p0[0] + dx * 1.05, p0[1] + dy * 1.05), True, delay))
            else:
                items.append((color, p0, self.xy(c1), False, delay))
                hidden.add(c1)
        captured = any(it[3] for it in items)
        last = max((it[4] for it in items), default=0.0)
        self.anim = {"t0": monotonic(), "dur": dur, "fall": 0.38 * m if captured else 0.0, "last": last,
                     "items": items, "hidden": hidden, "captured": captured, "mover": mover}

    def busy(self):
        return self.anim is not None

    # ------------------------------------------------------------ direction buttons
    def compass(self, cells, moves):
        """One round button per legal direction, just outside the selected row:
        [(move, (x, y), (ux, uy))]."""
        if not cells or not moves:
            return []
        pts = [self.xy(c) for c in cells]
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        out = []
        for m in moves:
            dx, dy = self.dxy(m.d)
            ln = math.hypot(dx, dy)
            ux, uy = dx / ln, dy / ln
            reach = max((x - cx) * ux + (y - cy) * uy for x, y in pts)
            dist = reach + self.s * 0.98
            out.append((m, (cx + ux * dist, cy + uy * dist), (ux, uy)))
        return out

    def compass_hit(self, pos, items):
        for m, (x, y), _ in items:
            if (pos[0] - x) ** 2 + (pos[1] - y) ** 2 <= (self.s * 0.36) ** 2:
                return m
        return None

    # ------------------------------------------------------------ drawing
    def draw(self, surf, board, *, selected=(), compass=(), hover_move=None, mover=None,
             candidates=(), chosen=None, chips=(), danger=(), reply=None, hint=None, compass_age=1.0,
             last_from=(), last_to=(), hover_cell=None, coords=None, alpha_marbles=255, now=None):
        now = monotonic() if now is None else now
        coords = theme.settings["coordinates"] if coords is None else coords
        tray, pos = self._tray(coords)
        surf.blit(tray, pos)
        hidden, moving = set(), []
        if self.anim:
            a = self.anim
            el = now - a["t0"]
            if el >= a["dur"] + a["last"] + a["fall"]:
                done = self.anim
                self.anim = None
                if self.on_landed:
                    self.on_landed("capture" if done["captured"] else "move")
            else:
                hidden = a["hidden"]
                for color, p0, p1, ejected, delay in a["items"]:
                    t = min(1.0, max(0.0, (el - delay) / a["dur"]))
                    k = ease_in_out(t)
                    x, y = p0[0] + (p1[0] - p0[0]) * k, p0[1] + (p1[1] - p0[1]) * k
                    lift = 1.0 + (0.07 if color == a["mover"] else 0.03) * math.sin(math.pi * t)
                    if ejected:
                        ft = min(1.0, max(0.0, (el - delay - a["dur"]) / max(a["fall"], 1e-3)))
                        moving.append((color, (x, y + 26 * ft * ft), 1.0 - ft, (1.0 - 0.55 * ft) * lift))
                    else:
                        moving.append((color, (x, y), 1.0, lift))
        under = self._layer(surf.get_size(), 0)
        for i in last_to:                                   # last move: where marbles arrived
            x, y = self.xy(i)
            aa.circle(under, (92, 232, 210, 60), (int(x), int(y)), int(self.s * 0.48))
        for i in last_from:                                 # ... and the cells they left
            x, y = self.xy(i)
            aa.circle(under, (92, 232, 210, 120), (int(x), int(y)), int(self.s * 0.30), 2)
        surf.blit(under, (0, 0))
        for i in range(N_CELLS):
            c = board[i]
            if c and i not in hidden:
                self._marble(surf, self.xy(i), c, 1.0, 1.0, alpha_marbles)
        for color, p, a, sc in moving:
            self._marble(surf, p, color, a, sc, 255)

        over = self._layer(surf.get_size(), 1)
        pulse = 0.5 + 0.5 * math.sin(now * 5.0)
        if not self.anim:
            if hover_cell is not None and hover_cell not in selected:
                x, y = self.xy(hover_cell)
                aa.circle(over, (255, 255, 255, 90), (int(x), int(y)), self.r + 4, 2)
            for i in danger:
                x, y = self.xy(i)
                glow = self.halo.copy()
                glow.set_alpha(int(150 + 105 * pulse))
                over.blit(glow, glow.get_rect(center=(int(x), int(y))))
                rot = now * 0.9
                for j in range(10):                          # a slowly turning dashed ring
                    a0 = rot + j * math.pi / 5
                    p0 = (x + (self.r + 6) * math.cos(a0), y + (self.r + 6) * math.sin(a0))
                    p1 = (x + (self.r + 6) * math.cos(a0 + 0.32), y + (self.r + 6) * math.sin(a0 + 0.32))
                    aa.line(over, (*DANGER, 235), p0, p1, 2)
        for i in selected:
            x, y = self.xy(i)
            aa.circle(over, (*SELECT, 240), (int(x), int(y)), int(self.r + 4 + 2 * pulse), 3)
        if not self.anim:
            for rank, m in reversed(list(enumerate(candidates))):
                m, col = m if isinstance(m, tuple) and len(m) == 2 and isinstance(m[1], tuple) else (m, COBALT)
                p0, p1 = self.arrow_points(m)
                _arrow(over, p0, p1, (*col[:3], 225), 7)
            if chosen is not None:
                p0, p1 = self.arrow_points(chosen)
                _arrow(over, p0, p1, (*AMBER, 255), 9)
            for (x, y), label, col in chips:
                img = font(14, "display", True).render(label, True, (14, 16, 26))
                r = img.get_rect(center=(int(x), int(y))).inflate(14, 6)
                aa.rrect(over, (*col, 240), r, r.h // 2)
                over.blit(img, img.get_rect(center=r.center))
            if reply is not None:
                rmove, rcolor, tag = reply
                cells = [c1 for col, _, c1, _ in movement(rmove, rcolor) if col == rcolor and c1 is not None]
                for k, cell in enumerate(cells):
                    x, y = self.xy(cell)
                    for j in range(16):                       # dotted ring
                        a0 = j * math.pi / 8 + now * 0.6
                        aa.circle(over, (214, 218, 234, 235), (int(x + (self.r + 5) * math.cos(a0)),
                                                                         int(y + (self.r + 5) * math.sin(a0))), 2)
                if cells and tag:
                    x, y = self.xy(cells[0])
                    img = font(13, "display", True).render(tag, True, (14, 16, 26))
                    r = img.get_rect(midbottom=(int(x), int(y - self.r - 8))).inflate(12, 6)
                    aa.rrect(over, (210, 214, 230, 235), r, r.h // 2)
                    over.blit(img, img.get_rect(center=r.center))
            if hover_move is not None:
                self._ghost_move(over, board, hover_move, mover, SELECT, 165)
            for idx, (m, (x, y), (ux, uy)) in enumerate(compass):
                grow = ease_back(min(1.0, max(0.0, (compass_age - 0.035 * idx) / 0.22)))
                if grow <= 0.02:
                    continue
                on = hover_move is not None and m == hover_move
                is_hint = hint is not None and m == hint
                base_r = self.s * (0.34 if on else (0.32 + 0.03 * pulse if is_hint else 0.30))
                rad = max(4, int(base_r * grow))
                base = (150, 110, 255) if is_hint else SELECT
                aa.circle(over, (0, 0, 0, 90), (int(x + 2), int(y + 3)), rad)          # soft shadow
                aa.circle(over, (*base, 235) if (on or is_hint) else (16, 22, 38, 215), (int(x), int(y)), rad)
                aa.circle(over, (255, 255, 255, 255) if on else (*base, 255), (int(x), int(y)), rad, 2)
                if is_hint:
                    aa.circle(over, (150, 110, 255, int(110 * (1 - pulse))), (int(x), int(y)), rad + 8, 3)
                col = (12, 16, 26, 255) if (on or is_hint) else (*base, 255)
                px, py = -uy, ux
                tip = (x + ux * rad * 0.42, y + uy * rad * 0.42)
                wl = (x - ux * rad * 0.18 + px * rad * 0.42, y - uy * rad * 0.18 + py * rad * 0.42)
                wr = (x - ux * rad * 0.18 - px * rad * 0.42, y - uy * rad * 0.18 - py * rad * 0.42)
                w = max(3, rad // 6)
                aa.line(over, col, wl, tip, w)
                aa.line(over, col, wr, tip, w)
                for p in (wl, wr, tip):
                    aa.circle(over, col, (int(p[0]), int(p[1])), w // 2)
        surf.blit(over, (0, 0))

    def _ghost_move(self, over, board, move, color, ring, alpha):
        """Show the result of a move: vacated cells dimmed, marbles at their new places as ghosts."""
        movers = movement(move, color)
        dest = {c1 for _, _, c1, _ in movers if c1 is not None}
        hole_r = int(self.s * 0.43)
        for _, c0, _, _ in movers:
            if c0 not in dest:
                x, y = self.xy(c0)
                aa.circle(over, (12, 14, 24, 200), (int(x), int(y)), hole_r)
        for col, c0, c1, exit_dir in movers:
            if c1 is None:
                dx, dy = self.dxy(exit_dir)
                x0, y0 = self.xy(c0)
                x, y = x0 + dx * 0.9, y0 + dy * 0.9
                spr = self.sprites[col].copy()
                spr.set_alpha(alpha // 2)
                over.blit(spr, spr.get_rect(center=(int(x), int(y))))
                aa.circle(over, (*DANGER, 255), (int(x), int(y)), self.r + 3, 3)
                continue
            x, y = self.xy(c1)
            spr = self.sprites[col].copy()
            spr.set_alpha(alpha)
            over.blit(spr, spr.get_rect(center=(int(x), int(y))))
            if col == color:
                aa.circle(over, (*ring[:3], 230), (int(x), int(y)), self.r + 3, 2)

    def _marble(self, surf, p, color, alpha, scale, base_alpha):
        spr = self.sprites[color]
        if scale != 1.0:
            spr = pygame.transform.smoothscale(spr, (int(spr.get_width() * scale), int(spr.get_height() * scale)))
        x, y = int(p[0]), int(p[1])
        if alpha >= 0.99 and base_alpha == 255:
            surf.blit(self.shadow, self.shadow.get_rect(center=(x + 2, y + 4)))
            surf.blit(spr, spr.get_rect(center=(x, y)))
        else:
            s2 = spr.copy()
            s2.set_alpha(int(255 * alpha * base_alpha / 255))
            surf.blit(s2, s2.get_rect(center=(x, y)))

    def arrow_hit(self, pos, moves, scale=0.95):
        for m in moves:
            _, p1 = self.arrow_points(m, scale)
            if (pos[0] - p1[0]) ** 2 + (pos[1] - p1[1]) ** 2 <= (self.s * 0.38) ** 2:
                return m
        return None


def _hex_point(c, R, ang):
    """Point on a hexagon (vertices at 0, 60, ... degrees) in direction ang."""
    sector = math.floor(ang / (math.pi / 3))
    a0, a1 = sector * math.pi / 3, (sector + 1) * math.pi / 3
    p0 = (c + R * math.cos(a0), c + R * math.sin(a0))
    p1 = (c + R * math.cos(a1), c + R * math.sin(a1))
    t = (ang - a0) / (a1 - a0)
    return (p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t)


def _nacre(t):
    cols = list(theme.NACRE) + [theme.NACRE[0]]
    k = t * (len(cols) - 1)
    i = int(k)
    f = k - i
    a, b = cols[i], cols[min(i + 1, len(cols) - 1)]
    return tuple(int(a[j] + (b[j] - a[j]) * f) for j in range(3))


def _arrow(surf, p0, p1, color, width):
    aa.arrow(surf, color, p0, p1, width)
