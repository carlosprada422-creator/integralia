"""Perfil del jugador: estadísticas, logros e historial."""
from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from .. import config as C
from ..achievements import ACHIEVEMENT_BY_ID, ACHIEVEMENTS
from ..assets import Backdrop, avatar_meta, avatar_surface, draw_logo_mark
from ..ui import Button, IconButton, Toast, draw_dim, draw_glow, draw_panel, draw_tooltip
from ..utils import (
    accuracy,
    clamp,
    draw_gradient_rect,
    draw_progress_bar,
    fit_text,
    format_date,
    format_duration,
    wrap_text,
)
from .base import Scene

if TYPE_CHECKING:  # pragma: no cover
    from ..app import App

LEVEL_TITLES = [
    "Aprendiz del área",
    "Explorador de curvas",
    "Analista de límites",
    "Integrador audaz",
    "Maestro del cálculo",
    "Leyenda integral",
]


class ProfileScene(Scene):
    def __init__(self, app: "App") -> None:
        super().__init__(app)
        self.backdrop = Backdrop((C.WIDTH, C.HEIGHT), "profile", seed=17)
        self.time = 0.0
        self.toast = Toast()
        self.overlay: str | None = None
        self.avatar_choice = (app.user or {}).get("avatar", C.AVATARS[0]["id"])

        self.nav_play = Button(
            (250, 23, 88, 30), "JUGAR", kind="ghost", font_size=10, radius=9,
            callback=app.go_lobby,
        )
        self.nav_profile = Button(
            (346, 23, 86, 30), "PERFIL", kind="primary", font_size=10, radius=9,
        )
        self.logout_btn = Button(
            (1188, 23, 60, 30), "SALIR", kind="ghost", font_size=9, radius=9,
            callback=app.go_auth,
        )
        self.sound_btn = IconButton(
            (1108, 23, 32, 30), "◉", app.toggle_sound, tooltip="Sonido (F9)", size=14
        )
        self.music_btn = IconButton(
            (1148, 23, 32, 30), "♫", app.toggle_music, tooltip="Música (F10)", size=15
        )
        self.play_btn = Button(
            (560, 240, 168, 40), "JUGAR AHORA", kind="primary", font_size=10, icon="▶",
            callback=app.go_lobby,
        )
        self.avatar_btn = Button(
            (736, 240, 124, 40), "PIEZA", kind="ghost", font_size=10, icon="◆",
            callback=self.open_avatar_overlay,
        )
        self.save_avatar_btn = Button(
            (740, 566, 140, 40), "GUARDAR", kind="primary", font_size=10,
            callback=self.save_avatar,
        )

    # -- Interacción --------------------------------------------------------
    def open_avatar_overlay(self) -> None:
        self.overlay = "avatar"
        self.avatar_choice = (self.app.user or {}).get("avatar", C.AVATARS[0]["id"])
        self.app.audio.play("click")

    def close_overlay(self) -> None:
        self.overlay = None
        self.app.audio.play("click")

    def save_avatar(self) -> None:
        user = self.app.user or {}
        username = user.get("username", "")
        if username and hasattr(self.app.db, "set_avatar"):
            self.app.db.set_avatar(username, self.avatar_choice)
        self.app.refresh_user()
        self.overlay = None
        self.toast.show("Pieza actualizada. Nos vemos en el tablero.", C.GREEN, 2.4)
        self.app.audio.play("start")

    def _avatar_rects(self) -> dict[str, pygame.Rect]:
        panel = self._avatar_panel()
        rects: dict[str, pygame.Rect] = {}
        for index, avatar in enumerate(C.AVATARS):
            row, col = divmod(index, 3)
            rect = pygame.Rect(panel.x + 55 + col * 145, panel.y + 108 + row * 138, 82, 82)
            rects[avatar["id"]] = rect
        return rects

    def _avatar_panel(self) -> pygame.Rect:
        return pygame.Rect(380, 150, 520, 490)

    def handle_event(self, event: pygame.event.Event) -> None:
        if self.overlay:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                self.close_overlay()
                return
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                panel = self._avatar_panel()
                if not panel.collidepoint(event.pos):
                    self.close_overlay()
                    return
                for avatar_id, rect in self._avatar_rects().items():
                    if rect.collidepoint(event.pos):
                        self.avatar_choice = avatar_id
                        self.app.audio.play("click")
                        return
            if self.save_avatar_btn.handle_event(event):
                return
            return

        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.app.go_lobby()
            return
        for button in (self.nav_play, self.nav_profile, self.logout_btn):
            if button.handle_event(event):
                return
        if self.sound_btn.handle_event(event):
            return
        if self.music_btn.handle_event(event):
            return
        if self.play_btn.handle_event(event):
            return
        if self.avatar_btn.handle_event(event):
            return

    def update(self, dt: float) -> None:
        self.time += dt
        self.backdrop.update(dt)
        self.toast.update(dt)
        for button in (
            self.nav_play, self.nav_profile, self.logout_btn, self.play_btn,
            self.avatar_btn, self.save_avatar_btn,
        ):
            button.update(self.app.mouse, dt)

    # -- Dibujo -------------------------------------------------------------
    def draw(self, surface: pygame.Surface) -> None:
        self.backdrop.draw(surface)
        self._draw_header(surface)
        user = self.app.user or {}
        self._draw_hero(surface, pygame.Rect(40, 110, 820, 190), user)
        self._draw_stats(surface, user)
        self._draw_activity(surface, pygame.Rect(40, 550, 820, 206), user)
        self._draw_achievements(surface, pygame.Rect(884, 110, 356, 390), user)
        self._draw_history(surface, pygame.Rect(884, 512, 356, 244), user)
        self.toast.draw(surface, self.app.fonts)
        if self.overlay:
            self._draw_avatar_overlay(surface)

    def _draw_header(self, surface: pygame.Surface) -> None:
        header = pygame.Surface((C.WIDTH, C.HEADER_H), pygame.SRCALPHA)
        header.fill((8, 13, 29, 228))
        surface.blit(header, (0, 0))
        pygame.draw.line(surface, (35, 49, 88), (0, C.HEADER_H - 1), (C.WIDTH, C.HEADER_H - 1), 1)
        draw_logo_mark(surface, (46, 38), 34, time_s=self.time)
        self.app.fonts.draw(surface, "INTEGRALIA", 16, C.TEXT, (72, 22), "topleft", "black")
        self.app.fonts.draw(surface, "TU RECORRIDO", 7, C.CYAN, (74, 44), "topleft", "bold")
        for button in (self.nav_play, self.nav_profile, self.logout_btn):
            button.draw(surface, self.app.fonts, self.app.mouse)
        user = self.app.user or {}
        chip = pygame.Rect(900, 16, 196, 44)
        draw_panel(surface, chip, fill=(17, 26, 52), alpha=235, border=(39, 55, 97), radius=12, shadow=False)
        image = avatar_surface(user.get("avatar", "nova"), 32)
        surface.blit(image, image.get_rect(center=(chip.x + 24, chip.centery)))
        self.app.fonts.draw(
            surface, fit_text(user.get("display_name", "Jugador"), self.app.fonts.get(12, "bold"), 118),
            12, C.TEXT, (chip.x + 46, chip.y + 7), "topleft", "bold",
        )
        self.app.fonts.draw(surface, "Sesión local", 9, C.DIM, (chip.x + 46, chip.y + 24))
        self.sound_btn.glyph = "◉" if self.app.audio.sound_enabled else "○"
        self.sound_btn.active = self.app.audio.sound_enabled
        self.music_btn.glyph = "♫" if self.app.audio.music_enabled else "♪"
        self.music_btn.active = self.app.audio.music_enabled
        self.sound_btn.draw(surface, self.app.fonts, self.app.mouse)
        self.music_btn.draw(surface, self.app.fonts, self.app.mouse)
        if self.sound_btn.hover:
            draw_tooltip(surface, self.app.fonts, "Activar / silenciar efectos (F9)", (1108, 56))
        if self.music_btn.hover:
            draw_tooltip(surface, self.app.fonts, "Activar / silenciar música (F10)", (1128, 56))

    def _draw_hero(self, surface: pygame.Surface, rect: pygame.Rect, user: dict) -> None:
        stats = user.get("stats", {})
        meta = avatar_meta(user.get("avatar", "nova"))
        draw_panel(surface, rect, fill=(17, 26, 51), alpha=244, border=(44, 61, 105), radius=20)
        draw_glow(surface, (rect.x + 10, rect.y + 20), 120, meta["color"], 25)
        image = avatar_surface(user.get("avatar", "nova"), 100, True)
        surface.blit(image, image.get_rect(center=(rect.x + 76, rect.y + 76)))
        name = user.get("display_name", user.get("username", "Jugador"))
        self.app.fonts.draw(
            surface, fit_text(name, self.app.fonts.get(30, "black"), 380),
            30, C.TEXT, (rect.x + 142, rect.y + 24), "topleft", "black",
        )
        self.app.fonts.draw(
            surface, f"@{user.get('username', 'jugador')}  ·  desde {format_date(user.get('created_at'))[:10]}",
            10, C.MUTED, (rect.x + 145, rect.y + 62),
        )
        # Nivel.
        correct = int(stats.get("correct", 0))
        level = min(6, 1 + correct // 12)
        title = LEVEL_TITLES[level - 1]
        chip_font = self.app.fonts.get(9, "bold")
        label = f"NIVEL {level} · {title.upper()}"
        chip = pygame.Rect(rect.x + 142, rect.y + 86, chip_font.size(label)[0] + 26, 24)
        draw_gradient_rect(surface, chip, (35, 52, 96), (25, 38, 72), 12)
        pygame.draw.rect(surface, (*meta["color"], 120), chip, width=1, border_radius=12)
        self.app.fonts.draw(surface, label, 9, meta["color"], chip.center, "center", "bold")
        # Barra de nivel.
        bar = pygame.Rect(rect.x + 142, rect.y + 120, 300, 6)
        draw_progress_bar(surface, bar, (correct % 12) / 12, meta["color"], bg=(28, 40, 75))
        self.app.fonts.draw(
            surface, f"{correct % 12}/12 respuestas para el siguiente nivel", 8, C.DIM,
            (rect.x + 142, rect.y + 130), "topleft",
        )
        self.app.fonts.draw(
            surface,
            f"{stats.get('questions', 0)} preguntas · {stats.get('correct', 0)} aciertos · "
            f"{stats.get('wrong', 0)} fallos",
            9, C.TEXT_SOFT, (rect.x + 142, rect.y + 150),
        )
        # Mejor casilla.
        best = int(stats.get("best_position", 1))
        self.app.fonts.draw(
            surface, "MEJOR CASILLA", 8, C.DIM, (rect.x + 620, rect.y + 22), "topleft", "bold"
        )
        self.app.fonts.draw(
            surface, str(best), 46, C.GOLD, (rect.x + 620, rect.y + 36), "topleft", "black"
        )
        self.app.fonts.draw(
            surface, "/100", 11, C.MUTED, (rect.x + 620 + self.app.fonts.size(str(best), 46, "black")[0] + 6, rect.y + 64), "topleft", "bold"
        )
        draw_progress_bar(
            surface, pygame.Rect(rect.x + 620, rect.y + 96, 172, 8),
            best / 100, C.GOLD, bg=(28, 40, 75),
        )
        self.app.fonts.draw(
            surface, f"{best}% del tablero completado", 8, C.DIM, (rect.x + 620, rect.y + 108), "topleft",
        )
        # Botones.
        self.play_btn.rect = pygame.Rect(rect.x + 520, rect.y + 134, 168, 40)
        self.avatar_btn.rect = pygame.Rect(rect.x + 696, rect.y + 134, 124, 40)
        self.play_btn.draw(surface, self.app.fonts, self.app.mouse)
        self.avatar_btn.draw(surface, self.app.fonts, self.app.mouse)

    def _draw_stats(self, surface: pygame.Surface, user: dict) -> None:
        stats = user.get("stats", {})
        acc = accuracy(stats.get("correct", 0), stats.get("wrong", 0))
        games = int(stats.get("games", 0))
        wins = int(stats.get("wins", 0))
        win_rate = wins / games * 100 if games else 0.0
        cards = [
            ("PARTIDAS", str(games), f"{wins} victorias", C.CYAN, "▣"),
            ("VICTORIAS", str(wins), f"{win_rate:.0f}% de partidas ganadas", C.GOLD, "★"),
            ("PRECISIÓN", f"{acc*100:.0f}%", f"{stats.get('correct', 0)} aciertos", C.GREEN, "✓"),
            ("MEJOR RACHA", str(stats.get("best_streak", 0)), "aciertos consecutivos", C.PINK, "✦"),
            ("PREGUNTAS", str(stats.get("questions", 0)), f"{stats.get('wrong', 0)} fallos", C.VIOLET, "∫"),
            ("TIEMPO", format_duration(stats.get("play_seconds", 0)), f"{stats.get('ladders', 0)} escaleras · {stats.get('slides', 0)} toboganes", C.MINT, "◷"),
        ]
        self.app.fonts.draw(
            surface, "ESTADÍSTICAS DE POR VIDA", 9, C.CYAN, (40, 318), "topleft", "bold"
        )
        self.app.fonts.draw(
            surface, "Cada respuesta cuenta y queda guardada en tu documento local.",
            10, C.DIM, (222, 317),
        )
        for index, (label, value, detail, color, glyph) in enumerate(cards):
            row, col = divmod(index, 3)
            rect = pygame.Rect(40 + col * 271, 338 + row * 102, 258, 92)
            draw_panel(surface, rect, fill=(18, 27, 53), alpha=240, border=(38, 54, 95), radius=14)
            pygame.draw.rect(surface, color, pygame.Rect(rect.x, rect.y + 14, 3, rect.height - 28), border_radius=2)
            self.app.fonts.draw(surface, value, 28, C.TEXT, (rect.x + 18, rect.y + 14), "topleft", "black")
            self.app.fonts.draw(surface, label, 8, C.DIM, (rect.x + 18, rect.y + 50), "topleft", "bold")
            self.app.fonts.draw(
                surface, fit_text(detail, self.app.fonts.get(8, "regular"), rect.width - 70),
                8, C.MUTED, (rect.x + 18, rect.y + 67), "topleft",
            )
            self.app.fonts.draw(surface, glyph, 22, color, (rect.right - 20, rect.y + 20), "topright", "bold")

    def _draw_activity(self, surface: pygame.Surface, rect: pygame.Rect, user: dict) -> None:
        draw_panel(surface, rect, fill=(17, 26, 51), alpha=242, border=(43, 59, 102), radius=18)
        self.app.fonts.draw(surface, "ACTIVIDAD RECIENTE", 9, C.VIOLET, (rect.x + 18, rect.y + 16), "topleft", "bold")
        history = user.get("history", [])[:10]
        self.app.fonts.draw(
            surface, f"{len(history)} partidas recientes · casilla final", 9, C.DIM,
            (rect.right - 18, rect.y + 16), "topright",
        )
        chart = pygame.Rect(rect.x + 24, rect.y + 46, rect.width - 48, 126)
        if not history:
            self.app.fonts.draw(surface, "Aún no hay actividad. Tu primera partida dibujará la primera barra.", 11, C.MUTED, chart.center, "center")
            return
        baseline = chart.bottom - 18
        pygame.draw.line(surface, (47, 64, 107), (chart.x, baseline), (chart.right, baseline), 1)
        ordered = list(reversed(history))
        count = len(ordered)
        slot = chart.width / 10
        for index, entry in enumerate(ordered):
            position = int(entry.get("position", 1))
            result = entry.get("result", "loss")
            color = C.GREEN if result == "win" else (C.GOLD if result == "abandoned" else C.RED)
            bar_w = 36
            x = chart.x + index * slot + (slot - bar_w) / 2
            height = max(8, int((chart.height - 34) * clamp(position / 100, 0, 1)))
            bar = pygame.Rect(int(x), baseline - height, bar_w, height)
            top = tuple(min(255, c + 35) for c in color)
            draw_gradient_rect(surface, bar, top, color, 6)
            self.app.fonts.draw(
                surface, str(position), 8, C.TEXT_SOFT, (bar.centerx, bar.y - 4), "midbottom", "bold"
            )
            self.app.fonts.draw(
                surface, f"{index + 1}", 7, C.DIM, (bar.centerx, baseline + 6), "midtop",
            )
        self.app.fonts.draw(surface, "CASILLA", 7, C.DIM, (chart.x, chart.bottom - 10), "topleft", "bold")
        # Leyenda.
        lx = chart.right - 222
        for label, color in (("Victoria", C.GREEN), ("Derrota", C.RED), ("Abandonada", C.GOLD)):
            pygame.draw.circle(surface, color, (lx, rect.y + 24), 3)
            self.app.fonts.draw(surface, label, 8, C.MUTED, (lx + 8, rect.y + 20))
            lx += self.app.fonts.size(label, 8)[0] + 26

    def _draw_achievements(self, surface: pygame.Surface, rect: pygame.Rect, user: dict) -> None:
        draw_panel(surface, rect, fill=(17, 26, 51), alpha=242, border=(43, 59, 102), radius=18)
        unlocked = set(user.get("achievements", []) or [])
        self.app.fonts.draw(surface, "LOGROS", 9, C.GOLD, (rect.x + 18, rect.y + 16), "topleft", "bold")
        count = len(unlocked)
        self.app.fonts.draw(
            surface, f"{count}/{len(ACHIEVEMENTS)}", 10, C.GOLD,
            (rect.right - 18, rect.y + 15), "topright", "bold",
        )
        draw_progress_bar(
            surface, pygame.Rect(rect.x + 18, rect.y + 34, rect.width - 36, 4),
            count / len(ACHIEVEMENTS), C.GOLD, bg=(29, 40, 75),
        )
        cell_w = 160
        cell_h = 50
        start_x = rect.x + 12
        start_y = rect.y + 48
        for index, achievement in enumerate(ACHIEVEMENTS):
            row, col = divmod(index, 2)
            cell = pygame.Rect(start_x + col * (cell_w + 8), start_y + row * (cell_h + 4), cell_w, cell_h)
            got = achievement["id"] in unlocked
            color = achievement["color"] if got else (67, 79, 109)
            pygame.draw.rect(surface, (20, 30, 58) if got else (14, 21, 42), cell, border_radius=9)
            pygame.draw.rect(
                surface, (*color, 100 if got else 45), cell, width=1, border_radius=9
            )
            self.app.fonts.draw(
                surface, achievement["icon"], 17, color,
                (cell.x + 16, cell.y + 15), "center", "bold",
            )
            title = fit_text(achievement["title"], self.app.fonts.get(9, "bold"), 108)
            self.app.fonts.draw(
                surface, title, 9, C.TEXT_SOFT if got else C.DIM,
                (cell.x + 32, cell.y + 6), "topleft", "bold",
            )
            desc = achievement["description"] if got else achievement["hint"]
            lines = wrap_text(desc, self.app.fonts.get(7, "regular"), 114)[:2]
            yy = cell.y + 21
            for line in lines:
                self.app.fonts.draw(
                    surface, line, 7, C.MUTED if got else (79, 91, 121),
                    (cell.x + 32, yy),
                )
                yy += 10
            if not got:
                self.app.fonts.draw(
                    surface, "·", 12, (88, 101, 133), (cell.right - 9, cell.y + 10), "topright", "bold"
                )

    def _draw_history(self, surface: pygame.Surface, rect: pygame.Rect, user: dict) -> None:
        draw_panel(surface, rect, fill=(17, 26, 51), alpha=242, border=(43, 59, 102), radius=18)
        self.app.fonts.draw(surface, "ÚLTIMAS PARTIDAS", 9, C.VIOLET, (rect.x + 18, rect.y + 16), "topleft", "bold")
        history = user.get("history", [])[:4]
        if not history:
            self.app.fonts.draw(
                surface, "Sin partidas todavía.", 10, C.MUTED,
                (rect.x + 18, rect.y + 45), "topleft",
            )
            self.app.fonts.draw(
                surface, "Juega desde el lobby para llenar tu historial.", 9, C.DIM,
                (rect.x + 18, rect.y + 62), "topleft",
            )
            return
        y = rect.y + 36
        for entry in history:
            result = entry.get("result", "loss")
            color = C.GREEN if result == "win" else (C.GOLD if result == "abandoned" else C.RED)
            label = "Victoria" if result == "win" else ("Abandonada" if result == "abandoned" else "Derrota")
            if entry.get("mode") == "cpu":
                label += " · CPU"
            row = pygame.Rect(rect.x + 12, y, rect.width - 24, 46)
            pygame.draw.rect(surface, (20, 30, 58), row, border_radius=9)
            pygame.draw.rect(surface, (*color, 70), row, width=1, border_radius=9)
            pygame.draw.circle(surface, color, (row.x + 16, row.y + 16), 4)
            self.app.fonts.draw(
                surface, label, 10, color, (row.x + 28, row.y + 8), "topleft", "bold"
            )
            self.app.fonts.draw(
                surface, format_date(entry.get("date"))[10:16], 8, C.DIM,
                (row.right - 10, row.y + 8), "topright",
            )
            self.app.fonts.draw(
                surface,
                f"Casilla {entry.get('position', 0)} · {entry.get('correct', 0)} ✓ · "
                f"{entry.get('wrong', 0)} ✗ · {format_duration(entry.get('duration', 0))}",
                8, C.MUTED, (row.x + 28, row.y + 26),
            )
            y += 51

    # -- Overlay de avatar ---------------------------------------------------
    def _draw_avatar_overlay(self, surface: pygame.Surface) -> None:
        draw_dim(surface, 180)
        panel = self._avatar_panel()
        draw_glow(surface, panel.center, 320, C.VIOLET, 55)
        draw_panel(
            surface, panel, fill=(15, 23, 47), alpha=252,
            border=(58, 78, 132), radius=22, shadow=True,
        )
        self.app.fonts.draw(
            surface, "TU PIEZA DE JUEGO", 9, C.CYAN, (panel.x + 34, panel.y + 26), "topleft", "bold"
        )
        self.app.fonts.draw(
            surface, "Elige un avatar", 26, C.TEXT, (panel.x + 34, panel.y + 44), "topleft", "black"
        )
        self.app.fonts.draw(
            surface, "Tu elección se guarda en tu cuenta local.", 10, C.MUTED,
            (panel.x + 34, panel.y + 80),
        )
        for avatar_id, rect in self._avatar_rects().items():
            meta = avatar_meta(avatar_id)
            selected = avatar_id == self.avatar_choice
            if selected:
                draw_glow(surface, rect.center, 55, meta["color"], 80)
                pygame.draw.rect(surface, meta["color"], rect.inflate(10, 10), width=2, border_radius=18)
            pygame.draw.rect(surface, (13, 21, 42), rect, border_radius=14)
            pygame.draw.rect(surface, (45, 61, 103), rect, width=1, border_radius=14)
            image = avatar_surface(avatar_id, 66, selected)
            surface.blit(image, image.get_rect(center=rect.center))
            self.app.fonts.draw(
                surface, meta["name"], 9, meta["color"] if selected else C.MUTED,
                (rect.centerx, rect.bottom + 12), "midtop", "bold",
            )
        self.save_avatar_btn.draw(surface, self.app.fonts, self.app.mouse)
        self.app.fonts.draw(
            surface, "ESC cancelar", 8, C.DIM,
            (panel.x + 34, panel.bottom - 30), "bottomleft",
        )
