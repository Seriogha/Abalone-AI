"""Effects: easing curves, synthesized sounds, the nacre background, frosted glass.

Sounds are synthesized with numpy when the program starts (no audio files, so no
licensing questions). If no audio device is available the game runs silently.
"""

import math

import numpy as np
import pygame

from apex.ui import theme
from apex.ui.theme import W, H


# ---------------------------------------------------------------- easing
def ease_out(t):
    t = min(max(t, 0.0), 1.0)
    return 1 - (1 - t) ** 3


def ease_in_out(t):
    t = min(max(t, 0.0), 1.0)
    return 3 * t * t - 2 * t * t * t


def ease_back(t):
    t = min(max(t, 0.0), 1.0) - 1
    return 1 + 2.2 * t ** 3 + 1.2 * t ** 2


def approach(value, target, dt, speed=14.0):
    """Smoothly move value toward target (frame-rate independent)."""
    return value + (target - value) * (1 - math.exp(-speed * dt))


# ---------------------------------------------------------------- sound
def mix(*waves):
    """Add waves of different lengths (the shorter ones are padded with silence)."""
    n = max(len(w) for w in waves)
    out = np.zeros(n)
    for w in waves:
        out[:len(w)] += w
    return out


def synthesize(rate=44100):
    """All sound effects as float arrays (no audio device needed; tested in tests/test_session.py)."""

    def env(n, attack, decay):
        t = np.arange(n) / rate
        return np.clip(t / max(attack, 1e-4), 0, 1) * np.exp(-t / decay)

    def tone(freq, secs, decay, attack=0.003, amp=0.5):
        n = int(rate * secs)
        return amp * np.sin(2 * np.pi * freq * np.arange(n) / rate) * env(n, attack, decay)

    def noise(secs, decay, smooth=6, amp=0.5, seed=1):
        n = int(rate * secs)
        x = np.random.default_rng(seed).standard_normal(n)
        x = np.convolve(x, np.ones(smooth) / smooth, mode="same")        # soften (low-pass)
        return amp * x * env(n, 0.001, decay)

    def clack(pitch=420, weight=1.0, seed=1):
        return mix(tone(pitch, 0.16, 0.045 * weight, amp=0.55), tone(pitch * 2.7, 0.08, 0.012, amp=0.18),
                   noise(0.16, 0.010, smooth=3, amp=0.35, seed=seed))

    def seq(parts):
        return mix(*[np.concatenate([np.zeros(int(rate * start)), w]) for start, w in parts])

    n = int(rate * 0.42)
    t = np.arange(n) / rate
    sweep = np.sin(2 * np.pi * (520 * t - 380 * t * t / 0.84)) * np.exp(-t / 0.22) * 0.5
    return {
        "select": (mix(tone(1760, 0.12, 0.05, amp=0.4), tone(2640, 0.10, 0.03, amp=0.2)), 0.35),
        "move": (clack(400, 1.0, 2), 0.55),
        "push": (seq([(0, clack(360, 1.3, 3)), (0.06, clack(330, 1.1, 4))]), 0.65),
        "capture": (seq([(0, clack(380, 1.4, 5)), (0.05, sweep), (0.36, clack(170, 2.0, 6))]), 0.7),
        "invalid": (mix(tone(150, 0.16, 0.05, amp=0.6), noise(0.16, 0.02, 12, 0.2)), 0.4),
        "click": (tone(2200, 0.05, 0.012, amp=0.4), 0.22),
        "win": (seq([(0.00, tone(523, 0.9, 0.35)), (0.09, tone(659, 0.8, 0.32)),
                     (0.18, tone(784, 0.8, 0.3)), (0.30, tone(1046, 0.7, 0.3, amp=0.35))]), 0.5),
        "land": (clack(520, 0.6, 7), 0.25),
        # your side: brighter; the opponent: lower and heavier
        "push_me": (seq([(0, clack(460, 1.1, 8)), (0.05, clack(430, 1.0, 9))]), 0.6),
        "push_opp": (seq([(0, clack(300, 1.6, 10)), (0.07, clack(270, 1.5, 11))]), 0.7),
        "capture_me": (seq([(0, clack(420, 1.3, 12)),
                            (0.05, np.sin(2 * np.pi * (380 * t + 520 * t * t / 0.84)) * np.exp(-t / 0.2) * 0.4),
                            (0.30, tone(1046, 0.5, 0.18, amp=0.35)), (0.38, tone(1318, 0.5, 0.18, amp=0.3))]), 0.7),
        "capture_opp": (seq([(0, clack(320, 1.6, 13)), (0.05, sweep * 0.9),
                             (0.36, clack(130, 2.4, 14)), (0.40, tone(98, 0.5, 0.2, amp=0.5))]), 0.75),
    }


class Sound:
    def __init__(self):
        self.ok = False
        self.error = None
        self.sounds = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            self.rate, size, self.channels = pygame.mixer.get_init()
            for name, (wave, gain) in synthesize(self.rate).items():
                self.sounds[name] = self._make(wave, gain, size)
            self.ok = True
        except Exception as error:               # no audio device: the game runs silently
            self.error = str(error)

    def _make(self, wave, gain, size):
        peak = np.max(np.abs(wave)) or 1.0
        wave = wave / peak * gain
        data = wave.astype(np.float32) if size == 32 else (wave * 32767).astype(np.int16)
        if self.channels > 1:
            data = np.repeat(data[:, None], self.channels, axis=1)
        return pygame.sndarray.make_sound(np.ascontiguousarray(data))

    def play(self, name, ui=False, force=False):
        s = theme.settings
        if not self.ok or name not in self.sounds or (not force and (not s["sound"] or (ui and not s["ui_sounds"]))):
            return
        snd = self.sounds[name]
        snd.set_volume(max(0.0, min(1.0, s["volume"])))
        snd.play()


