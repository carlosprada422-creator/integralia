"""Pantalla de resultados con clasificación, podio y revancha."""
from __future__ import annotations

import math
import random
from typing import TYPE_CHECKING

import pygame

from .. import config as C
from ..achievements import ACHIEVEMENTS
from ..assets import Backdrop, avatar_meta, avatar_surface, draw_logo_mark
from ..game import make_cpu, make_guest, player_from_user
from ..ui import Button, IconButton, ParticleSystem, Toast
from ..utils import (
    accuracy,
    clamp,
    draw_flame,
    draw_gradient_rect,
    draw_glow,
    draw_heart,
    draw_panel,
    draw_progress_bar,
    fit_text,
    format_duration,
    pulse,
)
from .base import Scene

if TYPE_CHECKING:  # pragma: no cover
    from ..app import App


class ResultsScene(Scene):
    def __init__(self, app: "App", session) -> None:
        super().__init__(app)
        self.session = session
        self.backdrop = Backdrop((C.WIDTH, C.HEIGHT), "results", seed=29)
        self.time = 0.0
        self.toast = Toast()
        self.particles = ParticleSystem(seed=31)
        self.confetti_timer = 0.0
        self.rng = random.Random(4)
        self.winner = session.winner or session.players[0]
        self.ranking = session.ranking()

        self.nav_lobby = Button(
            (250, 23, 88, 30), "LOBBY", kind="ghost", font_size=10, radius=9,
            callback=app.go_lobby,
        )
        self.nav_profile = Button(
            (346, 23, 86, 30), "PERFIL", kind="ghost", font_size=10, radius=9,
            callback=app.go_profile,
        )
        self.sound_btn = IconButton(
            (1108, 23, 32, 30), "◉", app.toggle_sound, tooltip="Sonido (F9)", size=14
        )
        self.music_btn = IconButton(
            (1148, 23, 32, 30), "♫", app.toggle_music, tooltip="Música (F10)", size=15
        )
        self.rematch_btn = Button(
            (732, 574, 486, 54), "REVANCHA INMEDIATA", kind="primary", font_size=14, icon="↻",
            callback=self.rematch,
        )
        self.lobby_btn = Button(
            (732, 640, 236, 46), "IR AL LOBBY", kind="ghost", font_size=11, icon="⌂",
            callback=app.go_lobby,
        )
        self.profile_btn = Button(
            (982, 640, 236, 46), "VER MI PERFIL", kind="ghost", font_size=11, icon="◆",
            callback=app.go_profile,
        )

    # -- Ciclo --------------------------------------------------------------
    def on_enter(self) -> None:
        self.app.refresh_user()
        self._celebrate()

    def _celebrate(self) -> None:
        self.particles.confetti(pygame.Rect(0, -60, C.WIDTH, 40), count=85)
        self.particles.burst(
            (C.WIDTH // 2, 250),
            (C.GOLD, C.CYAN, C.VIOLET, C.GREEN, C.PINK),
            count=60,
            speed=(120, 380),
            size=(2, 6),
            life=(0.7, 1.6),
        )

    # -- Entrada ------------------------------------------------------------
    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.app.go_lobby()
                return
            if event.key in {pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_r}:
                self.rematch()
                return
        if self.sound_btn.handle_event(event):
            return
        if self.music_btn.handle_event(event):
            return
        for button in (
            self.nav_lobby, self.nav_profile, self.rematch_btn,
            self.lobby_btn, self.profile_btn,
        ):
            if button.handle_event(event):
                return

    def update(self, dt: float) -> None:
        self.time += dt
        self.backdrop.update(dt)
        self.toast.update(dt)
        self.particles.update(dt)
        self.confetti_timer -= dt
        if self.confetti_timer <= 0 and self.time < 9:
            self.confetti_timer = 1.25
            self.particles.confetti(
                pygame.Rect(0, -50, C.WIDTH, 20), count=14
            )
        for button in (
            self.nav_lobby, self.nav_profile, self.rematch_btn,
            self.lobby_btn, self.profile_btn,
        ):
            button.update(self.app.mouse, dt)

    def rematch(self) -> None:
        players = []
        for index, player in enumerate(self.session.players):
            if player.is_cpu:
                cpu = make_cpu(index + 1, player.avatar, player.cpu_skill)
                cpu.name = player.name
                players.append(cpu)
            elif player.is_guest or not player.username:
                guest = make_guest(index + 1, player.avatar)
                guest.name = player.name
                players.append(guest)
            else:
                doc = self.app.db.get_user(player.username)
                if doc:
                    players.append(player_from_user(doc))
                else:
                    players.append(player)
        self.app.audio.play("start")
        self.app.start_game(players)

    # -- Dibujo -------------------------------------------------------------
    def draw(self, surface: pygame.Surface) -> None:
        self.backdrop.draw(surface)
        self._draw_header(surface)
        self._draw_title(surface)
        self._draw_winner(surface, pygame.Rect(40, 170, 520, 340))
        self._draw_ranking(surface, pygame.Rect(580, 170, 660, 340))
        self._draw_summary(surface, pygame.Rect(40, 530, 650, 226))
        self._draw_actions(surface, pygame.Rect(710, 530, 530, 226))
        self.particles.draw(surface)
        self.toast.draw(surface, self.app.fonts)

    def _draw_header(self, surface: pygame.Surface) -> None:
        header = pygame.Surface((C.WIDTH, C.HEADER_H), pygame.SRCALPHA)
        header.fill((8, 13, 29, 230))
        surface.blit(header, (0, 0))
        pygame.draw.line(surface, (35, 49, 88), (0, C.HEADER_H - 1), (C.WIDTH, C.HEADER_H - 1), 1)
        draw_logo_mark(surface, (46, 38), 34, time_s=self.time)
        self.app.fonts.draw(surface, "INTEGRALIA", 16, C.TEXT, (72, 22), "topleft", "black")
        self.app.fonts.draw(surface, "RESULTADOS", 7, C.GOLD, (74, 44), "topleft", "bold")
        for button in (self.nav_lobby, self.nav_profile):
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

    def _draw_title(self, surface: pygame.Surface) -> None:
        total = len(self.session.players)
        single = total == 1
        label = "TABLERO COMPLETADO" if single else "PARTIDA FINALIZADA"
        self.app.fonts.draw(surface, label, 9, C.GOLD, (40, 92), "topleft", "bold")
        title = (
            "Has llegado a la meta"
            if single and self.session.winner
            else "El tablero tiene un nuevo campeón"
        )
        self.app.fonts.draw(surface, title, 30, C.TEXT, (40, 108), "topleft", "black")
        turns = sum(p.turns for p in self.session.players)
        info = f"{format_duration(self.session.elapsed)}  ·  {turns} turnos  ·  {total} jugador{'es' if total != 1 else ''}"
        self.app.fonts.draw(surface, info, 11, C.MUTED, (1240, 122), "topright")

    # -- Podio --------------------------------------------------------------
    def _draw_rays(
        self, surface: pygame.Surface, center: tuple[float, float],
        radius: int, color: tuple[int, int, int],
    ) -> None:
        overlay = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
        for i in range(18):
            angle = self.time * 0.35 + i * math.tau / 18
            length = radius * (0.72 + 0.18 * math.sin(self.time * 1.6 + i))
            x1 = radius + math.cos(angle) * radius * 0.18
            y1 = radius + math.sin(angle) * radius * 0.18
            x2 = radius + math.cos(angle) * length
            y2 = radius + math.sin(angle) * length
            pygame.draw.line(
                overlay, (*color, 24 + int(12 * (0.5 + 0.5 * math.sin(self.time * 2 + i)))),
                (x1, y1), (x2, y2), 2,
            )
        surface.blit(overlay, (center[0] - radius, center[1] - radius))

    def _draw_winner(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        winner = self.winner
        meta = avatar_meta(winner.avatar)
        draw_panel(surface, rect, fill=(17, 26, 51), alpha=246, border=(*C.GOLD, 110), radius=20)
        draw_glow(surface, (rect.x + 100, rect.y + 120), 170, C.GOLD, 55)
        self._draw_rays(surface, (rect.x + 100, rect.y + 120), 108, C.GOLD)
        image = avatar_surface(winner.avatar, 118, True)
        surface.blit(image, image.get_rect(center=(rect.x + 100, rect.y + 120)))
        # Corona.
        self.app.fonts.draw(
            surface, "♛", 34, C.GOLD, (rect.x + 100, rect.y + 48), "center", "bold"
        )
        self.app.fonts.draw(
            surface, "CAMPEÓN" if len(self.session.players) > 1 else "META ALCANZADA",
            9, C.GOLD, (rect.x + 24, rect.y + 20), "topleft", "bold",
        )
        name = fit_text(winner.name, self.app.fonts.get(30, "black"), 300)
        self.app.fonts.draw(surface, name, 30, C.TEXT, (rect.x + 182, rect.y + 40), "topleft", "black")
        if winner.is_cpu:
            subtitle = f"Computadora · nivel {winner.cpu_level} · sin historial guardado."
        elif winner.username:
            subtitle = "Completó las 100 casillas del tablero."
        else:
            subtitle = "Jugador invitado · sin historial guardado."
        self.app.fonts.draw(surface, subtitle, 10, C.MUTED, (rect.x + 184, rect.y + 80))
        # Chip de casilla.
        chip_font = self.app.fonts.get(9, "bold")
        label = "CASILLA 100 / 100"
        chip = pygame.Rect(rect.x + 182, rect.y + 102, chip_font.size(label)[0] + 28, 26)
        draw_gradient_rect(surface, chip, (69, 56, 25), (43, 36, 20), 13)
        pygame.draw.rect(surface, (*C.GOLD, 120), chip, width=1, border_radius=13)
        self.app.fonts.draw(surface, label, 9, C.GOLD, chip.center, "center", "bold")
        # Métricas.
        metrics = [
            ("PUNTAJE", str(winner.score), C.GOLD),
            ("ACIERTOS", str(winner.correct), C.GREEN),
            ("FALLOS", str(winner.wrong), C.RED),
            ("PRECISIÓN", f"{winner.accuracy*100:.0f}%", C.CYAN),
            ("RACHA", str(winner.best_streak), C.PINK),
        ]
        x = rect.x + 24
        box_w = 86
        for label, value, color in metrics:
            box = pygame.Rect(x, rect.y + 184, box_w, 58)
            pygame.draw.rect(surface, (13, 20, 41), box, border_radius=10)
            pygame.draw.rect(surface, (35, 49, 88), box, width=1, border_radius=10)
            shown = fit_text(value, self.app.fonts.get(20, "black"), box_w - 16)
            self.app.fonts.draw(surface, shown, 20, color, (box.x + 10, box.y + 10), "topleft", "black")
            self.app.fonts.draw(surface, label, 7, C.DIM, (box.x + 10, box.y + 38), "topleft", "bold")
            x += box_w + 6
        # Progreso.
        self.app.fonts.draw(
            surface, "RECORRIDO COMPLETADO", 8, C.DIM,
            (rect.x + 24, rect.y + 262), "topleft", "bold",
        )
        draw_progress_bar(
            surface, pygame.Rect(rect.x + 24, rect.y + 280, rect.width - 48, 8),
            1.0, C.GOLD, bg=(28, 40, 75),
        )
        self.app.fonts.draw(
            surface,
            f"{format_duration(self.session.elapsed)} de partida · {winner.turns} respuestas · "
            f"mejor racha {winner.best_streak}",
            9, C.MUTED, (rect.x + 24, rect.y + 304),
        )

    def _draw_ranking(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        draw_panel(surface, rect, fill=(17, 26, 51), alpha=244, border=(43, 59, 102), radius=18)
        self.app.fonts.draw(
            surface, "CLASIFICACIÓN FINAL", 9, C.CYAN, (rect.x + 20, rect.y + 16), "topleft", "bold"
        )
        self.app.fonts.draw(
            surface, f"{len(self.ranking)} jugador{'es' if len(self.ranking) != 1 else ''}",
            9, C.DIM, (rect.right - 20, rect.y + 16), "topright",
        )
        headers = [
            ("JUGADOR", rect.x + 62),
            ("CASILLA", rect.right - 250),
            ("VIDAS", rect.right - 180),
            ("ACIERTOS", rect.right - 108),
            ("PREC.", rect.right - 26),
        ]
        for label, x in headers:
            anchor = "topright" if label in {"CASILLA", "VIDAS", "ACIERTOS", "PREC."} else "topleft"
            self.app.fonts.draw(
                surface, label, 7, C.DIM, (x, rect.y + 42), anchor, "bold"
            )
        y = rect.y + 58
        for index, player in enumerate(self.ranking, start=1):
            row = pygame.Rect(rect.x + 12, y, rect.width - 24, 62)
            is_winner = player is self.winner
            if is_winner:
                draw_glow(surface, (row.x + 30, row.centery), 70, C.GOLD, 42)
                pygame.draw.rect(surface, (35, 40, 40), row, border_radius=11)
                pygame.draw.rect(surface, (*C.GOLD, 110), row, width=1, border_radius=11)
            else:
                pygame.draw.rect(surface, (20, 30, 58), row, border_radius=11)
                pygame.draw.rect(surface, (36, 51, 92), row, width=1, border_radius=11)
            medal = [C.GOLD, (203, 214, 235), (205, 132, 78), C.DIM][min(index - 1, 3)]
            self.app.fonts.draw(
                surface, f"{index:02d}", 10, medal, (row.x + 12, row.centery), "midleft", "black"
            )
            image = avatar_surface(player.avatar, 38, is_winner)
            surface.blit(image, image.get_rect(center=(row.x + 50, row.centery)))
            name = fit_text(player.name, self.app.fonts.get(12, "bold"), 175)
            self.app.fonts.draw(
                surface, name, 12, C.TEXT if is_winner else C.TEXT_SOFT,
                (row.x + 76, row.y + 11), "topleft", "bold",
            )
            if is_winner:
                sub = "Campeón"
            elif player.is_cpu:
                sub = f"Computadora · {player.cpu_level}"
            elif player.username:
                sub = "Cuenta registrada"
            else:
                sub = "Invitado"
            self.app.fonts.draw(
                surface, sub, 8, C.GOLD if is_winner else C.DIM, (row.x + 76, row.y + 32)
            )
            self.app.fonts.draw(
                surface, str(player.position), 14, C.GOLD if is_winner else C.TEXT,
                (row.right - 250, row.centery), "midright", "black",
            )
            for i in range(min(player.lives, C.MAX_LIVES)):
                draw_heart(
                    surface, (row.right - 184 + i * 13, row.centery), 11, C.RED, True
                )
            if player.lives == 0:
                self.app.fonts.draw(
                    surface, "0", 10, C.DIM, (row.right - 184, row.centery), "midleft", "bold"
                )
            self.app.fonts.draw(
                surface, f"{player.score} pts · {player.correct}✓ {player.wrong}✗", 9, C.TEXT_SOFT,
                (row.right - 108, row.centery), "midright",
            )
            self.app.fonts.draw(
                surface, f"{player.accuracy*100:.0f}%", 11, C.GREEN if player.accuracy >= 0.6 else C.GOLD,
                (row.right - 14, row.centery), "midright", "bold",
            )
            y += 66

    # -- Resumen ------------------------------------------------------------
    def _draw_summary(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        draw_panel(surface, rect, fill=(17, 26, 51), alpha=242, border=(43, 59, 102), radius=18)
        self.app.fonts.draw(
            surface, "RESUMEN DE LA PARTIDA", 9, C.VIOLET, (rect.x + 20, rect.y + 16), "topleft", "bold"
        )
        players = self.session.players
        correct = sum(p.correct for p in players)
        wrong = sum(p.wrong for p in players)
        questions = correct + wrong
        total_score = sum(p.score for p in players)
        acc = accuracy(correct, wrong)
        items = [
            ("PUNTAJE TOTAL", str(total_score), C.GOLD),
            ("ACIERTOS", str(correct), C.GREEN),
            ("FALLOS", str(wrong), C.RED),
            ("PRECISIÓN", f"{acc*100:.0f}%", C.CYAN),
            ("PREGUNTAS", str(questions), C.VIOLET),
            ("DURACIÓN", format_duration(self.session.elapsed), C.MINT),
        ]
        for index, (label, value, color) in enumerate(items):
            row, col = divmod(index, 3)
            box = pygame.Rect(rect.x + 24 + col * 204, rect.y + 42 + row * 70, 190, 60)
            pygame.draw.rect(surface, (13, 20, 41), box, border_radius=10)
            pygame.draw.rect(surface, (35, 49, 88), box, width=1, border_radius=10)
            self.app.fonts.draw(surface, value, 24, color, (box.x + 12, box.y + 8), "topleft", "black")
            self.app.fonts.draw(surface, label, 7, C.DIM, (box.x + 12, box.y + 40), "topleft", "bold")
        self.app.fonts.draw(
            surface,
            "Las respuestas, rachas y partidas ya están guardadas en tu documento local.",
            9, C.DIM, (rect.x + 24, rect.bottom - 20), "bottomleft",
        )

    def _draw_actions(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        draw_panel(surface, rect, fill=(17, 26, 51), alpha=242, border=(43, 59, 102), radius=18)
        draw_glow(surface, (rect.centerx, rect.y + 60), 180, C.CYAN, 24)
        self.app.fonts.draw(
            surface, "SIGUIENTE MOVIMIENTO", 9, C.CYAN, (rect.x + 22, rect.y + 16), "topleft", "bold"
        )
        self.rematch_btn.rect = pygame.Rect(rect.x + 22, rect.y + 42, rect.width - 44, 54)
        self.lobby_btn.rect = pygame.Rect(rect.x + 22, rect.y + 110, (rect.width - 56) // 2, 46)
        self.profile_btn.rect = pygame.Rect(
            self.lobby_btn.rect.right + 12, rect.y + 110,
            (rect.width - 56) // 2, 46,
        )
        self.rematch_btn.draw(surface, self.app.fonts, self.app.mouse)
        self.lobby_btn.draw(surface, self.app.fonts, self.app.mouse)
        self.profile_btn.draw(surface, self.app.fonts, self.app.mouse)
        self.app.fonts.draw(
            surface, "Los mismos jugadores, un tablero nuevo. El progreso queda a salvo.",
            9, C.MUTED, (rect.x + 22, rect.y + 170),
        )
        self.app.fonts.draw(
            surface, "ENTER  revancha   ·   ESC  lobby", 8, C.DIM,
            (rect.x + 22, rect.bottom - 18), "bottomleft", "bold",
        )
        # Logros del usuario actual.
        user = self.app.user or {}
        unlocked = len(user.get("achievements", []) or [])
        self.app.fonts.draw(
            surface, f"LOGROS {unlocked}/{len(ACHIEVEMENTS)}", 8, C.GOLD,
            (rect.right - 22, rect.bottom - 18), "bottomright", "bold",
        )
