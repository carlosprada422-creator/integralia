"""Aplicación principal de Integralia."""
from __future__ import annotations

import math
import os
import sys
from typing import Callable

# Windows con escalado 125 %/150 %: evita texto borroso y desalineación del ratón.
os.environ.setdefault("SDL_WINDOWS_DPI_AWARENESS", "permonitorv2")

import pygame

from . import config as C
from .assets import FontBook, draw_logo_mark
from .audio import SoundManager
from .database import DocumentDB, SettingsStore
from .scenes.auth import AuthScene
from .ui import Toast


class App:
    def __init__(self, *, db_path=None, headless: bool = False) -> None:
        pygame.init()
        pygame.font.init()
        pygame.key.set_repeat(360, 32)
        self.headless = headless
        # El juego dibuja siempre en un lienzo lógico de C.WIDTH x C.HEIGHT.
        # La ventana real se ajusta al escritorio para que la barra de título y
        # la X de cierre nunca queden fuera de pantalla en Windows o portátiles.
        self.logical_size = (C.WIDTH, C.HEIGHT)
        self.canvas = pygame.Surface(self.logical_size)
        self.fullscreen = False
        self.window_size = self._fit_window_size()
        self.screen = pygame.display.set_mode(self.window_size, pygame.RESIZABLE)
        pygame.display.set_caption(C.TITLE)
        self._set_icon()
        self.clock = pygame.time.Clock()
        self.fonts = FontBook()
        self.db = DocumentDB(db_path or C.DB_PATH)
        self.settings = SettingsStore()
        self.audio = SoundManager(
            sound_enabled=bool(self.settings.data.get("sound", True)),
            music_enabled=bool(self.settings.data.get("music", True)),
        )
        self.user: dict | None = None
        self.running = True
        self.mouse = (0, 0)
        self._pending: Callable[[], object] | None = None
        self._fade_alpha = 0.0
        self._fade_dir = 0
        self.scene = AuthScene(self)
        self.scene.on_enter()
        self.global_toast = Toast()
        self.time = 0.0

    def _set_icon(self) -> None:
        icon = pygame.Surface((64, 64), pygame.SRCALPHA)
        draw_logo_mark(icon, (32, 32), 52)
        try:
            pygame.display.set_icon(icon)
        except Exception:
            pass

    @staticmethod
    def _fit_window_size() -> tuple[int, int]:
        """Devuelve un tamaño de ventana que deja visible la barra de título."""
        try:
            sizes = pygame.display.get_desktop_sizes()
        except Exception:
            sizes = []
        if sizes and sizes[0][0] >= 640 and sizes[0][1] >= 400:
            desktop_w, desktop_h = sizes[0]
        else:
            desktop_w, desktop_h = C.WIDTH, C.HEIGHT + 120
        # Margen para el marco de Windows, la barra de título y la barra de tareas.
        usable_w = max(480, desktop_w - 80)
        usable_h = max(320, desktop_h - 120)
        scale = min(1.0, usable_w / C.WIDTH, usable_h / C.HEIGHT)
        return (
            max(480, min(usable_w, int(C.WIDTH * scale))),
            max(320, min(usable_h, int(C.HEIGHT * scale))),
        )

    @staticmethod
    def _to_logical_pos(pos, size) -> tuple[int, int]:
        """Convierte coordenadas de la ventana al lienzo lógico 1280x800."""
        width, height = size
        if width <= 0 or height <= 0:
            return (0, 0)
        return (
            int(round(pos[0] * C.WIDTH / width)),
            int(round(pos[1] * C.HEIGHT / height)),
        )

    def _scaled_event(self, event: pygame.event.Event) -> pygame.event.Event:
        """Reescribe posiciones de ratón para que los botones sigan clickables."""
        if event.type in {
            pygame.MOUSEMOTION,
            pygame.MOUSEBUTTONDOWN,
            pygame.MOUSEBUTTONUP,
        } and hasattr(event, "pos"):
            scaled = pygame.event.Event(event.type, dict(event.dict))
            scaled.pos = self._to_logical_pos(event.pos, self.screen.get_size())
            return scaled
        return event

    # -- Navegación ---------------------------------------------------------
    def change_scene(self, factory: Callable[[], object], fade: bool = True) -> None:
        if fade:
            self._pending = factory
            self._fade_dir = 1
        else:
            self.scene.on_close()
            self.scene = factory()  # type: ignore[assignment]
            self.scene.on_enter()
            self._fade_alpha = 0.0
            self._fade_dir = 0

    def go_auth(self, fade: bool = True) -> None:
        from .scenes.auth import AuthScene

        self.user = None
        self.change_scene(lambda: AuthScene(self), fade)

    def go_lobby(self, fade: bool = True) -> None:
        from .scenes.lobby import LobbyScene

        if self.user:
            self.user = self.db.get_user(self.user.get("username", ""))
        self.change_scene(lambda: LobbyScene(self), fade)

    def go_profile(self, fade: bool = True) -> None:
        from .scenes.profile import ProfileScene

        if self.user:
            self.user = self.db.get_user(self.user.get("username", ""))
        self.change_scene(lambda: ProfileScene(self), fade)

    def start_game(self, players: list, fade: bool = True) -> None:
        from .scenes.game_scene import GameScene

        self.change_scene(lambda: GameScene(self, players), fade)

    def show_results(self, session, fade: bool = True) -> None:
        from .scenes.results import ResultsScene

        self.change_scene(lambda: ResultsScene(self, session), fade)

    # -- Preferencias -------------------------------------------------------
    def toggle_sound(self) -> None:
        value = not self.audio.sound_enabled
        self.audio.set_sound_enabled(value)
        self.settings.set("sound", value)
        self.global_toast.show("Sonido activado" if value else "Sonido silenciado", C.CYAN, 1.6)

    def toggle_music(self) -> None:
        value = not self.audio.music_enabled
        self.audio.set_music_enabled(value)
        self.settings.set("music", value)
        self.global_toast.show("Música activada" if value else "Música silenciada", C.VIOLET, 1.6)

    def toggle_fullscreen(self) -> None:
        self.fullscreen = not self.fullscreen
        try:
            if self.fullscreen:
                self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            else:
                self.window_size = self._fit_window_size()
                self.screen = pygame.display.set_mode(
                    self.window_size, pygame.RESIZABLE
                )
        except Exception:
            self.fullscreen = False
            self.window_size = self._fit_window_size()
            self.screen = pygame.display.set_mode(
                self.window_size, pygame.RESIZABLE
            )
        self.global_toast.show(
            "Pantalla completa (F11 para volver)" if self.fullscreen else "Modo ventana",
            C.CYAN,
            1.6,
        )

    def refresh_user(self) -> None:
        if self.user:
            fresh = self.db.get_user(self.user.get("username", ""))
            if fresh:
                self.user = fresh

    # -- Ciclo principal ----------------------------------------------------
    def quit(self) -> None:
        try:
            self.scene.on_close()
        except Exception:
            pass
        self.db.save()
        self.audio.shutdown()
        self.running = False

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            self.quit()
            return
        if event.type == pygame.VIDEORESIZE and not self.fullscreen:
            self.window_size = (max(320, event.w), max(240, event.h))
            self.screen = pygame.display.set_mode(
                self.window_size, pygame.RESIZABLE
            )
            return
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_F11:
                self.toggle_fullscreen()
                return
            if event.key == pygame.K_F10:
                self.toggle_music()
                return
            if event.key == pygame.K_F9:
                self.toggle_sound()
                return
        if self._pending is not None:
            return
        self.scene.handle_event(self._scaled_event(event))

    def update(self, dt: float) -> None:
        self.time += dt
        self.mouse = self._to_logical_pos(
            pygame.mouse.get_pos(), self.screen.get_size()
        )
        # Transiciones.
        if self._pending is not None:
            self._fade_alpha = min(255, self._fade_alpha + dt * 1100)
            if self._fade_alpha >= 255:
                self.scene.on_close()
                self.scene = self._pending()  # type: ignore[assignment]
                self.scene.on_enter()
                self._pending = None
                self._fade_dir = -1
        elif self._fade_dir == -1:
            self._fade_alpha = max(0, self._fade_alpha - dt * 950)
            if self._fade_alpha <= 0:
                self._fade_dir = 0
        self.scene.update(dt)
        self.global_toast.update(dt)

    def draw(self) -> None:
        # Las escenas siguen dibujando en coordenadas fijas de 1280x800.
        self.scene.draw(self.canvas)
        if self._fade_alpha > 0:
            overlay = pygame.Surface(self.canvas.get_size(), pygame.SRCALPHA)
            overlay.fill((4, 7, 18, int(self._fade_alpha)))
            self.canvas.blit(overlay, (0, 0))
        self.global_toast.draw(self.canvas, self.fonts)

        window_size = self.screen.get_size()
        if window_size == self.logical_size:
            self.screen.blit(self.canvas, (0, 0))
        else:
            scaled = pygame.transform.smoothscale(self.canvas, window_size)
            self.screen.blit(scaled, (0, 0))
        pygame.display.flip()

    def run(self) -> None:
        while self.running:
            dt = min(0.05, self.clock.tick(C.FPS) / 1000.0)
            for event in pygame.event.get():
                self.handle_event(event)
            self.update(dt)
            self.draw()
        pygame.quit()


def run(headless: bool = False, db_path=None) -> None:
    app = App(headless=headless, db_path=db_path)
    app.run()
    if not headless:
        sys.exit(0)