# ---------------------------------------------------------------- background
class Nacre:
    """The background: a dark game table, not a gradient show.

    Rendered once with numpy: a soft pool of light where the board stands, a faint
    hexagon pattern that echoes the board and fades towards the edges, fine grain
    and a vignette. (The name is kept so every scene uses it as before.)"""

    def __init__(self):
        rng = np.random.default_rng(11)
        ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
        X, Y = xs / W, ys / H
        pool = np.exp(-(((X - 0.5) ** 2) * 1.7 + ((Y - 0.56) ** 2) * 3.0) / 0.12)
        c0, c1 = np.array([11, 13, 21], np.float32), np.array([40, 48, 70], np.float32)
        col = c0 + (c1 - c0) * pool[..., None]
        col[..., 1] += (0.5 - X) * 5
        col[..., 2] += (0.5 - X) * 7 + (Y - 0.5) * 3
        # hexagon lattice (flat-top cells of size s)
        s = 44.0
        q = (2 / 3 * xs) / s
        r = (-1 / 3 * xs + math.sqrt(3) / 3 * ys) / s
        cx_, cz_ = q, r
        cy_ = -cx_ - cz_
        rx, ry, rz = np.round(cx_), np.round(cy_), np.round(cz_)
        dx, dy, dz = np.abs(rx - cx_), np.abs(ry - cy_), np.abs(rz - cz_)
        fx_ = (dx > dy) & (dx > dz)
        fy_ = (~fx_) & (dy > dz)
        rx = np.where(fx_, -ry - rz, rx)
        ry = np.where(fy_, -rx - rz, ry)
        rz = np.where(~fx_ & ~fy_, -rx - ry, rz)
        cxp = s * 1.5 * rx
        cyp = s * math.sqrt(3) * (rz + rx / 2)
        ox, oy = xs - cxp, ys - cyp
        m = np.maximum.reduce([np.abs(ox * math.cos(a) + oy * math.sin(a)) for a in (0, math.pi / 3, 2 * math.pi / 3)])
        edge = np.clip(1 - np.abs(m - s * 0.866) / 1.1, 0, 1)
        col += (edge * (0.35 + 0.65 * pool) * 11)[..., None]
        col[..., 1] += pool * 5                                   # a cool tint in the light
        col[..., 2] += pool * 7
        col += rng.normal(0, 2.0, (H, W, 1)).astype(np.float32)
        vign = 1 - 0.55 * (((X - 0.5) ** 2) + ((Y - 0.5) ** 2) * 0.9) * 1.7
        col = np.clip(col * vign[..., None], 0, 255).astype(np.uint8)
        self.surface = pygame.Surface((W, H))
        pygame.surfarray.blit_array(self.surface, col.transpose(1, 0, 2))
        self.blurred = blur(self.surface, 12)
        self.last = 0.0

    def update(self, t, every=None):
        self.last = t


def blur(surface, factor=10):
    """Cheap blur: shrink and scale back (used behind overlays)."""
    w, h = surface.get_size()
    small = pygame.transform.smoothscale(surface, (max(1, w // factor), max(1, h // factor)))
    return pygame.transform.smoothscale(small, (w, h))


def rounded_mask(size, radius):
    from apex.ui import aa
    mask = pygame.Surface(size, pygame.SRCALPHA)
    aa.rrect(mask, (255, 255, 255, 255), mask.get_rect(), radius)
    return mask


_MASKS = {}
_SHADOWS = {}


def glass(target, rect, backdrop, radius=20, tint=22, edge=70, lift=0):
    """Frosted glass panel: the blurred backdrop under the panel, a light tint, a thin edge."""
    rect = pygame.Rect(rect)
    key = (rect.size, radius)
    if key not in _MASKS:
        _MASKS[key] = rounded_mask(rect.size, radius)
    panel = pygame.Surface(rect.size, pygame.SRCALPHA)
    panel.blit(backdrop, (0, 0), rect)
    veil = pygame.Surface(rect.size, pygame.SRCALPHA)
    veil.fill((255, 255, 255, tint + lift))
    panel.blit(veil, (0, 0))
    panel.blit(_MASKS[key], (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    if key not in _SHADOWS:
        shadow = pygame.Surface((rect.w + 24, rect.h + 24), pygame.SRCALPHA)
        from apex.ui import aa
        aa.rrect(shadow, (0, 0, 0, 60), shadow.get_rect().inflate(-12, -12), radius + 6)
        _SHADOWS[key] = blur(shadow, 6)
    target.blit(_SHADOWS[key], (rect.x - 12, rect.y - 6))
    from apex.ui import aa
    aa.rrect(panel, (255, 255, 255, int(edge * 0.6)), panel.get_rect(), radius, 1)
    target.blit(panel, rect.topleft)
