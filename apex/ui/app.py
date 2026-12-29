"""Apex Abalone: the application window.  Run:  python -m apex

The whole UI is drawn on a fixed 1600 x 900 (16:9) canvas and scaled to the window (any size,
letterboxed), so it fits a 1366 x 768 laptop and a full-HD projector alike.
Global keys: F11 full screen, M mute. Scenes live in apex/ui/scenes.py.
"""

from time import monotonic

import pygame

from apex.ui import theme, widgets
from apex.ui.fx import Nacre, Sound
from apex.ui.session import Worker
from apex.ui.theme import W, H, DEEP


class App:
    def __init__(self, first=None, processes=True):
        pygame.init()
        theme.load_settings()
        pygame.display.set_caption("Apex Abalone")
        self.apply_window()
        self.canvas = pygame.Surface((W, H))
        self.nacre = Nacre()
        self.sound = Sound()
        widgets.SOUND = self.sound
        self.worker = Worker(processes=processes)
        self.clock = pygame.time.Clock()
        self.t0 = monotonic()
        self.running = True
        self.fade = 0.0                       # 1 = fully covered during a scene change
        self.pending = None
        from apex.ui import scenes
        self.scene = first(self) if first else scenes.Intro(self)

    # ------------------------------------------------------------ window
    def apply_window(self):
        if theme.settings["fullscreen"]:
            self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            info = pygame.display.Info()
            fit = min(1.0, info.current_w * 0.92 / W, info.current_h * 0.86 / H) if info.current_w > 0 else 1.0
            self.window = pygame.display.set_mode((int(W * fit), int(H * fit)), pygame.RESIZABLE)

    def view_rect(self):
        ww, wh = self.window.get_size()
        k = min(ww / W, wh / H)
        w, h = int(W * k), int(H * k)
        return pygame.Rect((ww - w) // 2, (wh - h) // 2, w, h)

    def to_canvas(self, pos):
        r = self.view_rect()
        return (int((pos[0] - r.x) * W / max(1, r.w)), int((pos[1] - r.y) * H / max(1, r.h)))

    # ------------------------------------------------------------ scenes
    def go(self, scene):
        self.pending = scene

    def quit(self):
        self.running = False

    # ------------------------------------------------------------ loop
    def frame(self, dt, events):
        mouse = self.to_canvas(pygame.mouse.get_pos())
        for e in events:
            if e.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION):
                e = pygame.event.Event(e.type, {**e.dict, "pos": self.to_canvas(e.pos)})
            if e.type == pygame.KEYDOWN and e.key == pygame.K_F11:
                theme.settings["fullscreen"] = not theme.settings["fullscreen"]
                theme.save_settings()
                self.apply_window()
                continue
            if e.type == pygame.KEYDOWN and e.key == pygame.K_m:
                theme.settings["sound"] = not theme.settings["sound"]
                theme.save_settings()
                continue
            if self.fade < 0.5:
                self.scene.event(e)
        speed = 6.0 if theme.motion_scale() else 100.0
        if self.pending is not None:
            self.fade = min(1.0, self.fade + dt * speed)
            if self.fade >= 1.0:
                self.scene.leave()
                self.scene, self.pending = self.pending, None
        else:
            self.fade = max(0.0, self.fade - dt * speed)
        self.nacre.update(monotonic() - self.t0)
        self.canvas.blit(self.nacre.surface, (0, 0))
        self.scene.update(dt, mouse)
        self.scene.draw(self.canvas)
        if self.fade > 0:
            veil = pygame.Surface((W, H), pygame.SRCALPHA)
            veil.fill((*DEEP, int(255 * self.fade)))
            self.canvas.blit(veil, (0, 0))

    def present(self):
        r = self.view_rect()
        self.window.fill((8, 10, 16))
        if r.size == (W, H):
            self.window.blit(self.canvas, r)
        else:
            self.window.blit(pygame.transform.smoothscale(self.canvas, r.size), r)
        pygame.display.flip()

    def run(self):
        try:
            while self.running:
                dt = min(self.clock.tick(60) / 1000.0, 0.05)
                events = pygame.event.get()
                if any(e.type == pygame.QUIT for e in events):
                    break
                if any(e.type == pygame.VIDEORESIZE for e in events) and not theme.settings["fullscreen"]:
                    self.window = pygame.display.get_surface()
                self.frame(dt, events)
                self.present()
        finally:
            self.worker.close()
            pygame.quit()


def main():
    App().run()


if __name__ == "__main__":
    main()
