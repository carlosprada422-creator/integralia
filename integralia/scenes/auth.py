"""Pantalla de acceso y registro."""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

import pygame

from .. import config as C
from ..assets import Backdrop, avatar_meta, avatar_surface, draw_logo_mark
from ..ui import Button, TextInput, draw_dim, draw_glow, draw_panel
from ..utils import (
    clamp,
    draw_gradient_rect,
    draw_text,
    ease_out_cubic,
    fit_text,
    lerp,
    pulse,
    wrap_text,
)
from .base import Scene

if TYPE_CHECKING:  # pragma: no cover
    from ..app import App


class AuthScene(Scene):
    def __init__(self, app: "App") -> None:
        super().__init__(app)
        self.backdrop = Backdrop((C.WIDTH, C.HEIGHT), "auth", seed=4)
        self.time = 0.0
        self.appear = 0.0
        self.mode = "login"
        self.error = ""
        self.avatar_choice = C.AVATARS[0]["id"]
        self.shake = 0.0

        self.panel = pygame.Rect(700, 64, 520, 672)
        cx = self.panel.x + 36
        width = self.panel.width - 72

        self.user_input = TextInput(
            (cx, 250, width, 52), "Tu nombre de usuario", max_length=16, label="USUARIO",
            on_submit=self.submit,
        )
        self.pass_input = TextInput(
            (cx, 318, width, 52), "Mínimo 6 caracteres", password=True, max_length=72,
            label="CONTRASEÑA", on_submit=self.submit,
        )
        self.confirm_input = TextInput(
            (cx, 372, width, 52), "Repite la contraseña", password=True, max_length=72,
            label="CONFIRMAR CONTRASEÑA", on_submit=self.submit,
        )
        self.inputs = [self.user_input, self.pass_input, self.confirm_input]
        self.user_input.focused = True

        self.submit_button = Button(
            (cx, 480, width, 54), "ENTRAR AL TABLERO", kind="primary", font_size=16,
            icon="→", callback=self.submit,
        )
        self.tabs = {
            "login": pygame.Rect(cx, 156, width // 2, 42),
            "register": pygame.Rect(cx + width // 2, 156, width // 2, 42),
        }
        self.avatar_rects: dict[str, pygame.Rect] = {}
        for i, avatar in enumerate(C.AVATARS):
            x = cx + i * 70
            self.avatar_rects[avatar["id"]] = pygame.Rect(x, 462, 56, 56)

    # -- Interacción --------------------------------------------------------
    def submit(self) -> None:
        if self.app._pending is not None:
            return
        username = self.user_input.text.strip()
        password = self.pass_input.text
        if not username:
            self.error = "Escribe tu nombre de usuario."
            self.user_input.set_error("Requerido")
            self.app.audio.play("wrong")
            self.shake = 1.0
            return
        if not password:
            self.error = "Escribe tu contraseña."
            self.pass_input.set_error("Requerido")
            self.app.audio.play("wrong")
            self.shake = 1.0
            return
        if self.mode == "login":
            user, error = self.app.db.authenticate(username, password)
            if error:
                self.error = error
                self.pass_input.set_error("Revisa tus datos")
                self.app.audio.play("wrong")
                self.shake = 1.0
                return
            self.app.audio.play("start")
            self.app.user = user
            self.app.go_lobby()
            return

        if password != self.confirm_input.text:
            self.error = "Las contraseñas no coinciden."
            self.confirm_input.set_error("No coincide")
            self.app.audio.play("wrong")
            self.shake = 1.0
            return
        user, error = self.app.db.create_user(username, password, self.avatar_choice)
        if error:
            self.error = error
            self.user_input.set_error("No disponible")
            self.app.audio.play("wrong")
            self.shake = 1.0
            return
        self.app.audio.play("start")
        self.app.user = user
        self.app.go_lobby()

    def set_mode(self, mode: str) -> None:
        if mode == self.mode:
            return
        self.mode = mode
        self.error = ""
        self.submit_button.label = (
            "ENTRAR AL TABLERO" if mode == "login" else "CREAR CUENTA"
        )
        for field in self.inputs:
            field.set_error("")
        self.user_input.focused = True
        self.pass_input.focused = False
        self.confirm_input.focused = False
        self.app.audio.play("click")

    def _visible_inputs(self) -> list[TextInput]:
        return [self.user_input, self.pass_input] + ([self.confirm_input] if self.mode == "register" else [])

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_TAB:
            visible = self._visible_inputs()
            focused = next((f for f in visible if f.focused), None)
            idx = visible.index(focused) if focused else -1
            for field in self.inputs:
                field.focused = False
            visible[(idx + 1) % len(visible)].focused = True
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for mode, rect in self.tabs.items():
                if rect.collidepoint(event.pos):
                    self.set_mode(mode)
                    return
            if self.mode == "register":
                for avatar_id, rect in self.avatar_rects.items():
                    if rect.collidepoint(event.pos):
                        self.avatar_choice = avatar_id
                        self.app.audio.play("click")
                        return
        for field in self.inputs:
            if field.handle_event(event):
                return
        self.submit_button.handle_event(event)

    def update(self, dt: float) -> None:
        self.time += dt
        self.appear = min(1.0, self.appear + dt * 2.5)
        self.backdrop.update(dt)
        self.shake = max(0.0, self.shake - dt * 4)
        for field in self.inputs:
            field.update(dt)

    # -- Dibujo -------------------------------------------------------------
    def draw(self, surface: pygame.Surface) -> None:
        self.backdrop.draw(surface)
        # Tarjeta decorativa de integral (fondo izquierdo).
        self._draw_left(surface)
        # Panel de acceso.
        self._draw_panel(surface)

    def _draw_left(self, surface: pygame.Surface) -> None:
        t = self.time
        appear = ease_out_cubic(self.appear)
        xoff = (1 - appear) * -26
        # Marca.
        draw_logo_mark(surface, (108 + xoff, 126), 64, time_s=t)
        self.app.fonts.draw(
            surface, "INTEGRALIA", 45, C.TEXT, (162 + xoff, 90), "topleft", "black"
        )
        self.app.fonts.draw(
            surface, "EL TABLERO DEL CÁLCULO", 11, C.CYAN, (164 + xoff, 148), "topleft", "bold"
        )
        # Titular.
        y = 222
        self.app.fonts.draw(surface, "Aprende cálculo", 50, C.TEXT, (72 + xoff, y), "topleft", "black")
        self.app.fonts.draw(
            surface, "jugando.", 62, C.CYAN, (70 + xoff, y + 52), "topleft", "black"
        )
        self.app.fonts.draw(
            surface,
            "un tablero donde cada integral es una jugada.",
            18,
            C.TEXT_SOFT,
            (74 + xoff, y + 128),
            "topleft",
            "medium",
        )
        body = (
            "Sube por escaleras, esquiva toboganes y usa tus vidas y rachas "
            "para llegar a la casilla 100. Aprende con explicaciones después "
            "de cada respuesta."
        )
        font = self.app.fonts.get(14, "regular")
        yy = y + 164
        for line in wrap_text(body, font, 520):
            self.app.fonts.draw(surface, line, 14, C.MUTED, (76 + xoff, yy))
            yy += 21

        # Características.
        features = [
            ("∫", "100 casillas", "5 tipos de reto con dificultad progresiva", C.CYAN),
            ("♦", "3 vidas + rachas", "Escaleras y toboganes dinámicos", C.PINK),
            ("◈", "4 modalidades", "Selección, gráficas, razonamiento y cálculo", C.GOLD),
        ]
        fy = 470
        for glyph, title, subtitle, color in features:
            rect = pygame.Rect(74 + int(xoff), fy, 36, 36)
            pygame.draw.rect(surface, (23, 34, 66), rect, border_radius=10)
            pygame.draw.rect(surface, (*color, 90), rect, width=1, border_radius=10)
            self.app.fonts.draw(surface, glyph, 18, color, rect.center, "center", "bold")
            self.app.fonts.draw(surface, title, 14, C.TEXT_SOFT, (122 + xoff, fy - 1), "topleft", "bold")
            self.app.fonts.draw(surface, subtitle, 11, C.DIM, (122 + xoff, fy + 18))
            fy += 54

        # Mini tarjeta de ecuación.
        card = pygame.Rect(72 + int(xoff), 640, 492, 112)
        draw_panel(surface, card, fill=(13, 21, 44), alpha=225, border=(41, 58, 101), radius=16)
        self.app.fonts.draw(surface, "∫₀² 3x² dx = 8", 25, C.TEXT, (card.x + 20, card.y + 18), "topleft", "regular", math=True)
        self.app.fonts.draw(surface, "Regla de la potencia · nivel 1", 10, C.MUTED, (card.x + 22, card.y + 54), "topleft", "bold")
        # Check.
        circle = (card.x + 28, card.y + 86)
        pygame.draw.circle(surface, (24, 91, 70), circle, 10)
        pygame.draw.circle(surface, C.GREEN, circle, 10, 1)
        self.app.fonts.draw(surface, "✓", 10, C.GREEN, circle, "center", "bold")
        self.app.fonts.draw(surface, "¡Correcto! +1 racha", 10, C.GREEN, (card.x + 46, card.y + 81), "topleft", "semibold")
        # Mini gráfica.
        graph = pygame.Rect(card.right - 128, card.y + 20, 104, 72)
        pygame.draw.rect(surface, (9, 15, 32), graph, border_radius=10)
        pygame.draw.line(surface, (40, 55, 95), (graph.x + 10, graph.bottom - 12), (graph.right - 8, graph.bottom - 12), 1)
        pygame.draw.line(surface, (40, 55, 95), (graph.x + 12, graph.y + 10), (graph.x + 12, graph.bottom - 12), 1)
        pts = []
        for i in range(31):
            t2 = i / 30
            px = graph.x + 14 + t2 * (graph.width - 24)
            py = graph.bottom - 14 - (t2**2) * (graph.height - 28)
            pts.append((px, py))
        pygame.draw.polygon(
            surface,
            (*C.CYAN, 35),
            [(graph.x + 14, graph.bottom - 14)] + pts + [(graph.right - 10, graph.bottom - 14)],
        )
        pygame.draw.lines(surface, C.CYAN, False, pts, 2)

    def _draw_panel(self, surface: pygame.Surface) -> None:
        shake_x = int(math.sin(self.time * 45) * 6 * self.shake)
        panel = self.panel.move(shake_x, 0)
        draw_glow(surface, panel.center, 330, C.VIOLET, 52)
        draw_panel(
            surface,
            panel,
            fill=(16, 24, 50),
            alpha=246,
            border=(52, 69, 118),
            radius=22,
            shadow=True,
        )
        # Franja superior de acento.
        strip = pygame.Rect(panel.x + 20, panel.y, panel.width - 40, 3)
        draw_gradient_rect(surface, strip, C.CYAN, C.VIOLET, 2)
        x = panel.x + 36
        w = panel.width - 72
        # Título.
        if self.mode == "login":
            title = "Bienvenido de nuevo"
            subtitle = "Inicia sesión para continuar tu recorrido."
        else:
            title = "Crea tu jugador"
            subtitle = "Tu progreso se guarda en este dispositivo."
        self.app.fonts.draw(surface, "ACCESO AL TABLERO", 9, C.CYAN, (x, panel.y + 27), "topleft", "bold")
        self.app.fonts.draw(surface, title, 25, C.TEXT, (x, panel.y + 45), "topleft", "black")
        self.app.fonts.draw(surface, subtitle, 12, C.MUTED, (x, panel.y + 76))

        # Tabs.
        tab_bg = pygame.Rect(x, 156, w, 42)
        pygame.draw.rect(surface, (12, 19, 40), tab_bg, border_radius=11)
        pygame.draw.rect(surface, (37, 51, 91), tab_bg, width=1, border_radius=11)
        for mode, rect in self.tabs.items():
            rect = rect.move(shake_x, 0)
            active = mode == self.mode
            if active:
                draw_gradient_rect(surface, rect.inflate(-4, -4), (44, 73, 132), (30, 48, 96), 8)
                pygame.draw.rect(surface, C.CYAN, rect.inflate(-4, -4), width=1, border_radius=8)
            label = "INGRESAR" if mode == "login" else "REGISTRARME"
            color = C.TEXT if active else C.MUTED
            self.app.fonts.draw(surface, label, 11, color, rect.center, "center", "bold")

        # Formulario.
        if self.mode == "login":
            self.user_input.rect = pygame.Rect(x, 250, w, 52)
            self.pass_input.rect = pygame.Rect(x, 318, w, 52)
            self.user_input.draw(surface, self.app.fonts, self.app.mouse)
            self.pass_input.draw(surface, self.app.fonts, self.app.mouse)
            self.submit_button.rect = pygame.Rect(x, 414, w, 54)
            self._draw_error(surface, x, 388, w)
            self.submit_button.draw(surface, self.app.fonts, self.app.mouse)
            # Enlace secundario.
            self.app.fonts.draw(
                surface, "¿Primera vez? Crea tu cuenta en la pestaña de arriba.", 11, C.DIM,
                (x + w // 2, 486), "center",
            )
            # Nota de privacidad.
            note = pygame.Rect(x, 520, w, 144)
            draw_panel(surface, note, fill=(12, 19, 39), alpha=230, border=(37, 52, 92), radius=13, shadow=False)
            self.app.fonts.draw(surface, "◈  TU RECORRIDO, A SALVO", 9, C.GOLD, (note.x + 16, note.y + 14), "topleft", "bold")
            note_text = (
                "Cada respuesta, racha y partida se guarda en una base de datos "
                "documental local. Sin servidores ni anuncios."
            )
            yy = note.y + 36
            for line in wrap_text(note_text, self.app.fonts.get(11, "regular"), w - 32):
                self.app.fonts.draw(surface, line, 11, C.MUTED, (note.x + 16, yy))
                yy += 17
            self.app.fonts.draw(surface, "Contraseñas protegidas con PBKDF2-SHA256", 10, C.DIM, (note.x + 16, note.bottom - 24))
        else:
            self.user_input.rect = pygame.Rect(x, 236, w, 52)
            self.pass_input.rect = pygame.Rect(x, 304, w, 52)
            self.confirm_input.rect = pygame.Rect(x, 372, w, 52)
            self.user_input.draw(surface, self.app.fonts, self.app.mouse)
            self.pass_input.draw(surface, self.app.fonts, self.app.mouse)
            self.confirm_input.draw(surface, self.app.fonts, self.app.mouse)
            self.app.fonts.draw(surface, "ELIGE TU PIEZA", 9, C.MUTED, (x, 434), "topleft", "bold")
            for avatar in C.AVATARS:
                rect = self.avatar_rects[avatar["id"]].move(shake_x, 0)
                selected = avatar["id"] == self.avatar_choice
                if selected:
                    draw_glow(surface, rect.center, 36, avatar["color"], 85)
                    pygame.draw.rect(surface, avatar["color"], rect.inflate(8, 8), width=2, border_radius=16)
                pygame.draw.rect(surface, (12, 19, 39), rect, border_radius=14)
                pygame.draw.rect(surface, (44, 59, 101), rect, width=1, border_radius=14)
                image = avatar_surface(avatar["id"], 46, selected)
                surface.blit(image, image.get_rect(center=rect.center))
            meta = avatar_meta(self.avatar_choice)
            self.app.fonts.draw(
                surface, f"{meta['name']} · pieza {C.AVATARS.index(meta)+1:02d}", 10, meta["color"],
                (x + w // 2, 526), "center", "semibold",
            )
            self.submit_button.rect = pygame.Rect(x, 566, w, 54)
            self.submit_button.label = "CREAR CUENTA"
            self._draw_error(surface, x, 540, w)
            self.submit_button.draw(surface, self.app.fonts, self.app.mouse)
            self.app.fonts.draw(
                surface, "Al registrarte aceptas que tus datos se guarden localmente.", 10, C.DIM,
                (x + w // 2, 638), "center",
            )
        # Botón pie de panel (login) / volver (register).
        self.app.fonts.draw(
            surface,
            "F9 sonido   ·   F10 música   ·   F11 pantalla completa",
            9,
            (77, 91, 126),
            (panel.centerx, panel.bottom - 22),
            "center",
        )

    def _draw_error(self, surface: pygame.Surface, x: int, y: int, w: int) -> None:
        if self.error:
            self.app.fonts.draw(surface, "⚠  " + fit_text(self.error, self.app.fonts.get(11, "semibold"), w), 11, C.RED, (x, y))
        else:
            self.app.fonts.draw(surface, "Tu sesión es local a este dispositivo.", 10, (87, 102, 140), (x, y + 2))
