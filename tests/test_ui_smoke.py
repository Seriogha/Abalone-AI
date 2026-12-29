"""Every screen draws without errors (headless SDL); no window is opened on screen."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from apex.ui import scenes, theme                     # noqa: E402
from apex.ui.app import App                           # noqa: E402
from apex.ui.session import Session                   # noqa: E402


def test_all_scenes_render():
    theme.settings["fullscreen"] = False
    app = App(processes=False)
    try:
        sess = Session(("human", None), ("random", None), worker=app.worker)
        for make in (scenes.Intro, scenes.Menu, lambda a: scenes.Setup(a, "play"),
                     lambda a: scenes.Setup(a, "watch"), lambda a: scenes.Game(a, sess),
                     lambda a: scenes.Settings(a, scenes.Menu), scenes.HowTo):
            app.scene, app.pending, app.fade = make(app), None, 0.0
            for _ in range(3):
                app.frame(0.016, [])
        for lang in ("tr", "en"):
            theme.settings["language"] = lang
            app.frame(0.016, [])
    finally:
        app.worker.close()
