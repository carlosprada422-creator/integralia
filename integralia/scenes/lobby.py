"""Lobby principal: selección de jugadores, perfil, ranking y reglas."""
from __future__ import annotations

import math
import uuid
from typing import TYPE_CHECKING

import pygame

from .. import config as C
from ..assets import Backdrop, avatar_meta, avatar_surface, draw_logo_mark
from ..game import Player, make_cpu, make_guest, player_from_user
from ..ui import Button, IconButton, Toast, draw_dim, draw_glow, draw_panel, draw_tooltip
from ..utils import (
    accuracy,
    clamp,
    draw_chip,
    draw_dashed_line,
    draw_gradient_rect,
    draw_heart,
    draw_flame,
    draw_bolt_icon,
    draw_ladder_icon,
    draw_slide_icon,
    draw_gift_icon,
    draw_trophy_icon,
    draw_progress_bar,
    fit_text,
    format_date,
    lerp,
    pulse,
    wrap_text,
)
from .base import Scene

if TYPE_CHECKING:  # pragma: no cover
    from ..app import App


class LobbyScene(Scene):
    def __init__(self, app: "App") -> None:
        super().__init__(app)
        self.backdrop = Backdrop((C.WIDTH, C.HEIGHT), "lobby", seed=10)
        self.time = 0.0
        self.toast = Toast()
        self.overlay: str | None = None
        self.picker_page = 0
        self._picker_rows: list[tuple[pygame.Rect, dict]] = []
        self._picker_guest_rect = pygame.Rect(0, 0, 0, 0)
        self._picker_cpu_rect = pygame.Rect(0, 0, 0, 0)
        self._picker_prev = pygame.Rect(0, 0, 0, 0)
        self._picker_next = pygame.Rect(0, 0, 0, 0)
        self._ranking_rows: list[pygame.Rect] = []
        self.overlay_close = Button((0, 0, 32, 32), "✕", kind="ghost", font_size=12, radius=9, callback=self.close_overlay)
        self._slot_remove: list[tuple[pygame.Rect, int]] = []
        self.ranking_link_rect = pygame.Rect(0, 0, 0, 0)

        self.players: list[dict] = []
        self._add_self_to_slots()

        # Barra superior.
        self.nav_play = Button((250, 23, 88, 30), "JUGAR", kind="primary", font_size=10, radius=9)
        self.nav_profile = Button((346, 23, 86, 30), "PERFIL", kind="ghost", font_size=10, radius=9, callback=app.go_profile)
        self.nav_ranking = Button((440, 23, 92, 30), "RANKING", kind="ghost", font_size=10, radius=9, callback=lambda: self.open_overlay("ranking"))
        self.nav_rules = Button((540, 23, 88, 30), "REGLAS", kind="ghost", font_size=10, radius=9, callback=lambda: self.open_overlay("rules"))
        self.sound_btn = IconButton((1108, 23, 32, 30), "◉", app.toggle_sound, tooltip="Sonido (F9)", size=14)
        self.music_btn = IconButton((1148, 23, 32, 30), "♫", app.toggle_music, tooltip="Música (F10)", size=15)
        self.logout_btn = Button((1188, 23, 60, 30), "SALIR", kind="ghost", font_size=9, radius=9, callback=app.go_auth)

        self.start_button = Button(
            (392, 528, 432, 56), "COMENZAR PARTIDA", kind="primary", font_size=15, icon="▶",
            callback=self.start_game,
        )
        self.rules_button = Button(
            (230, 528, 150, 56), "CÓMO JUGAR", kind="ghost", font_size=10,
            callback=lambda: self.open_overlay("rules"),
        )
        self.cpu_button = Button(
            (68, 528, 150, 56), "AÑADIR CPU", kind="ghost", font_size=10, icon="◆",
            callback=self.add_cpu,
        )

    # -- Datos --------------------------------------------------------------
    def _add_self_to_slots(self) -> None:
        user = self.app.user
        if not user:
            return
        if any(p.get("username") == user.get("username") for p in self.players if p["kind"] == "user"):
            return
        self.players.insert(
            0,
            {
                "kind": "user",
                "username": user.get("username", ""),
                "name": user.get("display_name", user.get("username", "")),
                "avatar": user.get("avatar", C.AVATARS[0]["id"]),
                "doc": user,
            },
        )

    def on_enter(self) -> None:
        self.app.refresh_user()
        self.players = [p for p in self.players if p["kind"] == "guest" or p.get("username") != (self.app.user or {}).get("username")]
        self._add_self_to_slots()
        for p in self.players:
            if p["kind"] == "user":
                fresh = self.app.db.get_user(p["username"])
                if fresh:
                    p["doc"] = fresh
                    p["name"] = fresh.get("display_name", p["username"])
                    p["avatar"] = fresh.get("avatar", p["avatar"])

    def close_overlay(self) -> None:
        self.overlay = None
        self.app.audio.play("click")

    def open_overlay(self, name: str) -> None:
        self.overlay = name
        self.picker_page = 0
        self.app.audio.play("click")

    # -- Slots --------------------------------------------------------------
    def add_user(self, user: dict) -> None:
        if len(self.players) >= C.MAX_PLAYERS:
            self.toast.show("Ya tienes 4 jugadores en la partida.", C.GOLD)
            return
        if any(p.get("username") == user.get("username") for p in self.players):
            self.toast.show("Ese jugador ya está en la mesa.", C.GOLD)
            return
        self.players.append(
            {
                "kind": "user",
                "username": user.get("username", ""),
                "name": user.get("display_name", user.get("username", "")),
                "avatar": user.get("avatar", C.AVATARS[0]["id"]),
                "doc": user,
            }
        )
        self.overlay = None
        self.app.audio.play("start")

    def add_guest(self) -> None:
        if len(self.players) >= C.MAX_PLAYERS:
            self.toast.show("Ya tienes 4 jugadores en la partida.", C.GOLD)
            return
        used = {p.get("avatar") for p in self.players}
        avatar = next((a["id"] for a in C.AVATARS if a["id"] not in used), C.AVATARS[len(self.players) % len(C.AVATARS)]["id"])
        n = len([p for p in self.players if p["kind"] == "guest"]) + 1
        self.players.append(
            {
                "kind": "guest",
                "username": "",
                "name": f"Invitado {n}",
                "avatar": avatar,
                "doc": None,
            }
        )
        self.overlay = None
        self.app.audio.play("start")

    def add_cpu(self) -> None:
        if len(self.players) >= C.MAX_PLAYERS:
            self.toast.show("Ya tienes 4 jugadores en la partida.", C.GOLD)
            return
        used = {p.get("avatar") for p in self.players}
        avatar = next(
            (a["id"] for a in C.AVATARS if a["id"] not in used),
            C.AVATARS[len(self.players) % len(C.AVATARS)]["id"],
        )
        n = len([p for p in self.players if p["kind"] == "cpu"]) + 1
        cpu = make_cpu(n, avatar)
        self.players.append(
            {
                "kind": "cpu",
                "username": "",
                "name": cpu.name,
                "avatar": cpu.avatar,
                "doc": None,
                "skill": cpu.cpu_skill,
            }
        )
        self.overlay = None
        self.app.audio.play("start")
        self.toast.show(
            f"{cpu.name} se une a la mesa · nivel {cpu.cpu_level}.",
            C.CYAN,
            2.4,
        )

    def remove_slot(self, index: int) -> None:
        if index <= 0 or index >= len(self.players):
            self.toast.show("El jugador principal permanece en la mesa.", C.MUTED)
            return
        removed = self.players.pop(index)
        self.app.audio.play("click")
        self.toast.show(f"{removed['name']} sale de la mesa.", C.MUTED, 1.6)

    def start_game(self) -> None:
        if not self.players:
            self.toast.show("Añade al menos un jugador.", C.RED)
            return
        players: list[Player] = []
        for i, slot in enumerate(self.players):
            if slot["kind"] == "user":
                doc = self.app.db.get_user(slot["username"]) or slot.get("doc") or {}
                players.append(player_from_user(doc))
            elif slot["kind"] == "cpu":
                cpu = make_cpu(i + 1, slot["avatar"], slot.get("skill", 0.72))
                cpu.name = slot["name"]
                players.append(cpu)
            else:
                guest = make_guest(i + 1, slot["avatar"])
                guest.name = slot["name"]
                players.append(guest)
        self.app.audio.play("start")
        self.app.start_game(players)

    # -- Eventos ------------------------------------------------------------
    def handle_event(self, event: pygame.event.Event) -> None:
        if self.overlay:
            self._handle_overlay(event)
            return
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.open_overlay("rules")
            return
        if event.type == pygame.KEYDOWN and event.key == pygame.K_c:
            self.add_cpu()
            return
        for button in (self.nav_play, self.nav_profile, self.nav_ranking, self.nav_rules, self.logout_btn):
            if button.handle_event(event):
                return
        if self.sound_btn.handle_event(event):
            return
        if self.music_btn.handle_event(event):
            return
        if self.start_button.handle_event(event):
            return
        if self.rules_button.handle_event(event):
            return
        if self.cpu_button.handle_event(event):
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for rect, idx in self._slot_remove:
                if rect.collidepoint(event.pos):
                    self.remove_slot(idx)
                    return
            # Slot vacío.
            for i in range(len(self.players), C.MAX_PLAYERS):
                if self._slot_rect(i).collidepoint(event.pos):
                    self.open_overlay("picker")
                    return
            if self.ranking_link_rect.collidepoint(event.pos):
                self.open_overlay("ranking")
                return

    def _handle_overlay(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.close_overlay()
            return
        if self.overlay_close.handle_event(event):
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            rect = self._overlay_rect()
            if not rect.collidepoint(event.pos):
                self.close_overlay()
                return
            if self.overlay == "picker":
                if self._picker_guest_rect.collidepoint(event.pos):
                    self.add_guest()
                    return
                if self._picker_cpu_rect.collidepoint(event.pos):
                    self.add_cpu()
                    return
                if self._picker_prev.collidepoint(event.pos):
                    self.picker_page = max(0, self.picker_page - 1)
                    self.app.audio.play("click")
                    return
                if self._picker_next.collidepoint(event.pos):
                    self.picker_page += 1
                    self.app.audio.play("click")
                    return
                for row, user in self._picker_rows:
                    if row.collidepoint(event.pos):
                        self.add_user(user)
                        return
            if self.overlay == "ranking":
                return
            if self.overlay == "rules":
                return

    # -- Layout -------------------------------------------------------------
    def _slot_rect(self, index: int) -> pygame.Rect:
        return pygame.Rect(68 + index * 193, 268, 179, 230)

    def _overlay_rect(self) -> pygame.Rect:
        if self.overlay == "picker":
            return pygame.Rect(260, 120, 760, 560)
        if self.overlay == "ranking":
            return pygame.Rect(300, 110, 680, 580)
        return pygame.Rect(90, 55, 1100, 690)

    # -- Update -------------------------------------------------------------
    def update(self, dt: float) -> None:
        self.time += dt
        self.backdrop.update(dt)
        self.toast.update(dt)
        self.start_button.enabled = bool(self.players)
        for btn in (self.nav_play, self.nav_profile, self.nav_ranking, self.nav_rules, self.logout_btn, self.start_button, self.rules_button, self.cpu_button, self.overlay_close):
            btn.update(self.app.mouse, dt)

    # -- Dibujo -------------------------------------------------------------
    def draw(self, surface: pygame.Surface) -> None:
        self.backdrop.draw(surface)
        self._draw_header(surface)
        self._draw_greeting(surface)
        self._draw_setup(surface)
        self._draw_side(surface)
        self._draw_legend(surface)
        self.toast.draw(surface, self.app.fonts)
        if self.overlay:
            self._draw_overlay(surface)

    def _draw_header(self, surface: pygame.Surface) -> None:
        bar = pygame.Rect(0, 0, C.WIDTH, 76)
        header = pygame.Surface((C.WIDTH, 76), pygame.SRCALPHA)
        header.fill((8, 13, 29, 225))
        surface.blit(header, (0, 0))
        pygame.draw.line(surface, (35, 49, 88), (0, 75), (C.WIDTH, 75), 1)
        draw_logo_mark(surface, (46, 38), 38, time_s=self.time)
        self.app.fonts.draw(surface, "INTEGRALIA", 18, C.TEXT, (74, 23), "topleft", "black")
        self.app.fonts.draw(surface, "EL TABLERO DEL CÁLCULO", 7, C.CYAN, (76, 47), "topleft", "bold")
        for button in (self.nav_play, self.nav_profile, self.nav_ranking, self.nav_rules, self.logout_btn):
            button.draw(surface, self.app.fonts, self.app.mouse)
        # Usuario.
        user = self.app.user or {}
        chip = pygame.Rect(900, 16, 196, 44)
        draw_panel(surface, chip, fill=(17, 26, 52), alpha=235, border=(39, 55, 97), radius=12, shadow=False)
        image = avatar_surface(user.get("avatar", "nova"), 32)
        surface.blit(image, image.get_rect(center=(chip.x + 24, chip.centery)))
        self.app.fonts.draw(surface, fit_text(user.get("display_name", "Jugador"), self.app.fonts.get(12, "bold"), 118), 12, C.TEXT, (chip.x + 46, chip.y + 7), "topleft", "bold")
        self.app.fonts.draw(surface, "Sesión local", 9, C.DIM, (chip.x + 46, chip.y + 24))
        # Audio.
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

    def _draw_greeting(self, surface: pygame.Surface) -> None:
        user = self.app.user or {}
        name = user.get("display_name", user.get("username", "jugador"))
        self.app.fonts.draw(surface, f"Hola, {name}.", 34, C.TEXT, (40, 96), "topleft", "black")
        self.app.fonts.draw(
            surface, "Tu siguiente integral te está esperando.", 13, C.MUTED, (42, 140)
        )
        # Chips informativos.
        x = 690
        for label, color in [("SESIÓN LOCAL", C.CYAN), ("1–4 JUGADORES", C.VIOLET), ("DIFICULTAD ADAPTATIVA", C.GOLD)]:
            width = self.app.fonts.size(label, 9, "bold")[0] + 26
            rect = pygame.Rect(x - width, 108, width, 26)
            pygame.draw.rect(surface, (20, 30, 59), rect, border_radius=13)
            pygame.draw.rect(surface, (*color, 80), rect, width=1, border_radius=13)
            pygame.draw.circle(surface, color, (rect.x + 12, rect.centery), 3)
            self.app.fonts.draw(surface, label, 9, color, (rect.x + 20, rect.centery), "midleft", "bold")
            x -= width + 10

    def _draw_setup(self, surface: pygame.Surface) -> None:
        panel = pygame.Rect(40, 184, 820, 440)
        draw_panel(surface, panel, fill=(16, 24, 49), alpha=240, border=(43, 59, 103), radius=20)
        draw_glow(surface, (panel.x + 30, panel.y + 10), 100, C.CYAN, 22)
        self.app.fonts.draw(surface, "NUEVA PARTIDA", 9, C.CYAN, (68, 204), "topleft", "bold")
        self.app.fonts.draw(surface, "Elige tus jugadores", 24, C.TEXT, (68, 222), "topleft", "black")
        count = len(self.players)
        chip = pygame.Rect(678, 206, 152, 28)
        draw_chip(
            surface, chip, f"{count}/4 JUGADORES", self.app.fonts.get(9, "bold"),
            fg=C.CYAN if count < 4 else C.GOLD, bg=(21, 34, 64), border=(43, 69, 112),
        )
        self._slot_remove.clear()
        for i in range(C.MAX_PLAYERS):
            rect = self._slot_rect(i)
            if i < len(self.players):
                self._draw_filled_slot(surface, rect, i, self.players[i])
            else:
                self._draw_empty_slot(surface, rect, i)
        # Pie del panel.
        pygame.draw.line(surface, (35, 50, 91), (68, 514), (832, 514), 1)
        self.app.fonts.draw(
            surface, "El recorrido de cada cuenta registrada se guarda automáticamente.",
            10, C.DIM, (68, 594), "topleft",
        )
        self.app.fonts.draw(
            surface, "Añade una CPU y pulsa COMENZAR: jugará sola, con nivel normal.",
            10, C.MUTED, (68, 608), "topleft",
        )
        self.cpu_button.rect = pygame.Rect(68, 528, 150, 56)
        self.rules_button.rect = pygame.Rect(230, 528, 150, 56)
        self.start_button.rect = pygame.Rect(392, 528, 432, 56)
        self.cpu_button.draw(surface, self.app.fonts, self.app.mouse)
        self.rules_button.draw(surface, self.app.fonts, self.app.mouse)
        self.start_button.draw(surface, self.app.fonts, self.app.mouse)

    def _draw_filled_slot(self, surface: pygame.Surface, rect: pygame.Rect, index: int, slot: dict) -> None:
        is_self = index == 0
        hover = rect.collidepoint(self.app.mouse)
        fill_top = (28, 42, 82) if hover else (24, 36, 70)
        draw_gradient_rect(surface, rect, fill_top, (15, 23, 46), 14)
        border = C.CYAN if is_self else ((75, 99, 158) if hover else (45, 62, 108))
        pygame.draw.rect(surface, border, rect, width=2 if is_self else 1, border_radius=14)
        if is_self:
            draw_glow(surface, (rect.centerx, rect.y + 42), 52, C.CYAN, 45)
        meta = avatar_meta(slot["avatar"])
        image = avatar_surface(slot["avatar"], 66, True)
        surface.blit(image, image.get_rect(center=(rect.centerx, rect.y + 58)))
        self.app.fonts.draw(
            surface, fit_text(slot["name"], self.app.fonts.get(13, "bold"), rect.width - 24),
            13, C.TEXT, (rect.centerx, rect.y + 103), "center", "bold",
        )
        if is_self:
            role = "TÚ · ANFITRIÓN"
        elif slot["kind"] == "cpu":
            role = "COMPUTADORA"
        elif slot["kind"] == "guest":
            role = "INVITADO"
        else:
            role = "REGISTRADO"
        color = C.CYAN if is_self else (C.VIOLET if slot["kind"] == "cpu" else (C.GOLD if slot["kind"] == "guest" else C.MUTED))
        self.app.fonts.draw(surface, role, 8, color, (rect.centerx, rect.y + 122), "center", "bold")
        # Estadísticas.
        doc = slot.get("doc") or {}
        stats = doc.get("stats", {})
        if slot["kind"] == "cpu":
            skill = slot.get("skill", 0.72)
            level = "Difícil" if skill >= 0.82 else ("Normal" if skill >= 0.66 else "Fácil")
            line1 = f"Nivel {level} · CPU"
            line2 = "Juega y responde sola"
        elif slot["kind"] == "user":
            line1 = f"Mejor casilla {stats.get('best_position', 1)}"
            line2 = (
                f"{stats.get('wins', 0)} victorias · "
                f"{accuracy(stats.get('correct', 0), stats.get('wrong', 0))*100:.0f}%"
            )
        else:
            line1 = "Sin progreso guardado"
            line2 = "Jugador de esta sesión"
        self.app.fonts.draw(surface, line1, 9, C.TEXT_SOFT, (rect.centerx, rect.y + 150), "center")
        self.app.fonts.draw(surface, line2, 9, C.DIM, (rect.centerx, rect.y + 166), "center")
        # Mini barra de progreso.
        bar = pygame.Rect(rect.x + 18, rect.y + 187, rect.width - 36, 5)
        progress = clamp(stats.get("best_position", 1) / 100, 0, 1) if slot["kind"] == "user" else 0
        draw_progress_bar(surface, bar, progress, meta["color"] if progress else (45, 60, 100), bg=(14, 21, 43))
        progress_text = f"{int(progress*100)}%" if progress else ("CPU" if slot["kind"] == "cpu" else "—")
        self.app.fonts.draw(
            surface, progress_text, 8,
            meta["color"] if progress else C.DIM, (rect.centerx, rect.y + 198), "center", "bold",
        )
        # Quitar.
        if index > 0:
            remove = pygame.Rect(rect.right - 25, rect.y + 8, 18, 18)
            self._slot_remove.append((remove, index))
            hovered = remove.collidepoint(self.app.mouse)
            pygame.draw.circle(surface, (69, 37, 56) if hovered else (37, 35, 61), remove.center, 9)
            pygame.draw.circle(surface, (144, 82, 110), remove.center, 9, 1)
            self.app.fonts.draw(surface, "×", 11, (255, 169, 190) if hovered else C.MUTED, remove.center, "center", "bold")

    def _draw_empty_slot(self, surface: pygame.Surface, rect: pygame.Rect, index: int) -> None:
        hover = rect.collidepoint(self.app.mouse)
        pygame.draw.rect(surface, (19, 29, 57) if hover else (15, 23, 45), rect, border_radius=14)
        border = (70, 101, 171) if hover else (44, 61, 105)
        # Borde discontinuo.
        for x in range(rect.x + 12, rect.right - 12, 12):
            pygame.draw.line(surface, border, (x, rect.y), (min(x + 6, rect.right - 12), rect.y), 1)
            pygame.draw.line(surface, border, (x, rect.bottom - 1), (min(x + 6, rect.right - 12), rect.bottom - 1), 1)
        for y in range(rect.y + 12, rect.bottom - 12, 12):
            pygame.draw.line(surface, border, (rect.x, y), (rect.x, min(y + 6, rect.bottom - 12)), 1)
            pygame.draw.line(surface, border, (rect.right - 1, y), (rect.right - 1, min(y + 6, rect.bottom - 12)), 1)
        if hover:
            draw_glow(surface, rect.center, 54, C.CYAN, 35)
        center = (rect.centerx, rect.y + 80)
        pygame.draw.circle(surface, (27, 43, 80) if hover else (23, 35, 66), center, 27)
        pygame.draw.circle(surface, C.CYAN if hover else (75, 99, 157), center, 27, 1)
        self.app.fonts.draw(surface, "+", 28, C.CYAN if hover else C.MUTED, center, "center", "regular")
        self.app.fonts.draw(surface, "Añadir jugador", 12, C.TEXT_SOFT if hover else C.MUTED, (rect.centerx, rect.y + 126), "center", "semibold")
        self.app.fonts.draw(surface, "Cuenta, invitado o CPU", 9, C.DIM, (rect.centerx, rect.y + 147), "center")
        if index == 0 and not self.players:
            self.app.fonts.draw(surface, "NECESARIO", 8, C.GOLD, (rect.centerx, rect.y + 174), "center", "bold")

    def _draw_side(self, surface: pygame.Surface) -> None:
        self._draw_self_card(surface, pygame.Rect(884, 96, 356, 220))
        self._draw_ranking_card(surface, pygame.Rect(884, 332, 356, 260))
        self._draw_recent_card(surface, pygame.Rect(884, 608, 356, 164))

    def _draw_self_card(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        draw_panel(surface, rect, fill=(17, 26, 51), alpha=240, border=(43, 59, 102), radius=18)
        user = self.app.user or {}
        stats = user.get("stats", {})
        self.app.fonts.draw(surface, "TU PERFIL", 9, C.CYAN, (rect.x + 18, rect.y + 16), "topleft", "bold")
        self.app.fonts.draw(surface, "Progreso guardado", 9, C.DIM, (rect.right - 18, rect.y + 16), "topright")
        draw_glow(surface, (rect.x + 54, rect.y + 64), 52, avatar_meta(user.get("avatar", "nova"))["color"], 40)
        image = avatar_surface(user.get("avatar", "nova"), 62, True)
        surface.blit(image, image.get_rect(center=(rect.x + 54, rect.y + 64)))
        name = user.get("display_name", user.get("username", "Jugador"))
        self.app.fonts.draw(surface, fit_text(name, self.app.fonts.get(18, "black"), 210), 18, C.TEXT, (rect.x + 94, rect.y + 40), "topleft", "black")
        self.app.fonts.draw(surface, f"Desde {format_date(user.get('created_at'))[:10]}", 9, C.MUTED, (rect.x + 96, rect.y + 66))
        acc = accuracy(stats.get("correct", 0), stats.get("wrong", 0))
        self.app.fonts.draw(surface, f"{acc*100:.0f}%", 22, C.GREEN, (rect.right - 20, rect.y + 42), "topright", "black")
        self.app.fonts.draw(surface, "PRECISIÓN", 8, C.DIM, (rect.right - 20, rect.y + 68), "topright", "bold")
        # Tres métricas.
        items = [
            ("PARTIDAS", str(stats.get("games", 0)), C.CYAN),
            ("VICTORIAS", str(stats.get("wins", 0)), C.GOLD),
            ("RACHA MÁX.", str(stats.get("best_streak", 0)), C.PINK),
        ]
        x = rect.x + 18
        for label, value, color in items:
            box = pygame.Rect(x, rect.y + 110, 100, 48)
            pygame.draw.rect(surface, (13, 20, 41), box, border_radius=10)
            pygame.draw.rect(surface, (34, 48, 86), box, width=1, border_radius=10)
            self.app.fonts.draw(surface, value, 18, color, (box.x + 10, box.y + 7), "topleft", "black")
            self.app.fonts.draw(surface, label, 7, C.DIM, (box.x + 10, box.y + 31), "topleft", "bold")
            x += 107
        # Barra de mejor casilla.
        best = stats.get("best_position", 1)
        self.app.fonts.draw(surface, "MEJOR CASILLA", 8, C.DIM, (rect.x + 18, rect.y + 173), "topleft", "bold")
        self.app.fonts.draw(surface, f"{best}/100", 10, C.TEXT_SOFT, (rect.right - 18, rect.y + 171), "topright", "bold")
        draw_progress_bar(surface, pygame.Rect(rect.x + 18, rect.y + 191, rect.width - 36, 6), best / 100, C.CYAN, bg=(28, 40, 75))

    def _draw_ranking_card(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        draw_panel(surface, rect, fill=(17, 26, 51), alpha=240, border=(43, 59, 102), radius=18)
        self.app.fonts.draw(surface, "RANKING LOCAL", 9, C.GOLD, (rect.x + 18, rect.y + 16), "topleft", "bold")
        self.ranking_link_rect = pygame.Rect(rect.right - 82, rect.y + 10, 64, 22)
        self.app.fonts.draw(surface, "VER TODO", 8, C.CYAN, self.ranking_link_rect.center, "center", "bold")
        leaders = self.app.db.leaderboard(limit=4)
        if not leaders:
            self.app.fonts.draw(surface, "Aún no hay jugadores.", 11, C.MUTED, rect.center, "center")
            return
        y = rect.y + 42
        current = (self.app.user or {}).get("username", "").lower()
        for rank, user in enumerate(leaders, start=1):
            row = pygame.Rect(rect.x + 12, y, rect.width - 24, 44)
            is_me = user.get("username", "").lower() == current
            if is_me:
                pygame.draw.rect(surface, (24, 38, 73), row, border_radius=10)
                pygame.draw.rect(surface, (44, 78, 130), row, width=1, border_radius=10)
            medal = [C.GOLD, (203, 214, 235), (205, 132, 78), C.DIM][min(rank - 1, 3)]
            self.app.fonts.draw(surface, str(rank), 11, medal, (row.x + 10, row.centery), "midleft", "black")
            image = avatar_surface(user.get("avatar", "nova"), 26)
            surface.blit(image, image.get_rect(center=(row.x + 36, row.centery)))
            name = fit_text(user.get("display_name", user.get("username", "")), self.app.fonts.get(10, "bold"), 125)
            self.app.fonts.draw(surface, name, 10, C.TEXT if is_me else C.TEXT_SOFT, (row.x + 54, row.y + 7), "topleft", "bold")
            stats = user.get("stats", {})
            self.app.fonts.draw(
                surface,
                f"{stats.get('wins', 0)} victorias · mejor {stats.get('best_position', 1)}",
                8, C.DIM, (row.x + 54, row.y + 24),
            )
            acc = accuracy(stats.get("correct", 0), stats.get("wrong", 0))
            self.app.fonts.draw(surface, f"{acc*100:.0f}%", 10, C.GREEN, (row.right - 10, row.centery), "midright", "bold")
            y += 48

    def _draw_recent_card(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        draw_panel(surface, rect, fill=(17, 26, 51), alpha=240, border=(43, 59, 102), radius=18)
        self.app.fonts.draw(surface, "ÚLTIMAS PARTIDAS", 9, C.VIOLET, (rect.x + 18, rect.y + 16), "topleft", "bold")
        history = (self.app.user or {}).get("history", [])
        if not history:
            self.app.fonts.draw(surface, "Tu primera partida está a un clic.", 11, C.TEXT_SOFT, (rect.x + 18, rect.y + 48), "topleft")
            self.app.fonts.draw(surface, "Juega, aprende y deja tu huella.", 9, C.DIM, (rect.x + 18, rect.y + 68), "topleft")
            return
        y = rect.y + 36
        for entry in history[:3]:
            result = entry.get("result", "loss")
            color = C.GREEN if result == "win" else (C.GOLD if result == "abandoned" else C.RED)
            label = "Victoria" if result == "win" else ("Abandonada" if result == "abandoned" else "Derrota")
            pygame.draw.circle(surface, color, (rect.x + 24, y + 12), 4)
            self.app.fonts.draw(surface, label, 10, color, (rect.x + 36, y + 5), "topleft", "semibold")
            self.app.fonts.draw(
                surface, f"Casilla {entry.get('position', 0)} · {entry.get('correct', 0)} aciertos",
                9, C.MUTED, (rect.x + 36, y + 20),
            )
            self.app.fonts.draw(
                surface, format_date(entry.get("date"))[10:16], 8, C.DIM,
                (rect.right - 18, y + 8), "topright",
            )
            y += 42

    def _draw_legend(self, surface: pygame.Surface) -> None:
        rect = pygame.Rect(40, 640, 820, 132)
        draw_panel(surface, rect, fill=(13, 21, 43), alpha=210, border=(36, 51, 91), radius=16, shadow=False)
        self.app.fonts.draw(surface, "CASILLAS DEL TABLERO", 8, C.MUTED, (58, 654), "topleft", "bold")
        cards = [
            ("normal", "Cálculo", "Acierta y mantén tu casilla", C.BLUE),
            ("ladder", "Escalera", "Acierta para subir", C.MINT),
            ("slide", "Tobogán", "Falla y descenderás", C.PINK),
            ("challenge", "Desafío", "Acierta: +3 casillas", C.GOLD),
            ("reward", "Recompensa", "Acierta: tirada extra", C.GREEN),
        ]
        x = 58
        for kind, name, rule, color in cards:
            card = pygame.Rect(x, 676, 148, 80)
            pygame.draw.rect(surface, (18, 28, 55), card, border_radius=10)
            pygame.draw.rect(surface, (*color, 55), card, width=1, border_radius=10)
            icon_center = (card.x + 24, card.y + 25)
            if kind == "ladder":
                draw_ladder_icon(surface, icon_center, 24, color, 2)
            elif kind == "slide":
                draw_slide_icon(surface, icon_center, 24, color, 2)
            elif kind == "challenge":
                draw_bolt_icon(surface, icon_center, 24, color)
            elif kind == "reward":
                draw_gift_icon(surface, icon_center, 24, color, 2)
            else:
                self.app.fonts.draw(surface, "∫", 20, color, icon_center, "center", "regular", math=True)
            self.app.fonts.draw(surface, name, 10, color, (card.x + 42, card.y + 13), "topleft", "bold")
            lines = wrap_text(rule, self.app.fonts.get(8, "regular"), 96)
            yy = card.y + 31
            for line in lines[:2]:
                self.app.fonts.draw(surface, line, 8, C.MUTED, (card.x + 12, yy))
                yy += 12
            x += 154

    # -- Overlays -----------------------------------------------------------
    def _draw_overlay(self, surface: pygame.Surface) -> None:
        draw_dim(surface, 178)
        rect = self._overlay_rect()
        draw_panel(surface, rect, fill=(15, 23, 47), alpha=250, border=(55, 74, 125), radius=22)
        self.overlay_close.rect = pygame.Rect(rect.right - 48, rect.y + 16, 30, 30)
        if self.overlay == "picker":
            self._draw_picker(surface, rect)
        elif self.overlay == "ranking":
            self._draw_ranking_overlay(surface, rect)
        else:
            self._draw_rules_overlay(surface, rect)
        self.overlay_close.draw(surface, self.app.fonts, self.app.mouse)

    def _draw_picker(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        self.app.fonts.draw(surface, "AÑADIR JUGADOR", 9, C.CYAN, (rect.x + 28, rect.y + 22), "topleft", "bold")
        self.app.fonts.draw(surface, "¿Quién se sienta a la mesa?", 24, C.TEXT, (rect.x + 28, rect.y + 42), "topleft", "black")
        self.app.fonts.draw(surface, "Puedes añadir cuentas registradas, invitados o una CPU.", 11, C.MUTED, (rect.x + 28, rect.y + 76))
        selected = {p.get("username", "").lower() for p in self.players if p["kind"] == "user"}
        users = [u for u in self.app.db.list_users() if u.get("username", "").lower() not in selected]
        users.sort(key=lambda u: u.get("stats", {}).get("best_position", 1), reverse=True)
        page_size = 5
        pages = max(1, (len(users) + page_size - 1) // page_size)
        self.picker_page = min(self.picker_page, pages - 1)
        page_users = users[self.picker_page * page_size : (self.picker_page + 1) * page_size]
        self._picker_rows = []
        y = rect.y + 112
        if not page_users and not users:
            self.app.fonts.draw(surface, "No hay otras cuentas registradas en este dispositivo.", 12, C.MUTED, (rect.centerx, y + 60), "center")
            self.app.fonts.draw(surface, "También puedes añadir un invitado o una CPU.", 10, C.DIM, (rect.centerx, y + 82), "center")
            y += 110
        for user in page_users:
            row = pygame.Rect(rect.x + 28, y, rect.width - 56, 54)
            self._picker_rows.append((row, user))
            hover = row.collidepoint(self.app.mouse)
            pygame.draw.rect(surface, (25, 38, 74) if hover else (20, 31, 61), row, border_radius=11)
            pygame.draw.rect(surface, (56, 78, 130) if hover else (38, 54, 96), row, width=1, border_radius=11)
            image = avatar_surface(user.get("avatar", "nova"), 36)
            surface.blit(image, image.get_rect(center=(row.x + 30, row.centery)))
            stats = user.get("stats", {})
            name = user.get("display_name", user.get("username", ""))
            self.app.fonts.draw(surface, name, 12, C.TEXT, (row.x + 58, row.y + 8), "topleft", "bold")
            self.app.fonts.draw(
                surface,
                f"Mejor casilla {stats.get('best_position', 1)} · {stats.get('wins', 0)} victorias · "
                f"{accuracy(stats.get('correct', 0), stats.get('wrong', 0))*100:.0f}% precisión",
                9, C.MUTED, (row.x + 58, row.y + 28),
            )
            self.app.fonts.draw(surface, "AÑADIR  +", 9, C.CYAN, (row.right - 18, row.centery), "midright", "bold")
            y += 62
        if pages > 1:
            self._picker_prev = pygame.Rect(rect.x + 28, rect.bottom - 72, 34, 28)
            self._picker_next = pygame.Rect(rect.right - 62, rect.bottom - 72, 34, 28)
            for r, glyph in [(self._picker_prev, "‹"), (self._picker_next, "›")]:
                pygame.draw.rect(surface, (24, 37, 71), r, border_radius=8)
                pygame.draw.rect(surface, (49, 68, 117), r, width=1, border_radius=8)
                self.app.fonts.draw(surface, glyph, 18, C.TEXT_SOFT, r.center, "center", "bold")
            self.app.fonts.draw(
                surface, f"{self.picker_page + 1} / {pages}", 10, C.MUTED,
                (rect.centerx, rect.bottom - 58), "center",
            )
        # Invitado y CPU.
        total = rect.width - 56
        gap = 12
        half = (total - gap) // 2
        guest = pygame.Rect(rect.x + 28, rect.bottom - 128, half, 46)
        cpu = pygame.Rect(guest.right + gap, guest.y, half, 46)
        self._picker_guest_rect = guest
        self._picker_cpu_rect = cpu
        for target, icon, label, detail, accent in (
            (guest, "+", "Añadir invitado", "local", C.CYAN),
            (cpu, "◆", "Añadir CPU", "nivel normal", C.VIOLET),
        ):
            hover = target.collidepoint(self.app.mouse)
            pygame.draw.rect(surface, (21, 35, 63) if hover else (17, 27, 53), target, border_radius=10)
            pygame.draw.rect(surface, (49, 76, 123) if hover else (39, 57, 100), target, width=1, border_radius=10)
            self.app.fonts.draw(surface, icon, 11, accent if hover else C.DIM, (target.x + 14, target.centery), "midleft", "bold")
            self.app.fonts.draw(surface, label, 10, accent if hover else C.TEXT_SOFT, (target.x + 32, target.centery), "midleft", "semibold")
            self.app.fonts.draw(surface, detail, 8, C.DIM, (target.right - 14, target.centery), "midright")

    def _draw_ranking_overlay(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        self.app.fonts.draw(surface, "RANKING LOCAL", 9, C.GOLD, (rect.x + 28, rect.y + 22), "topleft", "bold")
        self.app.fonts.draw(surface, "Los mejores del tablero", 25, C.TEXT, (rect.x + 28, rect.y + 42), "topleft", "black")
        self.app.fonts.draw(surface, "Ordenado por victorias, mejor casilla y precisión.", 11, C.MUTED, (rect.x + 28, rect.y + 77))
        leaders = self.app.db.leaderboard(limit=10)
        y = rect.y + 108
        current = (self.app.user or {}).get("username", "").lower()
        for rank, user in enumerate(leaders, start=1):
            row = pygame.Rect(rect.x + 28, y, rect.width - 56, 40)
            is_me = user.get("username", "").lower() == current
            if is_me:
                pygame.draw.rect(surface, (26, 41, 79), row, border_radius=9)
                pygame.draw.rect(surface, (61, 100, 161), row, width=1, border_radius=9)
            medal = [C.GOLD, (203, 214, 235), (205, 132, 78), C.DIM][min(rank - 1, 3)]
            self.app.fonts.draw(surface, f"{rank:02d}", 10, medal, (row.x + 8, row.centery), "midleft", "black")
            image = avatar_surface(user.get("avatar", "nova"), 26)
            surface.blit(image, image.get_rect(center=(row.x + 38, row.centery)))
            self.app.fonts.draw(surface, fit_text(user.get("display_name", ""), self.app.fonts.get(10, "bold"), 220), 10, C.TEXT_SOFT, (row.x + 56, row.centery), "midleft", "bold")
            stats = user.get("stats", {})
            self.app.fonts.draw(surface, f"Mejor {stats.get('best_position', 1)}", 9, C.MUTED, (row.right - 165, row.centery), "midright")
            self.app.fonts.draw(surface, f"{stats.get('wins', 0)} victorias", 9, C.GOLD, (row.right - 88, row.centery), "midright")
            acc = accuracy(stats.get("correct", 0), stats.get("wrong", 0))
            self.app.fonts.draw(surface, f"{acc*100:.0f}%", 10, C.GREEN, (row.right - 8, row.centery), "midright", "bold")
            y += 43

    def _draw_rules_overlay(self, surface: pygame.Surface, rect: pygame.Rect) -> None:
        self.app.fonts.draw(surface, "MANUAL DEL JUGADOR", 9, C.CYAN, (rect.x + 36, rect.y + 24), "topleft", "bold")
        self.app.fonts.draw(surface, "Cómo jugar Integralia", 28, C.TEXT, (rect.x + 36, rect.y + 44), "topleft", "black")
        self.app.fonts.draw(surface, "Un tablero de 100 casillas, cuatro modalidades y cálculo integral en cada turno.", 11, C.MUTED, (rect.x + 36, rect.y + 82))
        left = pygame.Rect(rect.x + 36, rect.y + 118, 486, 520)
        right = pygame.Rect(rect.x + 552, rect.y + 118, 510, 520)
        # Columna izquierda.
        self.app.fonts.draw(surface, "HISTORIA Y ROL", 9, C.GOLD, (left.x, left.y), "topleft", "bold")
        story_y = left.y + 20
        for line in wrap_text(C.STORY, self.app.fonts.get(10, "regular"), left.width):
            self.app.fonts.draw(surface, line, 10, C.TEXT_SOFT, (left.x, story_y))
            story_y += 16
        self.app.fonts.draw(surface, f"Rol: {C.PLAYER_ROLE} · Puntaje: aciertos, retos y meta.", 9, C.MUTED, (left.x, story_y + 2))
        story_y += 28
        self.app.fonts.draw(surface, "EL TURNO", 9, C.CYAN, (left.x, story_y), "topleft", "bold")
        y = story_y + 24
        steps = [
            ("1", "Lanza el dado y avanza por el tablero."),
            ("2", "Resuelve la pregunta de la casilla."),
            ("3", "Si aciertas, activas el efecto y sumas racha."),
            ("4", "Si fallas, pierdes una vida y la racha vuelve a cero."),
            ("5", "Llega a la casilla 100 para ganar."),
        ]
        y = left.y + 24
        for num, text in steps:
            pygame.draw.circle(surface, (34, 51, 95), (left.x + 12, y + 7), 10)
            pygame.draw.circle(surface, C.CYAN, (left.x + 12, y + 7), 10, 1)
            self.app.fonts.draw(surface, num, 9, C.CYAN, (left.x + 12, y + 7), "center", "bold")
            self.app.fonts.draw(surface, text, 11, C.TEXT_SOFT, (left.x + 32, y))
            y += 28
        y += 12
        self.app.fonts.draw(surface, "VIDAS Y RACHAS", 9, C.PINK, (left.x, y), "topleft", "bold")
        y += 22
        for line in [
            "Empiezas con 3 vidas. Cada fallo resta una y te mantiene en la casilla.",
            "Si te quedas sin vidas, un tobogán dinámico te hace retroceder 3–6 casillas y recuperas 1 vida.",
            "3 aciertos consecutivos generan una escalera dinámica de +3 a +6 casillas.",
            "Puntaje: acierto +80 (+dificultad), desafío/recompensa/racha dan bonus; llegar a la meta +300.",
            "Una tirada extra te permite volver a lanzar sin cambiar de turno.",
        ]:
            lines = wrap_text("•  " + line, self.app.fonts.get(10, "regular"), left.width)
            for ln in lines:
                self.app.fonts.draw(surface, ln, 10, C.MUTED, (left.x, y))
                y += 16
            y += 3
        y += 8
        self.app.fonts.draw(surface, "CONTROLES", 9, C.GOLD, (left.x, y), "topleft", "bold")
        y += 22
        controls = [
            ("1–4", "Responder"), ("ENTER", "Continuar"), ("ESC", "Pausa / cerrar"),
            ("C", "Añadir CPU"), ("F9", "Sonido"), ("F10", "Música"),
            ("F11", "Pantalla completa"),
        ]
        cx = left.x
        for key, desc in controls:
            key_w = max(30, self.app.fonts.size(key, 8, "bold")[0] + 12)
            self.app.fonts.draw(surface, key, 8, C.CYAN, (cx, y), "topleft", "bold")
            self.app.fonts.draw(surface, desc, 8, C.DIM, (cx, y + 13))
            cx += max(74, key_w + 52)
            if cx > left.right - 70:
                cx = left.x
                y += 34
        # Columna derecha.
        self.app.fonts.draw(surface, "TIPOS DE CASILLA", 9, C.VIOLET, (right.x, right.y), "topleft", "bold")
        tiles = [
            ("normal", "Casilla de cálculo", "Acierta: conservas la posición. Fallo: −1 vida.", C.BLUE, "∫"),
            ("ladder", "Escalera", "Acierta: subes por la escalera. Fallo: permaneces y −1 vida.", C.MINT, "ladder"),
            ("slide", "Tobogán", "Acierta: tirada extra. Fallo: desciendes y −1 vida.", C.PINK, "slide"),
            ("challenge", "Desafío", "Acierta: avanzas 3 casillas. Fallo: pierdes turno y vida.", C.GOLD, "challenge"),
            ("reward", "Recompensa", "Acierta: tirada extra. Fallo: −1 vida.", C.GREEN, "reward"),
            ("finish", "Meta · 100", "La casilla final. El primero en llegar gana.", C.GOLD, "finish"),
        ]
        y = right.y + 24
        for kind, name, desc, color, icon in tiles:
            card = pygame.Rect(right.x, y, right.width, 66)
            pygame.draw.rect(surface, (18, 28, 55), card, border_radius=10)
            pygame.draw.rect(surface, (*color, 55), card, width=1, border_radius=10)
            icon_center = (card.x + 28, card.centery)
            if icon == "ladder":
                draw_ladder_icon(surface, icon_center, 26, color, 2)
            elif icon == "slide":
                draw_slide_icon(surface, icon_center, 26, color, 2)
            elif icon == "challenge":
                draw_bolt_icon(surface, icon_center, 26, color)
            elif icon == "reward":
                draw_gift_icon(surface, icon_center, 26, color, 2)
            elif icon == "finish":
                draw_trophy_icon(surface, icon_center, 26, color, 2)
            else:
                self.app.fonts.draw(surface, icon, 22, color, icon_center, "center", "regular", math=True)
            self.app.fonts.draw(surface, name, 11, color, (card.x + 52, card.y + 9), "topleft", "bold")
            for line in wrap_text(desc, self.app.fonts.get(9, "regular"), card.width - 64)[:2]:
                self.app.fonts.draw(surface, line, 9, C.MUTED, (card.x + 52, card.y + 28))
                # Solo una línea para mantener el ritmo.
                break
            y += 74
        self.app.fonts.draw(
            surface, "Cada respuesta guarda tu progreso. El cálculo también se aprende equivocándose.",
            9, C.DIM, (rect.centerx, rect.bottom - 24), "center",
        )
