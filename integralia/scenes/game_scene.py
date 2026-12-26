"""Pantalla de juego: dado, tablero, preguntas y resoluciones animadas."""
from __future__ import annotations

import math
import random
from typing import TYPE_CHECKING

import pygame

from .. import config as C
from ..achievements import sync as sync_achievements
from ..assets import Backdrop, avatar_meta, avatar_surface, draw_logo_mark
from ..board import KIND_COLORS, KIND_NAMES, BoardRenderer
from ..game import GameSession, Resolution
from ..questions import Question
from ..ui import FloatingTexts, IconButton, ParticleSystem, Toast, Button
from ..utils import (
    accuracy,
    clamp,
    draw_chip,
    draw_die,
    draw_flame,
    draw_gradient_rect,
    draw_glow,
    draw_heart,
    draw_panel,
    draw_progress_bar,
    ease_in_out_cubic,
    fit_text,
    format_duration,
    lerp,
    pulse,
    star_rating,
    wrap_text,
)
from .base import Scene

if TYPE_CHECKING:  # pragma: no cover
    from ..app import App

# Fases del turno.
ROLL = "roll"
DICE = "dice"
ADVANCE = "advance"
QUESTION = "question"
FEEDBACK = "feedback"
RESOLVE = "resolve"
HANDOFF = "handoff"
WON = "won"

KIND_ACCENT = {
    "multiple": C.CYAN,
    "graph": C.VIOLET,
    "reasoning": C.GOLD,
}

KIND_HELP = {
    "multiple": "Resuelve la integral y elige el valor exacto.",
    "graph": "Interpreta la región sombreada y calcula su área.",
    "reasoning": "Razona el procedimiento y elige la conclusión correcta.",
}


