"""Smooth (anti-aliased) shapes for pygame.

pygame.draw has no anti-aliasing, so thin lines, rings and rounded corners look jagged
next to the rendered marbles. Two techniques fix that:
  * shapes that repeat (discs, rings, rounded rectangles) are drawn once at 4x size,
    scaled down smoothly and cached as white masks; each use tints a copy;
  * free shapes (lines, arrows, polygons) are drawn at 4x on a small local surface
    around the shape and scaled down before blitting.
"""

import math

import pygame

K = 4
_MASKS = {}


def _mask(key, size, draw, k=K):
    if key not in _MASKS:
        w, h = max(1, size[0]), max(1, size[1])
        big = pygame.Surface((w * k, h * k), pygame.SRCALPHA)
        draw(big, k)
        _MASKS[key] = pygame.transform.smoothscale(big, (w, h))
    return _MASKS[key]


def _tint(mask, color):
    s = mask.copy()
    s.fill(color if len(color) == 4 else (*color, 255), special_flags=pygame.BLEND_RGBA_MULT)
    return s


def rrect(surf, color, rect, radius, width=0):
    rect = pygame.Rect(rect)
    if rect.w <= 0 or rect.h <= 0:
        return
    radius = max(0, min(radius, rect.h // 2, rect.w // 2))
    k = K if rect.w * rect.h < 160_000 else 2
    m = _mask(("rr", rect.w, rect.h, radius, width), rect.size,
              lambda b, k: pygame.draw.rect(b, (255, 255, 255, 255), b.get_rect(), width * k,
                                            border_radius=radius * k), k)
    surf.blit(_tint(m, color), rect.topleft)


def disc(surf, color, center, r):
    r = max(1, int(round(r)))
    n = 2 * r + 4
    m = _mask(("d", r), (n, n), lambda b, k: pygame.draw.circle(b, (255, 255, 255, 255), (n * k // 2, n * k // 2), r * k))
    surf.blit(_tint(m, color), (int(round(center[0] - n / 2)), int(round(center[1] - n / 2))))


def ring(surf, color, center, r, width=2):
    r = max(1, int(round(r)))
    n = 2 * r + 4
    m = _mask(("r", r, width), (n, n),
              lambda b, k: pygame.draw.circle(b, (255, 255, 255, 255), (n * k // 2, n * k // 2), r * k, width * k))
    surf.blit(_tint(m, color), (int(round(center[0] - n / 2)), int(round(center[1] - n / 2))))


def _local(surf, pts, pad, draw, color):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, y0 = int(math.floor(min(xs) - pad)), int(math.floor(min(ys) - pad))
    w, h = int(math.ceil(max(xs) + pad)) - x0, int(math.ceil(max(ys) + pad)) - y0
    if w <= 0 or h <= 0:
        return
    big = pygame.Surface((w * K, h * K), pygame.SRCALPHA)
    col = color if len(color) == 4 else (*color, 255)
    draw(big, lambda p: ((p[0] - x0) * K, (p[1] - y0) * K), col)
    surf.blit(pygame.transform.smoothscale(big, (w, h)), (x0, y0))


def _quad(p0, p1, width):
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    ln = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / ln * width / 2, dx / ln * width / 2
    return [(p0[0] + nx, p0[1] + ny), (p1[0] + nx, p1[1] + ny), (p1[0] - nx, p1[1] - ny), (p0[0] - nx, p0[1] - ny)]


def line(surf, color, p0, p1, width=2, caps=True):
    def draw(big, T, col):
        pygame.draw.polygon(big, col, [T(p) for p in _quad(p0, p1, width)])
        if caps:
            for p in (p0, p1):
                pygame.draw.circle(big, col, T(p), width * K / 2)
    _local(surf, [p0, p1], width + 2, draw, color)


def polygon(surf, color, pts):
    _local(surf, pts, 2, lambda big, T, col: pygame.draw.polygon(big, col, [T(p) for p in pts]), color)


def arrow(surf, color, p0, p1, width):
    """Shaft with a round tail and a triangular head."""
    ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    head = 10 + width * 1.7
    base = (p1[0] - head * math.cos(ang), p1[1] - head * math.sin(ang))
    side = head * 0.58
    left = (base[0] + side * math.cos(ang + math.pi / 2), base[1] + side * math.sin(ang + math.pi / 2))
    right = (base[0] + side * math.cos(ang - math.pi / 2), base[1] + side * math.sin(ang - math.pi / 2))

    def draw(big, T, col):
        pygame.draw.polygon(big, col, [T(p) for p in _quad(p0, base, width)])
        pygame.draw.circle(big, col, T(p0), width * K / 2)
        pygame.draw.polygon(big, col, [T(p1), T(left), T(right)])
    _local(surf, [p0, p1, left, right], width + 4, draw, color)


def circle(surf, color, center, r, width=0):
    """Drop-in for pygame.draw.circle: a disc, or a ring when width > 0."""
    if width:
        ring(surf, color, center, r, width)
    else:
        disc(surf, color, center, r)
