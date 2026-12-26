"""Widgets reutilizables: botones, campos, avisos y partículas."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Callable, Iterable

import pygame

from . import config as C
from .assets import FontBook
from .utils import (
    blend,
    clamp,
    draw_glow,
    draw_panel,
    draw_text,
    ease_out_cubic,
    ease_out_back,
    fit_text,
    lerp,
    pulse,
    wrap_text,
)


def draw_dim(surface: pygame.Surface, alpha: int = 170) -> None:
    overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    overlay.fill((3, 6, 16, alpha))
    surface.blit(overlay, (0, 0))


class Button:
    def __init__(
        self,
        rect: pygame.Rect | tuple[int, int, int, int],
        label: str,
        *,
        kind: str = "primary",
        font_size: int = 15,
        radius: int = 12,
        callback: Callable[[], None] | None = None,
        enabled: bool = True,
        icon: str = "",
        shortcut: str = "",
        tooltip: str = "",
    ) -> None:
        self.rect = pygame.Rect(rect)
        self.label = label
        self.kind = kind
        self.font_size = font_size
        self.radius = radius
        self.callback = callback
        self.enabled = enabled
        self.icon = icon
        self.shortcut = shortcut
        self.tooltip = tooltip
        self.hover = False
        self.pressed = False

    def update(self, mouse: tuple[int, int], dt: float = 0.016) -> None:
        self.hover = self.enabled and self.rect.collidepoint(mouse)

    def handle_event(self, event: pygame.event.Event) -> bool:
        if not self.enabled:
            return False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self.pressed = True
                return True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            was = self.pressed
            self.pressed = False
            if was and self.rect.collidepoint(event.pos):
                if self.callback:
                    self.callback()
                return True
        return False

    def draw(self, surface: pygame.Surface, fonts: FontBook, mouse: tuple[int, int]) -> None:
        self.hover = self.enabled and self.rect.collidepoint(mouse)
        rect = self.rect.move(0, -1 if self.hover else 0)
        if self.pressed and self.hover:
            rect = rect.move(0, 1)
        if not self.enabled:
            fill_top, fill_bottom = (34, 42, 67), (24, 31, 51)
            fg = (112, 126, 160)
            border = (45, 55, 84)
        elif self.kind == "primary":
            fill_top, fill_bottom = (78, 235, 255), (114, 91, 255)
            fg = (8, 15, 34)
            border = (130, 241, 255)
        elif self.kind == "gold":
            fill_top, fill_bottom = (255, 224, 131), (226, 155, 52)
            fg = (45, 28, 7)
            border = (255, 235, 170)
        elif self.kind == "danger":
            fill_top, fill_bottom = (255, 113, 135), (190, 49, 78)
            fg = (255, 245, 248)
            border = (255, 145, 163)
        elif self.kind == "success":
            fill_top, fill_bottom = (90, 245, 190), (23, 156, 112)
            fg = (6, 33, 24)
            border = (145, 255, 213)
        elif self.kind == "ghost":
            fill_top, fill_bottom = (30, 42, 78), (23, 33, 63)
            fg = C.TEXT_SOFT
            border = C.BORDER
        else:
            fill_top, fill_bottom = (37, 49, 89), (27, 38, 71)
            fg = C.TEXT
            border = C.BORDER_LIGHT

        if self.hover and self.enabled:
            if self.kind == "primary":
                glow_color = C.CYAN
            elif self.kind == "gold":
                glow_color = C.GOLD
            elif self.kind == "danger":
                glow_color = C.RED
            elif self.kind == "success":
                glow_color = C.GREEN
            else:
                glow_color = C.BLUE
            draw_glow(surface, rect.center, max(rect.width // 2, 30), glow_color, 55)
            fill_top = tuple(min(255, v + 10) for v in fill_top)
            fill_bottom = tuple(min(255, v + 8) for v in fill_bottom)

        from .utils import draw_shadow, draw_gradient_rect

        draw_shadow(surface, rect, radius=self.radius, alpha=55, offset=(0, 5), spread=4)
        draw_gradient_rect(surface, rect, fill_top, fill_bottom, self.radius)
        pygame.draw.rect(surface, border, rect, width=1, border_radius=self.radius)
        pygame.draw.line(
            surface,
            (*tuple(min(255, v + 30) for v in fill_top), 180),
            (rect.x + self.radius, rect.y + 1),
            (rect.right - self.radius, rect.y + 1),
            1,
        )
        label = self.label
        if self.icon:
            label = f"{self.icon}  {label}"
        if self.shortcut:
            label = f"{label}   {self.shortcut}"
        font = fonts.get(self.font_size, "bold" if self.kind in {"primary", "gold", "danger", "success"} else "semibold")
        text = fit_text(label, font, rect.width - 20)
        image = font.render(text, True, fg)
        surface.blit(image, image.get_rect(center=rect.center))


class IconButton:
    def __init__(
        self,
        rect: pygame.Rect | tuple[int, int, int, int],
        glyph: str,
        callback: Callable[[], None] | None = None,
        *,
        tooltip: str = "",
        active: bool = True,
        size: int = 18,
        color: tuple[int, int, int] | None = None,
    ) -> None:
        self.rect = pygame.Rect(rect)
        self.glyph = glyph
        self.callback = callback
        self.tooltip = tooltip
        self.active = active
        self.size = size
        self.color = color
        self.hover = False
        self.pressed = False

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self.pressed = True
                return True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            was = self.pressed
            self.pressed = False
            if was and self.rect.collidepoint(event.pos):
                if self.callback:
                    self.callback()
                return True
        return False

    def draw(self, surface: pygame.Surface, fonts: FontBook, mouse: tuple[int, int]) -> None:
        self.hover = self.rect.collidepoint(mouse)
        if self.hover:
            draw_glow(surface, self.rect.center, 24, self.color or C.CYAN, 55)
        bg = (29, 42, 79) if self.hover else (22, 32, 62)
        pygame.draw.rect(surface, bg, self.rect, border_radius=10)
        pygame.draw.rect(surface, C.BORDER if not self.hover else (81, 111, 180), self.rect, width=1, border_radius=10)
        color = self.color or (C.TEXT_SOFT if self.active else C.DIM)
        fonts.draw(surface, self.glyph, self.size, color, self.rect.center, "center", "bold")


class TextInput:
    def __init__(
        self,
        rect: pygame.Rect | tuple[int, int, int, int],
        placeholder: str = "",
        *,
        password: bool = False,
        max_length: int = 64,
        on_submit: Callable[[], None] | None = None,
        label: str = "",
    ) -> None:
        self.rect = pygame.Rect(rect)
        self.placeholder = placeholder
        self.password = password
        self.max_length = max_length
        self.on_submit = on_submit
        self.label = label
        self.text = ""
        self.focused = False
        self.error = ""
        self.cursor = 0
        self._blink = 0.0
        self._eye_hover = False
        self._drag = False

    def set_error(self, message: str) -> None:
        self.error = message

    def clear(self) -> None:
        self.text = ""
        self.cursor = 0
        self.error = ""

    def _eye_rect(self) -> pygame.Rect:
        return pygame.Rect(self.rect.right - 34, self.rect.centery - 10, 22, 20)

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            was_focused = self.focused
            if self.rect.collidepoint(event.pos):
                self.focused = True
                self._blink = 0.0
                if self._eye_rect().collidepoint(event.pos):
                    self.password = not self.password
                elif not was_focused:
                    self.cursor = len(self.text)
                return True
            else:
                self.focused = False
            return False
        if event.type == pygame.KEYDOWN and self.focused:
            self._blink = 0.0
            if event.key == pygame.K_BACKSPACE:
                if self.cursor > 0:
                    self.text = self.text[: self.cursor - 1] + self.text[self.cursor :]
                    self.cursor -= 1
                return True
            if event.key == pygame.K_DELETE:
                self.text = self.text[: self.cursor] + self.text[self.cursor + 1 :]
                return True
            if event.key == pygame.K_LEFT:
                self.cursor = max(0, self.cursor - 1)
                return True
            if event.key == pygame.K_RIGHT:
                self.cursor = min(len(self.text), self.cursor + 1)
                return True
            if event.key == pygame.K_HOME:
                self.cursor = 0
                return True
            if event.key == pygame.K_END:
                self.cursor = len(self.text)
                return True
            if event.key in {pygame.K_RETURN, pygame.K_KP_ENTER}:
                if self.on_submit:
                    self.on_submit()
                return True
            if event.key == pygame.K_TAB:
                return False
            if event.unicode and event.unicode.isprintable() and len(self.text) < self.max_length:
                if not (event.mod & pygame.KMOD_CTRL):
                    self.text = self.text[: self.cursor] + event.unicode + self.text[self.cursor :]
                    self.cursor += 1
                return True
        return False

    def update(self, dt: float) -> None:
        self._blink = (self._blink + dt) % 1.0

    def draw(self, surface: pygame.Surface, fonts: FontBook, mouse: tuple[int, int]) -> None:
        if self.label:
            fonts.draw(surface, self.label, 11, C.MUTED, (self.rect.x + 2, self.rect.y - 20), "topleft", "semibold")
        border = C.CYAN if self.focused else (C.RED if self.error else C.BORDER)
        if self.focused:
            draw_glow(surface, self.rect.center, max(40, self.rect.width // 3), C.CYAN, 25)
        pygame.draw.rect(surface, (14, 22, 45), self.rect, border_radius=12)
        pygame.draw.rect(surface, border, self.rect, width=2 if self.focused else 1, border_radius=12)
        pygame.draw.line(
            surface,
            (35, 50, 91),
            (self.rect.x + 12, self.rect.bottom - 1),
            (self.rect.right - 12, self.rect.bottom - 1),
            1,
        )
        font = fonts.get(14, "medium")
        display = self.text
        if self.password:
            display = "•" * len(self.text)
        shown = display
        if not shown and not self.focused:
            shown = ""
        if not shown and self.focused:
            shown = ""
        text_color = C.TEXT if self.text else C.DIM
        fake = shown or self.placeholder
        # Recorte horizontal si el texto es muy largo.
        max_text_w = self.rect.width - (56 if self.password else 28)
        cursor_px = font.size(shown[: self.cursor])[0] if shown else 0
        offset = 0
        if cursor_px > max_text_w:
            offset = cursor_px - max_text_w
        clip = surface.get_clip()
        surface.set_clip(pygame.Rect(self.rect.x + 14, self.rect.y, max_text_w, self.rect.height))
        color = text_color if shown else C.DIM
        font_image = font.render(fake, True, color)
        surface.blit(font_image, (self.rect.x + 14 - offset, self.rect.centery - font_image.get_height() // 2))
        if self.focused and self._blink < 0.55:
            cx = self.rect.x + 14 + cursor_px - offset
            pygame.draw.line(
                surface,
                C.CYAN,
                (cx, self.rect.centery - 10),
                (cx, self.rect.centery + 10),
                2,
            )
        surface.set_clip(clip)
        if self.password:
            eye = self._eye_rect()
            self._eye_hover = eye.collidepoint(mouse)
            col = C.CYAN if self._eye_hover else C.MUTED
            if self.password:
                pygame.draw.ellipse(surface, col, (eye.x + 2, eye.y + 5, 18, 10), 1)
                pygame.draw.circle(surface, col, (eye.centerx, eye.centery + 1), 2)
            else:
                pygame.draw.ellipse(surface, col, (eye.x + 2, eye.y + 5, 18, 10), 1)
                pygame.draw.line(surface, col, (eye.x + 4, eye.y + 15), (eye.x + 18, eye.y + 4), 1)
                pygame.draw.circle(surface, col, (eye.centerx, eye.centery + 1), 2)


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float
    color: tuple[int, int, int]
    size: float
    gravity: float = 260.0
    drag: float = 0.985
    shape: str = "circle"
    rotation: float = 0.0
    spin: float = 0.0


class ParticleSystem:
    def __init__(self, seed: int | None = None) -> None:
        self.rng = random.Random(seed)
        self.particles: list[Particle] = []

    def burst(
        self,
        center: tuple[float, float],
        colors: Iterable[tuple[int, int, int]],
        count: int = 26,
        speed: tuple[float, float] = (90, 260),
        size: tuple[float, float] = (2, 4.5),
        gravity: float = 280,
        shape: str = "circle",
        life: tuple[float, float] = (0.45, 1.1),
    ) -> None:
        colors = list(colors)
        for _ in range(count):
            ang = self.rng.uniform(0, math.tau)
            sp = self.rng.uniform(*speed)
            lf = self.rng.uniform(*life)
            self.particles.append(
                Particle(
                    x=center[0],
                    y=center[1],
                    vx=math.cos(ang) * sp,
                    vy=math.sin(ang) * sp - self.rng.uniform(0, 60),
                    life=lf,
                    max_life=lf,
                    color=self.rng.choice(colors),
                    size=self.rng.uniform(*size),
                    gravity=gravity,
                    shape=shape,
                    rotation=self.rng.uniform(0, math.tau),
                    spin=self.rng.uniform(-6, 6),
                )
            )
        if len(self.particles) > 700:
            self.particles = self.particles[-700:]

    def confetti(self, rect: pygame.Rect, count: int = 45) -> None:
        palette = [C.CYAN, C.VIOLET, C.PINK, C.GOLD, C.GREEN, C.BLUE, C.ORANGE]
        for _ in range(count):
            lf = self.rng.uniform(1.2, 2.4)
            self.particles.append(
                Particle(
                    x=self.rng.uniform(rect.left, rect.right),
                    y=self.rng.uniform(rect.top - 40, rect.top),
                    vx=self.rng.uniform(-40, 40),
                    vy=self.rng.uniform(40, 130),
                    life=lf,
                    max_life=lf,
                    color=self.rng.choice(palette),
                    size=self.rng.uniform(3, 7),
                    gravity=110,
                    drag=0.995,
                    shape="rect",
                    rotation=self.rng.uniform(0, math.tau),
                    spin=self.rng.uniform(-5, 5),
                )
            )

    def update(self, dt: float) -> None:
        alive: list[Particle] = []
        for p in self.particles:
            p.life -= dt
            if p.life <= 0:
                continue
            p.vy += p.gravity * dt
            p.vx *= p.drag
            p.vy *= p.drag
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.rotation += p.spin * dt
            alive.append(p)
        self.particles = alive

    def draw(self, surface: pygame.Surface) -> None:
        for p in self.particles:
            alpha = int(255 * clamp(p.life / p.max_life, 0, 1))
            if p.shape == "rect":
                size = max(1, int(p.size))
                rect = pygame.Rect(0, 0, size, max(1, int(size * 0.55)))
                part = pygame.Surface((size + 2, size + 2), pygame.SRCALPHA)
                pygame.draw.rect(part, (*p.color, alpha), (1, 1, size, max(1, int(size * 0.55))), border_radius=1)
                part = pygame.transform.rotate(part, math.degrees(p.rotation))
                surface.blit(part, part.get_rect(center=(int(p.x), int(p.y))))
            else:
                radius = max(1, int(p.size * (0.5 + 0.5 * p.life / p.max_life)))
                dot = pygame.Surface((radius * 2 + 2, radius * 2 + 2), pygame.SRCALPHA)
                pygame.draw.circle(dot, (*p.color, alpha), (radius + 1, radius + 1), radius)
                surface.blit(dot, (int(p.x - radius - 1), int(p.y - radius - 1)))


@dataclass
class FloatingText:
    text: str
    x: float
    y: float
    color: tuple[int, int, int]
    life: float = 1.4
    max_life: float = 1.4
    size: int = 18
    weight: str = "black"


class FloatingTexts:
    def __init__(self) -> None:
        self.items: list[FloatingText] = []

    def add(self, text: str, pos: tuple[float, float], color: tuple[int, int, int], size: int = 18) -> None:
        self.items.append(FloatingText(text, pos[0], pos[1], color, size=size))

    def update(self, dt: float) -> None:
        for item in self.items:
            item.life -= dt
            item.y -= 45 * dt
        self.items = [i for i in self.items if i.life > 0]

    def draw(self, surface: pygame.Surface, fonts: FontBook) -> None:
        for item in self.items:
            alpha = int(255 * clamp(item.life / item.max_life, 0, 1))
            fonts.draw(
                surface,
                item.text,
                item.size,
                item.color,
                (item.x, item.y),
                "center",
                item.weight,
                alpha=alpha,
            )


class Toast:
    def __init__(self) -> None:
        self.message = ""
        self.color = C.TEXT
        self.time = 0.0
        self.duration = 2.6

    def show(self, message: str, color: tuple[int, int, int] = C.TEXT, duration: float = 2.6) -> None:
        self.message = message
        self.color = color
        self.time = duration
        self.duration = duration

    def update(self, dt: float) -> None:
        self.time = max(0.0, self.time - dt)

    def draw(self, surface: pygame.Surface, fonts: FontBook) -> None:
        if self.time <= 0:
            return
        alpha = int(255 * min(1.0, self.time / 0.3))
        font = fonts.get(13, "semibold")
        text = fit_text(self.message, font, 900)
        w = font.size(text)[0] + 44
        rect = pygame.Rect((surface.get_width() - w) // 2, 16, w, 38)
        panel = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(panel, (11, 18, 39, min(245, alpha)), panel.get_rect(), border_radius=19)
        pygame.draw.rect(panel, (*self.color, min(180, alpha)), panel.get_rect(), width=1, border_radius=19)
        surface.blit(panel, rect.topleft)
        fonts.draw(surface, text, 13, self.color, rect.center, "center", "semibold", alpha=alpha)


def draw_tooltip(
    surface: pygame.Surface,
    fonts: FontBook,
    text: str,
    pos: tuple[int, int],
    *,
    max_width: int = 280,
) -> None:
    font = fonts.get(12, "medium")
    lines = wrap_text(text, font, max_width - 24)
    w = max_width
    h = 18 + len(lines) * 16
    rect = pygame.Rect(pos[0] + 14, pos[1] + 16, w, h)
    if rect.right > surface.get_width() - 10:
        rect.right = surface.get_width() - 10
    if rect.bottom > surface.get_height() - 10:
        rect.bottom = surface.get_height() - 10
    draw_panel(surface, rect, fill=(10, 17, 36), alpha=250, border=C.BORDER, radius=10, shadow=True)
    y = rect.y + 9
    for line in lines:
        fonts.draw(surface, line, 11, C.TEXT_SOFT, (rect.x + 12, y))
        y += 16


def draw_empty_state(
    surface: pygame.Surface,
    fonts: FontBook,
    rect: pygame.Rect,
    title: str,
    subtitle: str,
    glyph: str = "∫",
) -> None:
    fonts.draw(surface, glyph, 54, (69, 91, 146), rect.center, "center", "regular", math=True)
    fonts.draw(surface, title, 17, C.TEXT_SOFT, (rect.centerx, rect.centery + 46), "center", "bold")
    font = fonts.get(12, "regular")
    lines = wrap_text(subtitle, font, rect.width - 30)
    y = rect.centery + 72
    for line in lines:
        fonts.draw(surface, line, 12, C.MUTED, (rect.centerx, y), "center")
        y += 17


def draw_stat(
    surface: pygame.Surface,
    fonts: FontBook,
    rect: pygame.Rect,
    label: str,
    value: str,
    *,
    accent: tuple[int, int, int] = C.CYAN,
    glyph: str = "",
) -> None:
    fonts.draw(surface, value, 26, C.TEXT, (rect.x + 14, rect.y + 12), "topleft", "black")
    fonts.draw(surface, label.upper(), 9, C.MUTED, (rect.x + 14, rect.bottom - 22), "topleft", "bold")
    if glyph:
        fonts.draw(surface, glyph, 18, accent, (rect.right - 16, rect.y + 16), "topright", "bold")


def draw_key_hint(surface: pygame.Surface, fonts: FontBook, rect: pygame.Rect, key: str, text: str) -> None:
    key_font = fonts.get(10, "bold")
    key_w = max(22, key_font.size(key)[0] + 12)
    key_rect = pygame.Rect(rect.x, rect.y + (rect.height - 22) // 2, key_w, 22)
    pygame.draw.rect(surface, (27, 39, 75), key_rect, border_radius=6)
    pygame.draw.rect(surface, (59, 79, 132), key_rect, width=1, border_radius=6)
    fonts.draw(surface, key, 10, C.TEXT_SOFT, key_rect.center, "center", "bold")
    fonts.draw(surface, text, 11, C.MUTED, (key_rect.right + 8, rect.centery), "midleft")