class GameScene(Scene):
    def __init__(self, app: "App", players: list) -> None:
        super().__init__(app)
        self.session = GameSession(players)
        self.backdrop = Backdrop((C.WIDTH, C.HEIGHT), "game", seed=12)
        self.board = BoardRenderer(self.session.board, app.fonts)
        self.time = 0.0
        self.toast = Toast()
        self.particles = ParticleSystem(seed=21)
        self.floaters = FloatingTexts()
        self.rng = random.Random(8)
        self._ai_key: tuple | None = None
        self._ai_timer = 0.0

        self.phase = ROLL
        self.status = "Lanza el dado para empezar el recorrido."
        self.dice_value = 1
        self.dice_display = 1
        self.dice_angle = 0.0
        self.roll_timer = 0.0
        self.roll_final = 1
        self.dice_tick = 0.0
        self.advance_from = 1.0
        self.advance_to = 1.0
        self.advance_t = 0.0
        self.advance_dur = 0.6
        self.step_marker = 1
        self.question: Question | None = None
        self.chosen: int | None = None
        self.correct_answer = False
        self.resolution: Resolution | None = None
        self.moves: list = []
        self.move_index = 0
        self.move_active = False
        self.move_from = 1.0
        self.move_to = 1.0
        self.move_t = 0.0
        self.move_dur = 0.6
        self.move_hold = 0.0
        self.move_action = None
        self.handoff_timer = 0.0
        self.win_timer = 0.0
        self.shake = 0.0
        self.flash_text = ""
        self.flash_color = C.CYAN
        self.flash_timer = 0.0
        self.display_positions: dict[str, float] = {
            p.id: float(p.position) for p in self.session.players
        }
        self.recorded = False
        self._leaving = False
        self.paused = False
        self.abandon_armed = False
        self._modal_base = pygame.Rect(150, 42, 980, 716)

        # Barra superior.
        self.pause_btn = Button(
            (1168, 23, 84, 30), "PAUSA", kind="ghost", font_size=9, radius=9,
            callback=self.open_pause,
        )
        self.sound_btn = IconButton(
            (1084, 23, 32, 30), "◉", self.app.toggle_sound, tooltip="Sonido (F9)", size=14
        )
        self.music_btn = IconButton(
            (1124, 23, 32, 30), "♫", self.app.toggle_music, tooltip="Música (F10)", size=15
        )

        # Panel del dado.
        self.roll_button = Button(
            (892, 448, 332, 50), "LANZAR DADO", kind="primary", font_size=13, icon="⚄",
            callback=self.roll,
        )
        self.continue_button = Button(
            (0, 0, 254, 50), "CONTINUAR", kind="primary", font_size=13, icon="→",
            callback=self.continue_feedback,
        )

        # Menú de pausa.
        self.resume_button = Button(
            (410, 430, 460, 50), "REANUDAR PARTIDA", kind="primary", font_size=13, icon="▶",
            callback=self.close_pause,
        )
        self.abandon_button = Button(
            (410, 492, 460, 50), "ABANDONAR PARTIDA", kind="danger", font_size=12,
            callback=self.abandon,
        )
        self.pause_sound = Button(
            (410, 558, 220, 40), "SONIDO: ON", kind="ghost", font_size=10,
            callback=self.app.toggle_sound,
        )
        self.pause_music = Button(
            (650, 558, 220, 40), "MÚSICA: ON", kind="ghost", font_size=10,
            callback=self.app.toggle_music,
        )
        self.pause_fullscreen = Button(
            (410, 612, 460, 38), "PANTALLA COMPLETA", kind="ghost", font_size=10, icon="⛶",
            callback=self.app.toggle_fullscreen,
        )

    # ------------------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------------------
    def on_close(self) -> None:
        self._record_match(abandoned=not self.session.finished)

    # ------------------------------------------------------------------
    # Utilidades de estado
    # ------------------------------------------------------------------
    @property
    def player(self):
        return self.session.current

    def _flash(self, text: str, color: tuple[int, int, int]) -> None:
        self.flash_text = text
        self.flash_color = color
        self.flash_timer = 1.5

    def _pos_view(self, player) -> float:
        return self.display_positions.get(player.id, float(player.position))

    def _tile_center(self, position: float) -> tuple[float, float]:
        return self.board.tile_center(position)

    def _render_players(self) -> list[dict]:
        return [
            {
                "id": p.id,
                "name": p.name,
                "avatar": p.avatar,
                "position": float(self.display_positions.get(p.id, p.position)),
            }
            for p in self.session.players
        ]

    # ------------------------------------------------------------------
    # Turno automático de la CPU
    # ------------------------------------------------------------------
    def _update_cpu(self, dt: float) -> None:
        player = self.player
        if not player.is_cpu or self.phase not in {ROLL, QUESTION, FEEDBACK}:
            self._ai_key = None
            return

        key = (player.id, self.phase, id(self.question) if self.question else 0)
        if key != self._ai_key:
            self._ai_key = key
            if self.phase == ROLL:
                self._ai_timer = 0.85 + self.rng.random() * 0.45
                self.status = f"{player.name} se prepara para lanzar el dado…"
            elif self.phase == QUESTION:
                self._ai_timer = 1.25 + self.rng.random() * 1.0
                self.status = f"{player.name} está pensando…"
            else:
                self._ai_timer = 2.7 + self.rng.random() * 0.8
                self.status = f"{player.name} revisa la explicación…"

        self._ai_timer -= dt
        if self._ai_timer > 0:
            return
        self._ai_key = None
        if self.phase == ROLL:
            self.roll()
        elif self.phase == QUESTION and self.question is not None:
            self.choose(self._cpu_answer(player, self.question))
        elif self.phase == FEEDBACK:
            self.continue_feedback()

    def _cpu_answer(self, player, question: Question) -> int:
        """La CPU acierta con una probabilidad que baja con la dificultad."""
        skill = clamp(player.cpu_skill - 0.07 * (question.difficulty - 1), 0.32, 0.92)
        if self.rng.random() <= skill:
            return question.correct_index
        wrong = [i for i in range(len(question.options)) if i != question.correct_index]
        return self.rng.choice(wrong) if wrong else question.correct_index

    # ------------------------------------------------------------------
    # Entrada
    # ------------------------------------------------------------------
    def handle_event(self, event: pygame.event.Event) -> None:
        if self.paused:
            self._handle_pause_event(event)
            return

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.open_pause()
                return
            if (
                self.phase == ROLL
                and not self.player.is_cpu
                and event.key in {pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER}
            ):
                self.roll()
                return
            if self.phase == QUESTION and not self.player.is_cpu and self.question is not None:
                key_map = {
                    pygame.K_1: 0, pygame.K_KP1: 0,
                    pygame.K_2: 1, pygame.K_KP2: 1,
                    pygame.K_3: 2, pygame.K_KP3: 2,
                    pygame.K_4: 3, pygame.K_KP4: 3,
                }
                if event.key in key_map:
                    self.choose(key_map[event.key])
                    return
            if self.phase == FEEDBACK and event.key in {
                pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER
            }:
                self.continue_feedback()
                return

        if self.phase not in {QUESTION, FEEDBACK}:
            if self.pause_btn.handle_event(event):
                return
            if self.sound_btn.handle_event(event):
                return
            if self.music_btn.handle_event(event):
                return

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.phase == QUESTION:
                if self.player.is_cpu:
                    return
                for index, rect in enumerate(self._option_rects()):
                    if rect.collidepoint(event.pos):
                        self.choose(index)
                        return
                return
            if self.phase == FEEDBACK:
                if self._continue_rect().collidepoint(event.pos):
                    self.continue_feedback()
                    return
                return
            if (
                self.phase == ROLL
                and not self.player.is_cpu
                and self.roll_button.rect.collidepoint(event.pos)
            ):
                self.roll()
                return

    def _handle_pause_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key in {pygame.K_ESCAPE, pygame.K_p}:
            self.close_pause()
            return
        for button in (
            self.resume_button, self.abandon_button, self.pause_sound,
            self.pause_music, self.pause_fullscreen,
        ):
            if button.handle_event(event):
                return

    def open_pause(self) -> None:
        if self.paused:
            return
        self.paused = True
        self.abandon_armed = False
        self.abandon_button.label = "ABANDONAR PARTIDA"
        self.app.audio.play("click")

    def close_pause(self) -> None:
        self.paused = False
        self.abandon_armed = False
        self.abandon_button.label = "ABANDONAR PARTIDA"
        self.app.audio.play("click")

    def abandon(self) -> None:
        if not self.abandon_armed:
            self.abandon_armed = True
            self.abandon_button.label = "¿CONFIRMAR SALIDA? PULSA OTRA VEZ"
            self.app.audio.play("click")
            return
        self.app.audio.play("click")
        self.app.go_lobby()

    # ------------------------------------------------------------------
    # Dado y avance
    # ------------------------------------------------------------------
    def roll(self) -> None:
        if self.phase != ROLL:
            return
        self.roll_final = self.session.roll_dice()
        self.roll_timer = 0.75
        self.dice_tick = 0.0
        self.phase = DICE
        self.status = "El dado rueda…"
        self.app.audio.play("dice")

    def _begin_advance(self) -> None:
        player = self.player
        target = self.session.target_after_roll(player, self.roll_final)
        self.advance_from = float(self.display_positions.get(player.id, player.position))
        self.advance_to = float(target)
        self.advance_t = 0.0
        distance = abs(self.advance_to - self.advance_from)
        self.advance_dur = clamp(0.34 + distance * 0.075, 0.4, 1.15)
        self.step_marker = int(round(self.advance_from))
        self.phase = ADVANCE
        self.status = f"Avanzas {self.roll_final} casilla{'s' if self.roll_final != 1 else ''}."
        self._flash(f"+{self.roll_final} · AVANZA", C.CYAN)

    def _ask_question(self) -> None:
        player = self.player
        self.question = self.session.make_question()
        self.chosen = None
        self.correct_answer = False
        self.phase = QUESTION
        self.status = f"Resuelve la pregunta de la casilla {player.position}."
        tile = self.session.tile_for(player)
        self.app.audio.play("challenge" if tile.kind == "challenge" else "click")

    # ------------------------------------------------------------------
    # Preguntas
    # ------------------------------------------------------------------
    def choose(self, index: int) -> None:
        if self.phase != QUESTION or self.question is None:
            return
        if not 0 <= index < len(self.question.options):
            return
        self.chosen = index
        self.correct_answer = index == self.question.correct_index
        self.phase = FEEDBACK
        self.shake = 1.0
        player = self.player
        pass_streak = player.streak + 1 if self.correct_answer else 0
        self.app.audio.play("correct" if self.correct_answer else "wrong")

        center = self._modal_rect().center
        if self.correct_answer:
            self.particles.burst(
                center, (C.GREEN, C.CYAN, C.GOLD, C.MINT), count=38,
                speed=(110, 330), size=(2, 5.2), life=(0.5, 1.2),
            )
        else:
            self.particles.burst(
                center, (C.RED, C.PINK, C.ORANGE), count=22,
                speed=(70, 220), size=(1.5, 4), life=(0.35, 0.85),
            )

        if player.username:
            self.app.db.record_answer(
                player.username, self.correct_answer, player.position, pass_streak
            )
            newly = sync_achievements(self.app.db, player.username)
            if newly:
                achievement = newly[0]
                self.toast.show(
                    f"Logro desbloqueado · {achievement['title']}",
                    achievement["color"],
                    2.8,
                )

        cx, cy = self._tile_center(self._pos_view(player))
        if self.correct_answer:
            self.floaters.add("+1 racha", (cx, cy - 30), C.GOLD, 15)
        else:
            self.floaters.add("−1 vida", (cx, cy - 30), C.RED, 15)
        self.status = "Revisa la explicación y continúa el turno."

    def continue_feedback(self) -> None:
        if self.phase != FEEDBACK or self.question is None:
            return
        resolution = self.session.resolve_answer(self.question, self.correct_answer)
        self.phase = RESOLVE
        self._begin_resolution(resolution)

    # ------------------------------------------------------------------
    # Resolución
    # ------------------------------------------------------------------
    def _begin_resolution(self, resolution: Resolution) -> None:
        self.resolution = resolution
        player = self.player
        self.display_positions[player.id] = float(resolution.start_position)
        self.moves = list(resolution.moves)
        self.move_index = 0
        self.move_active = False
        self.move_hold = 0.0
        self.move_action = None
        self.status = resolution.messages[0] if resolution.messages else "Resolviendo el turno…"

        cx, cy = self._tile_center(float(resolution.start_position))
        if resolution.lost_life and not resolution.lives_restored:
            self.app.audio.play("life")
            self.floaters.add("−1 vida", (cx, cy + 30), C.RED, 14)
        if resolution.lost_life:
            self.shake = 0.8
        if resolution.lives_restored:
            self.floaters.add("+1 vida", (cx, cy + 30), C.GREEN, 14)
        if resolution.extra_roll:
            self.floaters.add("TIRADA EXTRA", (cx, cy - 36), C.GOLD, 14)
        if resolution.streak_used:
            self.floaters.add("¡RACHA COMPLETA!", (cx, cy - 52), C.VIOLET, 15)
            self.app.audio.play("streak")

        for action in self.moves:
            if player.username and action.kind == "ladder":
                self.app.db.bump_stat(player.username, "ladders")
            elif player.username and action.kind in {"slide", "dynamic_slide"}:
                self.app.db.bump_stat(player.username, "slides")

        if self.moves:
            self._start_next_move()
        else:
            self.move_hold = 0.55

    def _start_next_move(self) -> None:
        if self.move_index >= len(self.moves):
            self._end_resolution()
            return
        action = self.moves[self.move_index]
        self.move_index += 1
        player = self.player
        self.move_action = action
        self.move_from = float(self.display_positions.get(player.id, player.position))
        self.move_to = float(action.target)
        self.move_t = 0.0
        distance = abs(self.move_to - self.move_from)
        self.move_dur = clamp(0.42 + distance * 0.06, 0.45, 1.55)
        self.move_active = True
        self.move_hold = 0.0
        self.status = action.detail or action.label
        self.app.audio.play(action.sound)

    def _end_resolution(self) -> None:
        resolution = self.resolution
        player = self.player
        for p in self.session.players:
            self.display_positions[p.id] = float(p.position)

        if player.username:
            self.app.db.update_run(
                player.username, player.position, player.lives, player.streak
            )
            newly = sync_achievements(self.app.db, player.username)
            if newly:
                achievement = newly[0]
                self.toast.show(
                    f"Logro desbloqueado · {achievement['title']}",
                    achievement["color"],
                    2.8,
                )

        if self.session.finished or (resolution is not None and resolution.won):
            self._start_win()
        elif resolution is not None and resolution.extra_roll:
            self._flash("TIRADA EXTRA", C.GOLD)
            self.phase = HANDOFF
            self.handoff_timer = 0.95
            self.status = "Tirada extra: vuelve a lanzar el dado."
            self.app.audio.play("reward")
        else:
            nxt = self.session.next_turn()
            color = avatar_meta(nxt.avatar)["color"]
            self._flash(f"TURNO DE {nxt.name.upper()}", color)
            self.phase = HANDOFF
            self.handoff_timer = 0.95
            self.status = f"Turno de {nxt.name}."

    def _start_win(self) -> None:
        if self.phase == WON or self._leaving:
            return
        winner = self.session.winner or self.player
        self.phase = WON
        self.win_timer = 1.7
        self.status = f"¡{winner.name} alcanza la casilla 100!"
        self._flash("META ALCANZADA", C.GOLD)
        self.app.audio.play("win")
        self.particles.confetti(pygame.Rect(C.BOARD_PANEL), count=95)
        self.particles.burst(
            (C.WIDTH // 2, C.HEIGHT // 2),
            (C.GOLD, C.CYAN, C.VIOLET, C.GREEN, C.PINK),
            count=55,
            speed=(150, 420),
            size=(2, 6),
        )
        self._record_match()

    # ------------------------------------------------------------------
    # Persistencia
    # ------------------------------------------------------------------
    def _record_match(self, abandoned: bool = False) -> None:
        if self.recorded:
            return
        self.recorded = True
        session = self.session
        players = session.players
        duration = session.elapsed
        ordered = sorted(
            players,
            key=lambda p: (p.position, p.lives, p.correct, -p.wrong),
            reverse=True,
        )
        winner = session.winner
        mode = "cpu" if any(p.is_cpu for p in players) else "local"
        for index, player in enumerate(ordered, start=1):
            if not player.username:
                continue
            if abandoned and not session.finished:
                result = "abandoned"
                rank = index
            else:
                result = "win" if player is winner else "loss"
                rank = player.rank or index
            self.app.db.record_match(
                player.username,
                result=result,
                rank=rank,
                position=player.position,
                correct=player.correct,
                wrong=player.wrong,
                duration=duration,
                players=len(players),
                mode=mode,
            )
            self.app.db.update_run(
                player.username, player.position, player.lives, player.streak
            )
            sync_achievements(self.app.db, player.username)

    # ------------------------------------------------------------------
    # Actualización
    # ------------------------------------------------------------------
    def update(self, dt: float) -> None:
        self.time += dt
        self.backdrop.update(dt)
        self.toast.update(dt)
        self.particles.update(dt)
        self.floaters.update(dt)
        self.shake = max(0.0, self.shake - dt * 3.2)
        self.flash_timer = max(0.0, self.flash_timer - dt)

        self.roll_button.enabled = (
            self.phase == ROLL and not self.paused and not self.player.is_cpu
        )
        self.roll_button.update(self.app.mouse, dt)
        self.pause_btn.update(self.app.mouse, dt)
        for button in (
            self.resume_button, self.abandon_button, self.pause_sound,
            self.pause_music, self.pause_fullscreen,
        ):
            button.update(self.app.mouse, dt)

        if self.paused:
            return

        self._update_cpu(dt)

        if self.phase == DICE:
            self.roll_timer -= dt
            self.dice_tick -= dt
            if self.dice_tick <= 0:
                self.dice_display = self.rng.randint(1, 6)
                self.dice_angle = self.rng.uniform(-14, 14)
                self.dice_tick = 0.065
            if self.roll_timer <= 0:
                self.dice_display = self.roll_final
                self.dice_value = self.roll_final
                self.dice_angle = 0.0
                self._begin_advance()

        elif self.phase == ADVANCE:
            self.advance_t = min(1.0, self.advance_t + dt / self.advance_dur)
            progress = ease_in_out_cubic(self.advance_t)
            player = self.player
            position = lerp(self.advance_from, self.advance_to, progress)
            self.display_positions[player.id] = position
            marker = int(round(position))
            if marker != self.step_marker:
                self.step_marker = marker
                self.app.audio.play("move", 0.55)
            if self.advance_t >= 1.0:
                self.display_positions[player.id] = self.advance_to
                self.session.move_player(player, int(self.advance_to))
                if self.session.finished:
                    self._start_win()
                else:
                    self._ask_question()

        elif self.phase == RESOLVE:
            player = self.player
            if self.move_active:
                self.move_t = min(1.0, self.move_t + dt / self.move_dur)
                progress = ease_in_out_cubic(self.move_t)
                self.display_positions[player.id] = lerp(
                    self.move_from, self.move_to, progress
                )
                if self.move_t >= 1.0:
                    self.display_positions[player.id] = self.move_to
                    self.move_active = False
                    self.move_hold = 0.3
                    action = self.move_action
                    if action is not None:
                        cx, cy = self._tile_center(self.move_to)
                        color = {
                            "ladder": C.MINT,
                            "slide": C.PINK,
                            "dynamic_slide": C.RED,
                            "streak": C.VIOLET,
                            "challenge": C.GOLD,
                        }.get(action.kind, C.CYAN)
                        self.floaters.add(action.label, (cx, cy - 26), color, 14)
                        self.particles.burst(
                            (cx, cy), (color, C.WHITE), count=14,
                            speed=(45, 160), size=(1.5, 3.4), life=(0.3, 0.8),
                        )
            else:
                self.move_hold -= dt
                if self.move_hold <= 0:
                    self._start_next_move()

        elif self.phase == HANDOFF:
            self.handoff_timer -= dt
            if self.handoff_timer <= 0:
                self.phase = ROLL
                if self.player.extra_roll:
                    self.status = "Tirada extra: lanza el dado otra vez."
                else:
                    self.status = f"Turno de {self.player.name}. Lanza el dado."

        elif self.phase == WON:
            self.win_timer -= dt
            if self.win_timer <= 0 and not self._leaving:
                self._leaving = True
                self.app.show_results(self.session)

    # ------------------------------------------------------------------
    # Dibujo
    # ------------------------------------------------------------------
    def draw(self, surface: pygame.Surface) -> None:
        self.backdrop.draw(surface)
        self._draw_header(surface)
        render_players = self._render_players()
        hover = self.phase not in {QUESTION, FEEDBACK, WON} and not self.paused
        self.board.draw(
            surface,
            self.time,
            render_players,
            active_id=self.player.id,
            mouse_local=self.app.mouse,
            hover_enabled=hover,
        )
        if self.phase == RESOLVE and self.move_active and self.move_action is not None:
            color = {
                "ladder": C.MINT,
                "slide": C.PINK,
                "dynamic_slide": C.RED,
                "streak": C.VIOLET,
                "challenge": C.GOLD,
            }.get(self.move_action.kind, C.CYAN)
            self.board.draw_dynamic_path(
                surface, self.move_from, self.move_to, color,
                self.move_t, self.time,
            )
        self._draw_sidebar(surface)
        self._draw_flash(surface)
        self.particles.draw(surface)
        self.floaters.draw(surface, self.app.fonts)

        if self.phase in {QUESTION, FEEDBACK}:
            self._draw_question_overlay(surface)
        if self.phase == WON:
            self._draw_win_banner(surface)
        if self.paused:
            self._draw_pause(surface)
        self.toast.draw(surface, self.app.fonts)

    # -- Cabecera --------------------------------------------------------
    def _draw_header(self, surface: pygame.Surface) -> None:
        header = pygame.Surface((C.WIDTH, C.HEADER_H), pygame.SRCALPHA)
        header.fill((8, 13, 29, 232))
        surface.blit(header, (0, 0))
        pygame.draw.line(surface, (35, 49, 88), (0, C.HEADER_H - 1), (C.WIDTH, C.HEADER_H - 1), 1)
        draw_logo_mark(surface, (46, 38), 34, time_s=self.time)
        self.app.fonts.draw(surface, "INTEGRALIA", 16, C.TEXT, (72, 22), "topleft", "black")
        self.app.fonts.draw(
            surface, "PARTIDA EN CURSO", 7, C.CYAN, (74, 44), "topleft", "bold"
        )
        # Información central.
        turn = self.session.turn_number + 1
        info = pygame.Rect(280, 22, 250, 32)
        draw_panel(
            surface, info, fill=(15, 24, 48), alpha=225, border=(38, 55, 97),
            radius=10, shadow=False,
        )
        self.app.fonts.draw(surface, f"TURNO {turn:02d}", 10, C.TEXT_SOFT, (info.x + 14, info.centery), "midleft", "bold")
        pygame.draw.line(surface, (46, 63, 108), (info.x + 98, info.y + 8), (info.x + 98, info.bottom - 8), 1)
        self.app.fonts.draw(
            surface, f"{len(self.session.players)} JUGADOR{'ES' if len(self.session.players) != 1 else ''}",
            9, C.MUTED, (info.x + 112, info.centery), "midleft", "semibold",
        )
        pygame.draw.line(surface, (46, 63, 108), (info.x + 196, info.y + 8), (info.x + 196, info.bottom - 8), 1)
        clock_color = C.GOLD if self.phase == WON else C.CYAN
        self.app.fonts.draw(
            surface, format_duration(self.session.elapsed), 11, clock_color,
            (info.right - 12, info.centery), "midright", "bold",
        )
        # Botones de sonido y pausa.
        self.sound_btn.glyph = "◉" if self.app.audio.sound_enabled else "○"
        self.sound_btn.active = self.app.audio.sound_enabled
        self.music_btn.glyph = "♫" if self.app.audio.music_enabled else "♪"
        self.music_btn.active = self.app.audio.music_enabled
        self.pause_btn.label = "PAUSA" if not self.paused else "PAUSA"
        self.sound_btn.draw(surface, self.app.fonts, self.app.mouse)
        self.music_btn.draw(surface, self.app.fonts, self.app.mouse)
        self.pause_btn.draw(surface, self.app.fonts, self.app.mouse)

    # -- Barra lateral ---------------------------------------------------
    def _draw_sidebar(self, surface: pygame.Surface) -> None:
        self._draw_current_card(surface, pygame.Rect(744, 92, 508, 214))
        self._draw_dice_card(surface, pygame.Rect(744, 318, 508, 208))
        self._draw_players_card(surface, pygame.Rect(744, 538, 508, 250))

    def _draw_current_card(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        player = self.player
        meta = avatar_meta(player.avatar)
        accent = meta["color"]
        draw_panel(surface, rect, fill=(17, 26, 51), alpha=242, border=(43, 59, 102), radius=18)
        draw_glow(surface, (rect.x + 54, rect.y + 58), 62, accent, 32)
        self.app.fonts.draw(surface, "TURNO ACTUAL", 8, accent, (rect.x + 18, rect.y + 14), "topleft", "bold")
        if player.is_cpu:
            corner = "COMPUTADORA"
        elif player.is_guest:
            corner = "INVITADO"
        else:
            corner = "TU FICHA"
        self.app.fonts.draw(
            surface, corner, 8, C.VIOLET if player.is_cpu else C.DIM,
            (rect.right - 18, rect.y + 14), "topright", "bold",
        )
        image = avatar_surface(player.avatar, 62, True)
        surface.blit(image, image.get_rect(center=(rect.x + 54, rect.y + 62)))
        name = fit_text(player.name, self.app.fonts.get(19, "black"), 240)
        self.app.fonts.draw(surface, name, 19, C.TEXT, (rect.x + 94, rect.y + 31), "topleft", "black")
        if player.is_cpu:
            role = f"Computadora · nivel {player.cpu_level}"
        elif player.username:
            role = "Cuenta local"
        else:
            role = "Jugador de la sesión"
        self.app.fonts.draw(
            surface, role, 9, C.VIOLET if player.is_cpu else C.DIM,
            (rect.x + 96, rect.y + 57),
        )
        position = int(round(self._pos_view(player)))
        self.app.fonts.draw(surface, f"{position}", 30, accent, (rect.right - 18, rect.y + 26), "topright", "black")
        self.app.fonts.draw(surface, "/ 100", 9, C.DIM, (rect.right - 18, rect.y + 62), "topright", "bold")

        pygame.draw.line(surface, (35, 50, 91), (rect.x + 18, rect.y + 96), (rect.right - 18, rect.y + 96), 1)
        # Vidas.
        self.app.fonts.draw(surface, "VIDAS", 8, C.DIM, (rect.x + 18, rect.y + 107), "topleft", "bold")
        for i in range(C.MAX_LIVES):
            filled = i < player.lives
            color = C.RED if filled else (83, 51, 67)
            draw_heart(surface, (rect.x + 84 + i * 24, rect.y + 112), 17, color, filled)
        self.app.fonts.draw(
            surface, f"{player.lives} / {C.MAX_LIVES}", 10,
            C.RED if player.lives <= 1 else C.TEXT_SOFT,
            (rect.right - 18, rect.y + 112), "midright", "bold",
        )
        # Racha.
        self.app.fonts.draw(surface, "RACHA", 8, C.DIM, (rect.x + 18, rect.y + 133), "topleft", "bold")
        for i in range(C.QUESTIONS_TO_STREAK):
            lit = i < player.streak
            color = C.GOLD if lit else (82, 68, 44)
            if lit:
                draw_glow(surface, (rect.x + 84 + i * 24, rect.y + 138), 14, C.GOLD, 38)
            draw_flame(surface, (rect.x + 84 + i * 24, rect.y + 138), 16, color)
        streak_text = f"{player.streak} / {C.QUESTIONS_TO_STREAK}"
        if player.streak >= C.QUESTIONS_TO_STREAK:
            streak_text = "¡LISTA!"
        self.app.fonts.draw(
            surface, streak_text, 10, C.GOLD if player.streak else C.MUTED,
            (rect.right - 18, rect.y + 138), "midright", "bold",
        )
        # Progreso.
        progress = clamp(position / C.BOARD_TILES, 0, 1)
        self.app.fonts.draw(surface, "PROGRESO DEL TABLERO", 8, C.DIM, (rect.x + 18, rect.y + 160), "topleft", "bold")
        self.app.fonts.draw(surface, f"{position}%", 9, accent, (rect.right - 18, rect.y + 159), "topright", "bold")
        draw_progress_bar(
            surface, pygame.Rect(rect.x + 18, rect.y + 180, rect.width - 36, 8),
            progress, accent, bg=(27, 39, 72),
        )
        self.app.fonts.draw(
            surface,
            f"Mejor racha {player.best_streak} · {player.correct} aciertos · {player.wrong} fallos",
            8, C.DIM, (rect.x + 18, rect.y + 196), "topleft",
        )

    def _draw_dice_card(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        draw_panel(surface, rect, fill=(17, 26, 51), alpha=242, border=(43, 59, 102), radius=18)
        extra = self.player.extra_roll
        self.app.fonts.draw(surface, "DADO", 8, C.CYAN, (rect.x + 18, rect.y + 14), "topleft", "bold")
        if extra:
            chip = pygame.Rect(rect.right - 118, rect.y + 10, 100, 22)
            draw_chip(
                surface, chip, "TIRADA EXTRA", self.app.fonts.get(8, "bold"),
                fg=C.GOLD, bg=(55, 43, 22), border=(123, 94, 39),
            )
        else:
            self.app.fonts.draw(
                surface, "D6", 8, C.DIM, (rect.right - 18, rect.y + 14), "topright", "bold"
            )
        die_rect = pygame.Rect(rect.x + 22, rect.y + 46, 108, 108)
        angle = self.dice_angle if self.phase == DICE else 0.0
        draw_die(surface, die_rect, self.dice_display, angle=angle, accent=C.CYAN)
        self.app.fonts.draw(
            surface, "DADO" if self.phase != DICE else "…", 8, C.DIM,
            (die_rect.centerx, die_rect.bottom + 9), "midtop", "bold",
        )
        # Estado.
        title = {
            ROLL: "Lanza el dado",
            DICE: "Rodando…",
            ADVANCE: "Avanzando",
            QUESTION: "Pregunta activa",
            FEEDBACK: "Revisa tu respuesta",
            RESOLVE: "Resolviendo casilla",
            HANDOFF: "Cambio de turno",
            WON: "Meta alcanzada",
        }.get(self.phase, "En juego")
        if self.player.is_cpu and self.phase in {ROLL, QUESTION, FEEDBACK}:
            title = "Turno de la CPU"
        self.app.fonts.draw(surface, title, 16, C.TEXT, (rect.x + 150, rect.y + 46), "topleft", "black")
        font = self.app.fonts.get(10, "regular")
        lines = wrap_text(self.status, font, 322)
        yy = rect.y + 72
        for line in lines[:2]:
            self.app.fonts.draw(surface, line, 10, C.MUTED, (rect.x + 150, yy))
            yy += 15
        # Botón.
        if self.phase == ROLL:
            label = "LA CPU LANZA…" if self.player.is_cpu else "LANZAR DADO  ·  ESPACIO"
            self.roll_button.kind = "ghost" if self.player.is_cpu else "primary"
        elif self.phase == DICE:
            label = "EL DADO RUEDA…"
            self.roll_button.kind = "ghost"
        elif self.phase == ADVANCE:
            label = "AVANZANDO…"
            self.roll_button.kind = "ghost"
        elif self.phase == QUESTION:
            label = "LA CPU RESPONDE…" if self.player.is_cpu else "RESPONDE LA PREGUNTA"
            self.roll_button.kind = "ghost"
        elif self.phase == FEEDBACK:
            label = "LA CPU REVISA…" if self.player.is_cpu else "REVISA Y CONTINÚA"
            self.roll_button.kind = "ghost"
        elif self.phase == WON:
            label = "¡META ALCANZADA!"
            self.roll_button.kind = "gold"
        else:
            label = "RESOLVIENDO…"
            self.roll_button.kind = "ghost"
        self.roll_button.label = label
        self.roll_button.rect = pygame.Rect(rect.x + 150, rect.y + 138, 338, 50)
        self.roll_button.draw(surface, self.app.fonts, self.app.mouse)
        # Pista inferior.
        hint = (
            "La CPU juega sola: observa su turno."
            if self.player.is_cpu and self.phase in {ROLL, QUESTION, FEEDBACK}
            else "Acierta para activar el efecto de la casilla."
        )
        self.app.fonts.draw(
            surface, hint, 8, C.DIM, (rect.x + 18, rect.bottom - 14), "bottomleft",
        )

    def _draw_players_card(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        draw_panel(surface, rect, fill=(17, 26, 51), alpha=242, border=(43, 59, 102), radius=18)
        self.app.fonts.draw(surface, "JUGADORES", 8, C.VIOLET, (rect.x + 18, rect.y + 14), "topleft", "bold")
        self.app.fonts.draw(
            surface, f"{len(self.session.players)} EN MESA", 8, C.DIM,
            (rect.right - 18, rect.y + 14), "topright", "bold",
        )
        y = rect.y + 34
        for player in self.session.players:
            row = pygame.Rect(rect.x + 12, y, rect.width - 24, 40)
            active = player.id == self.player.id
            if active:
                pygame.draw.rect(surface, (25, 40, 77), row, border_radius=9)
                pygame.draw.rect(surface, (57, 88, 145), row, width=1, border_radius=9)
            image = avatar_surface(player.avatar, 26, active)
            surface.blit(image, image.get_rect(center=(row.x + 22, row.centery)))
            name = fit_text(
                player.name, self.app.fonts.get(10, "bold"), 190
            )
            self.app.fonts.draw(
                surface, name, 10, C.TEXT if active else C.TEXT_SOFT,
                (row.x + 42, row.y + 6), "topleft", "bold",
            )
            pos = int(round(self._pos_view(player)))
            self.app.fonts.draw(
                surface,
                f"Casilla {pos} · {player.score} pts · {player.correct}✓ {player.wrong}✗",
                8, C.MUTED, (row.x + 42, row.y + 22),
            )
            # Vidas mini.
            for i in range(min(player.lives, C.MAX_LIVES)):
                draw_heart(
                    surface, (row.right - 14 - i * 13, row.centery), 11, C.RED, True
                )
            if player.streak >= 2:
                draw_flame(surface, (row.right - 84, row.centery), 13, C.GOLD)
            y += 44
        # Estado inferior.
        pygame.draw.line(surface, (35, 50, 91), (rect.x + 18, rect.bottom - 34), (rect.right - 18, rect.bottom - 34), 1)
        self.app.fonts.draw(
            surface,
            fit_text(self.status, self.app.fonts.get(9, "regular"), rect.width - 36),
            9, C.MUTED, (rect.x + 18, rect.bottom - 20), "bottomleft",
        )

    # -- Aviso de turno --------------------------------------------------
    def _draw_flash(self, surface: pygame.Surface) -> None:
        if self.flash_timer <= 0 or not self.flash_text:
            return
        alpha = int(255 * min(1.0, self.flash_timer / 0.4))
        font = self.app.fonts.get(12, "bold")
        text = self.flash_text
        width = font.size(text)[0] + 44
        rect = pygame.Rect(0, 0, width, 36)
        rect.center = (self.board.panel.centerx, self.board.panel.y + 34)
        panel = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(panel, (11, 18, 39, min(230, alpha)), panel.get_rect(), border_radius=18)
        pygame.draw.rect(panel, (*self.flash_color, min(190, alpha)), panel.get_rect(), width=1, border_radius=18)
        surface.blit(panel, rect.topleft)
        self.app.fonts.draw(
            surface, text, 12, self.flash_color, rect.center, "center", "bold", alpha=alpha
        )

    # -- Modal de pregunta ----------------------------------------------
    def _modal_rect(self) -> pygame.Rect:
        offset = int(math.sin(self.time * 52) * 6 * self.shake)
        return self._modal_base.move(offset, 0)

    def _option_rects(self) -> list[pygame.Rect]:
        rect = self._modal_rect()
        x = rect.x + 40
        top = rect.y + 436
        width = 442
        height = 92
        gap = 16
        result: list[pygame.Rect] = []
        for index in range(4):
            row, col = divmod(index, 2)
            result.append(
                pygame.Rect(
                    x + col * (width + gap),
                    top + row * (height + 14),
                    width,
                    height,
                )
            )
        return result

    def _continue_rect(self) -> pygame.Rect:
        rect = self._modal_rect()
        return pygame.Rect(rect.right - 294, rect.y + 566, 254, 50)

    def _draw_question_overlay(self, surface: pygame.Surface) -> None:
        dim = pygame.Surface((C.WIDTH, C.HEIGHT), pygame.SRCALPHA)
        dim.fill((3, 6, 16, 165))
        surface.blit(dim, (0, 0))
        rect = self._modal_rect()
        question = self.question
        if question is None:
            return
        accent = KIND_ACCENT.get(question.kind, C.CYAN)
        draw_glow(surface, rect.center, 420, accent, 48)
        draw_panel(
            surface, rect, fill=(15, 23, 47), alpha=252,
            border=(58, 78, 132), radius=24, shadow=True,
        )
        gradient = pygame.Rect(rect.x + 24, rect.y, rect.width - 48, 3)
        draw_gradient_rect(surface, gradient, accent, C.VIOLET, 2)
        if self.phase == FEEDBACK:
            self._draw_feedback(surface, rect, question, accent)
        else:
            self._draw_question(surface, rect, question, accent)

    def _draw_question(
        self, surface: pygame.Surface, rect: pygame.Rect, question: Question,
        accent: tuple[int, int, int],
    ) -> None:
        player = self.player
        x = rect.x + 40
        width = rect.width - 80
        tile = self.session.tile_for(player)
        tile_color = KIND_COLORS.get(tile.kind, C.CYAN)
        # Cabecera del modal.
        self.app.fonts.draw(
            surface, "PREGUNTA DE CÁLCULO", 8, accent, (x, rect.y + 22), "topleft", "bold"
        )
        self.app.fonts.draw(
            surface, question.kind_label, 11, C.TEXT_SOFT, (x, rect.y + 38), "topleft", "semibold"
        )
        # Chip de casilla.
        tile_text = f"CASILLA {player.position} · {tile.name.upper()}"
        chip_font = self.app.fonts.get(8, "bold")
        chip = pygame.Rect(x + 210, rect.y + 28, chip_font.size(tile_text)[0] + 28, 24)
        draw_chip(
            surface, chip, tile_text, chip_font,
            fg=tile_color, bg=(25, 34, 63), border=(*tile_color, 90),
        )
        # Dificultad y tema.
        self.app.fonts.draw(
            surface, f"DIFICULTAD {star_rating(question.difficulty)}", 8, C.DIM,
            (rect.right - 40, rect.y + 23), "topright", "bold",
        )
        self.app.fonts.draw(
            surface, fit_text(question.topic, self.app.fonts.get(9, "semibold"), 300),
            9, C.MUTED, (rect.right - 40, rect.y + 40), "topright", "semibold",
        )

        # Enunciado.
        prompt_font, prompt_size, prompt_lines = self._fit_prompt(
            question.prompt, width, 3, (21, 19, 17, 15)
        )
        y = rect.y + 82
        for line in prompt_lines:
            self.app.fonts.draw(
                surface, line, prompt_size, C.TEXT, (x, y), "topleft", "semibold"
            )
            y += prompt_size + 6

        # Zona visual.
        if question.plot is not None:
            from ..plotting import draw_plot

            plot_rect = pygame.Rect(x, rect.y + 176, 430, 246)
            draw_plot(surface, plot_rect, question.plot, self.app.fonts, self.time)
            hint = pygame.Rect(x + 446, rect.y + 176, 454, 246)
            self._draw_hint_panel(surface, hint, question, accent, tile_color, tile)
        else:
            hint = pygame.Rect(x, rect.y + 192, width, 218)
            self._draw_hint_panel(surface, hint, question, accent, tile_color, tile)

        # Opciones.
        for index, option_rect in enumerate(self._option_rects()):
            self._draw_option(surface, option_rect, index, question, accent)

        # Pie.
        self.app.fonts.draw(
            surface, "LA CPU RESPONDE" if player.is_cpu else "1–4  RESPONDER",
            8, C.VIOLET if player.is_cpu else C.DIM,
            (x, rect.bottom - 32), "bottomleft", "bold",
        )
        self.app.fonts.draw(
            surface, "ESC  PAUSA", 8, C.DIM, (rect.right - 40, rect.bottom - 32),
            "bottomright", "bold",
        )

    def _draw_hint_panel(
        self, surface: pygame.Surface, rect: pygame.Rect, question: Question,
        accent: tuple[int, int, int], tile_color: tuple[int, int, int], tile,
    ) -> None:
        draw_panel(
            surface, rect, fill=(12, 20, 42), alpha=235,
            border=(42, 59, 102), radius=15, shadow=False,
        )
        if question.plot is not None:
            self.app.fonts.draw(surface, "INTERPRETA LA GRÁFICA", 8, C.VIOLET, (rect.x + 20, rect.y + 16), "topleft", "bold")
            self.app.fonts.draw(surface, "ÁREA SOMBREADA", 12, C.TEXT, (rect.x + 20, rect.y + 34), "topleft", "black")
            body = (
                "La región coloreada representa la integral definida entre los "
                "límites marcados. Compara la curva con el eje x y elige el área."
            )
            yy = rect.y + 62
            for line in wrap_text(body, self.app.fonts.get(10, "regular"), rect.width - 40)[:4]:
                self.app.fonts.draw(surface, line, 10, C.MUTED, (rect.x + 20, yy))
                yy += 16
        else:
            draw_glow(surface, (rect.x + 68, rect.centery - 18), 48, accent, 45)
            self.app.fonts.draw(
                surface, "∫", 58, accent, (rect.x + 68, rect.centery - 20), "center", "regular", math=True
            )
            self.app.fonts.draw(surface, "ELIGE LA RESPUESTA CORRECTA", 8, accent, (rect.x + 126, rect.y + 30), "topleft", "bold")
            self.app.fonts.draw(
                surface, question.kind_label, 15, C.TEXT, (rect.x + 126, rect.y + 48), "topleft", "black"
            )
            body = KIND_HELP.get(question.kind, KIND_HELP["multiple"])
            yy = rect.y + 78
            for line in wrap_text(body, self.app.fonts.get(10, "regular"), rect.width - 156)[:3]:
                self.app.fonts.draw(surface, line, 10, C.MUTED, (rect.x + 126, yy))
                yy += 16
        # Regla de la casilla.
        pygame.draw.line(surface, (36, 52, 92), (rect.x + 20, rect.bottom - 48), (rect.right - 20, rect.bottom - 48), 1)
        self.app.fonts.draw(surface, "EFECTO DE LA CASILLA", 7, tile_color, (rect.x + 20, rect.bottom - 40), "topleft", "bold")
        self.app.fonts.draw(
            surface,
            fit_text(self.session.board.tile_rule(tile.position), self.app.fonts.get(9, "regular"), rect.width - 40),
            9, C.MUTED, (rect.x + 20, rect.bottom - 25), "topleft",
        )

    def _draw_option(
        self, surface: pygame.Surface, rect: pygame.Rect, index: int,
        question: Question, accent: tuple[int, int, int],
    ) -> None:
        hovered = (
            self.phase == QUESTION
            and not self.player.is_cpu
            and rect.collidepoint(self.app.mouse)
            and not self.paused
        )
        if hovered:
            draw_glow(surface, rect.center, 130, accent, 34)
        fill = (28, 42, 82) if hovered else (20, 30, 59)
        border = accent if hovered else (46, 63, 108)
        draw_panel(
            surface, rect, fill=fill, alpha=245, border=border, radius=14, shadow=False,
        )
        letter = "ABCD"[index]
        circle = (rect.x + 32, rect.centery)
        pygame.draw.circle(surface, (33, 49, 91) if not hovered else (51, 77, 137), circle, 17)
        pygame.draw.circle(surface, accent if hovered else (84, 108, 166), circle, 17, 1)
        self.app.fonts.draw(
            surface, letter, 12, C.WHITE if hovered else C.TEXT_SOFT, circle, "center", "black"
        )
        option = question.options[index]
        size = 21 if len(option) <= 12 else (18 if len(option) <= 24 else 15)
        font = self.app.fonts.get(size, "semibold")
        lines = wrap_text(option, font, rect.width - 96)
        if len(lines) > 2:
            lines = lines[:2]
            lines[-1] = fit_text(lines[-1] + " …", font, rect.width - 96)
        line_h = font.get_linesize() + 2
        total = line_h * len(lines)
        yy = rect.centery - total // 2 + 1
        for line in lines:
            self.app.fonts.draw(
                surface, line, size, C.TEXT, (rect.x + 60, yy), "topleft", "semibold"
            )
            yy += line_h
        # Tecla numérica.
        key_rect = pygame.Rect(rect.right - 30, rect.y + 9, 20, 19)
        pygame.draw.rect(surface, (16, 25, 49), key_rect, border_radius=6)
        pygame.draw.rect(surface, (45, 62, 105), key_rect, width=1, border_radius=6)
        self.app.fonts.draw(
            surface, str(index + 1), 9, C.MUTED, key_rect.center, "center", "bold"
        )

    def _draw_feedback(
        self, surface: pygame.Surface, rect: pygame.Rect, question: Question,
        accent: tuple[int, int, int],
    ) -> None:
        chosen = self.chosen if self.chosen is not None else 0
        correct = self.correct_answer
        color = C.GREEN if correct else C.RED
        x = rect.x + 40
        width = rect.width - 80
        self.app.fonts.draw(
            surface, "RETROALIMENTACIÓN · CPU" if self.player.is_cpu else "RETROALIMENTACIÓN",
            8, C.VIOLET if self.player.is_cpu else color,
            (x, rect.y + 22), "topleft", "bold",
        )
        self.app.fonts.draw(
            surface, question.kind_label, 10, C.MUTED, (x, rect.y + 38), "topleft", "semibold"
        )
        self.app.fonts.draw(
            surface, f"DIFICULTAD {star_rating(question.difficulty)}", 8, C.DIM,
            (rect.right - 40, rect.y + 23), "topright", "bold",
        )
        # Enunciado compacto.
        prompt_font, prompt_size, prompt_lines = self._fit_prompt(question.prompt, width, 2, (15, 14, 13))
        y = rect.y + 60
        for line in prompt_lines:
            self.app.fonts.draw(surface, line, prompt_size, C.MUTED, (x, y), "topleft")
            y += prompt_size + 4

        # Tarjeta de resultado.
        result = pygame.Rect(x, rect.y + 122, width, 96)
        draw_panel(
            surface, result, fill=(16, 27, 49), alpha=248,
            border=(*color, 150), radius=16, shadow=False,
        )
        pygame.draw.rect(surface, color, pygame.Rect(result.x, result.y + 10, 4, result.height - 20), border_radius=2)
        icon_center = (result.x + 46, result.centery)
        pygame.draw.circle(surface, (24, 58, 49) if correct else (66, 30, 42), icon_center, 25)
        pygame.draw.circle(surface, color, icon_center, 25, 1)
        self.app.fonts.draw(
            surface, "✓" if correct else "✕", 24, color, icon_center, "center", "bold"
        )
        title = "¡Correcto!" if correct else "Casi lo tienes"
        self.app.fonts.draw(surface, title, 24, C.TEXT, (result.x + 86, result.y + 20), "topleft", "black")
        if correct:
            subtitle = f"Respuesta correcta: {question.correct_option}"
        elif self.player.is_cpu:
            subtitle = (
                f"La CPU eligió: {question.options[chosen]}   ·   "
                f"Correcta: {question.correct_option}"
            )
        else:
            subtitle = f"Tu respuesta: {question.options[chosen]}   ·   Correcta: {question.correct_option}"
        self.app.fonts.draw(
            surface, fit_text(subtitle, self.app.fonts.get(11, "semibold"), result.width - 330),
            11, color if not correct else C.GREEN, (result.x + 88, result.y + 53), "topleft", "semibold",
        )
        # Chip lateral.
        chip_text = "+1 RACHA" if correct else "−1 VIDA"
        chip_color = C.GOLD if correct else C.RED
        chip_font = self.app.fonts.get(9, "bold")
        chip = pygame.Rect(
            result.right - chip_font.size(chip_text)[0] - 42,
            result.y + 34, chip_font.size(chip_text)[0] + 28, 28,
        )
        draw_chip(
            surface, chip, chip_text, chip_font,
            fg=chip_color, bg=(31, 35, 48), border=(*chip_color, 90),
        )

        # Explicación.
        panel = pygame.Rect(x, rect.y + 234, width, 318)
        draw_panel(
            surface, panel, fill=(12, 20, 41), alpha=240,
            border=(42, 58, 100), radius=16, shadow=False,
        )
        self.app.fonts.draw(
            surface, "PROCEDIMIENTO", 8, C.CYAN, (panel.x + 22, panel.y + 18), "topleft", "bold"
        )
        body_font = self.app.fonts.get(13, "regular")
        lines = wrap_text(question.explanation, body_font, panel.width - 44)
        if len(lines) > 8:
            body_font = self.app.fonts.get(11, "regular")
            lines = wrap_text(question.explanation, body_font, panel.width - 44)
        yy = panel.y + 42
        for line in lines[:9]:
            self.app.fonts.draw(surface, line, body_font.get_height() - 3, C.TEXT_SOFT, (panel.x + 22, yy))
            yy += body_font.get_linesize()
        # Efecto de casilla.
        pygame.draw.line(
            surface, (36, 52, 92), (panel.x + 22, panel.bottom - 54),
            (panel.right - 22, panel.bottom - 54), 1,
        )
        tile = self.session.tile_for(self.player)
        tile_color = KIND_COLORS.get(tile.kind, C.CYAN)
        self.app.fonts.draw(
            surface, f"CASILLA {tile.position} · {tile.name.upper()}", 8, tile_color,
            (panel.x + 22, panel.bottom - 44), "topleft", "bold",
        )
        self.app.fonts.draw(
            surface,
            fit_text(self.session.board.tile_rule(tile.position), self.app.fonts.get(9, "regular"), panel.width - 44),
            9, C.MUTED, (panel.x + 22, panel.bottom - 28), "topleft",
        )

        # Botón continuar.
        self.continue_button.rect = self._continue_rect()
        self.continue_button.label = "CONTINUAR" if correct else "VER CONSECUENCIAS"
        self.continue_button.kind = "primary" if correct else "ghost"
        self.continue_button.draw(surface, self.app.fonts, self.app.mouse)
        self.app.fonts.draw(
            surface, "ENTER  CONTINUAR", 8, C.DIM,
            (x, rect.bottom - 32), "bottomleft", "bold",
        )
        self.app.fonts.draw(
            surface, "ESC  PAUSA", 8, C.DIM,
            (rect.right - 40, rect.bottom - 32), "bottomright", "bold",
        )

    def _fit_prompt(
        self, text: str, width: int, max_lines: int,
        sizes: tuple[int, ...],
    ) -> tuple[pygame.font.Font, int, list[str]]:
        for size in sizes:
            font = self.app.fonts.get(size, "semibold")
            lines = wrap_text(text, font, width)
            if len(lines) <= max_lines:
                return font, size, lines
        size = sizes[-1]
        font = self.app.fonts.get(size, "semibold")
        lines = wrap_text(text, font, width)[:max_lines]
        if lines:
            lines[-1] = fit_text(lines[-1] + " …", font, width)
        return font, size, lines

    # -- Victoria --------------------------------------------------------
    def _draw_win_banner(self, surface: pygame.Surface) -> None:
        winner = self.session.winner or self.player
        meta = avatar_meta(winner.avatar)
        panel = pygame.Rect(0, 0, 430, 188)
        panel.center = (C.WIDTH // 2, C.HEIGHT // 2 + 20)
        draw_glow(surface, panel.center, 260, C.GOLD, 80)
        draw_panel(
            surface, panel, fill=(18, 27, 51), alpha=250,
            border=(*C.GOLD, 170), radius=22, shadow=True,
        )
        image = avatar_surface(winner.avatar, 72, True)
        surface.blit(image, image.get_rect(center=(panel.centerx, panel.y + 52)))
        self.app.fonts.draw(
            surface, "¡META ALCANZADA!", 10, C.GOLD, (panel.centerx, panel.y + 98), "center", "bold"
        )
        self.app.fonts.draw(
            surface, fit_text(winner.name, self.app.fonts.get(24, "black"), 380),
            24, C.TEXT, (panel.centerx, panel.y + 114), "center", "black",
        )
        self.app.fonts.draw(
            surface, f"{winner.correct} aciertos · {accuracy(winner.correct, winner.wrong)*100:.0f}% precisión",
            10, C.MUTED, (panel.centerx, panel.y + 148), "center",
        )
        self.app.fonts.draw(
            surface, "Abriendo resultados…", 9, C.DIM, (panel.centerx, panel.y + 170), "center",
        )

    # -- Pausa -----------------------------------------------------------
    def _draw_pause(self, surface: pygame.Surface) -> None:
        dim = pygame.Surface((C.WIDTH, C.HEIGHT), pygame.SRCALPHA)
        dim.fill((3, 6, 16, 200))
        surface.blit(dim, (0, 0))
        panel = pygame.Rect(370, 120, 540, 570)
        draw_glow(surface, panel.center, 330, C.VIOLET, 55)
        draw_panel(
            surface, panel, fill=(15, 23, 47), alpha=252,
            border=(58, 78, 132), radius=24, shadow=True,
        )
        self.app.fonts.draw(
            surface, "PARTIDA EN PAUSA", 9, C.CYAN, (panel.x + 36, panel.y + 26), "topleft", "bold"
        )
        self.app.fonts.draw(
            surface, "Tómate un respiro", 26, C.TEXT, (panel.x + 36, panel.y + 46), "topleft", "black"
        )
        self.app.fonts.draw(
            surface, "Tu progreso se guarda respuesta a respuesta.", 10, C.MUTED,
            (panel.x + 36, panel.y + 82),
        )
        # Clasificación rápida.
        y = panel.y + 112
        ordered = sorted(self.session.players, key=lambda p: p.position, reverse=True)
        for index, player in enumerate(ordered, start=1):
            row = pygame.Rect(panel.x + 36, y, panel.width - 72, 32)
            if player.id == self.player.id:
                pygame.draw.rect(surface, (25, 40, 77), row, border_radius=8)
            image = avatar_surface(player.avatar, 22)
            surface.blit(image, image.get_rect(center=(row.x + 16, row.centery)))
            self.app.fonts.draw(
                surface, f"{index}.", 9, C.MUTED, (row.x + 34, row.centery), "midleft", "bold"
            )
            self.app.fonts.draw(
                surface, fit_text(player.name, self.app.fonts.get(10, "semibold"), 240),
                10, C.TEXT_SOFT, (row.x + 50, row.centery), "midleft", "semibold",
            )
            self.app.fonts.draw(
                surface, f"Casilla {int(round(self._pos_view(player)))} · {player.lives} ♥",
                9, C.MUTED, (row.right - 10, row.centery), "midright",
            )
            y += 36
        pygame.draw.line(surface, (37, 53, 94), (panel.x + 36, panel.y + 300), (panel.right - 36, panel.y + 300), 1)
        self.pause_sound.label = f"SONIDO: {'ON' if self.app.audio.sound_enabled else 'OFF'}"
        self.pause_music.label = f"MÚSICA: {'ON' if self.app.audio.music_enabled else 'OFF'}"
        for button in (
            self.resume_button, self.abandon_button, self.pause_sound,
            self.pause_music, self.pause_fullscreen,
        ):
            button.draw(surface, self.app.fonts, self.app.mouse)
        self.app.fonts.draw(
            surface, "ESC reanudar  ·  F9 sonido  ·  F10 música  ·  F11 pantalla",
            8, C.DIM, (panel.centerx, panel.bottom - 16), "center",
        )
