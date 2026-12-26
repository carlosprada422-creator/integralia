"""Fuentes, avatares y fondos generados en tiempo de ejecución."""
from __future__ import annotations

import math
import random
from functools import lru_cache

import pygame

from . import config as C
from .utils import clamp, draw_glow, glow_surface, lerp, make_vertical_gradient, pulse


# ---------------------------------------------------------------------------
# Fuentes
# ---------------------------------------------------------------------------
_FONT_FILES = {
    "regular": "Lato-Regular.ttf",
    "medium": "Lato-Medium.ttf",
    "semibold": "Lato-Semibold.ttf",
    "bold": "Lato-Bold.ttf",
    "black": "Lato-Black.ttf",
    "italic": "Lato-Italic.ttf",
    "math": "DejaVuSans.ttf",
    "math_bold": "DejaVuSans-Bold.ttf",
}


class FontBook:
    def __init__(self) -> None:
        self._fonts: dict[tuple[str, int], pygame.font.Font] = {}
        self._cache: dict[tuple, pygame.Surface] = {}
        self._fallback_warned: set[str] = set()

    def get(self, size: int, weight: str = "regular", math: bool = False) -> pygame.font.Font:
        if math:
            weight = "math_bold" if weight in {"bold", "black", "semibold"} else "math"
        elif weight not in _FONT_FILES:
            weight = "regular"
        key = (weight, max(8, int(size)))
        font = self._fonts.get(key)
        if font is None:
            path = C.FONT_DIR / _FONT_FILES.get(weight, _FONT_FILES["regular"])
            try:
                font = pygame.font.Font(str(path), max(8, int(size)))
            except Exception:
                font = pygame.font.SysFont("dejavusans", max(8, int(size)))
            self._fonts[key] = font
        return font

    def has_glyphs(self, font: pygame.font.Font, text: str) -> bool:
        try:
            return all(m is not None for m in font.metrics(text))
        except Exception:
            return True

    def render(
        self,
        text: str,
        size: int,
        color: tuple[int, int, int],
        weight: str = "regular",
        *,
        math: bool = False,
        alpha: int = 255,
    ) -> pygame.Surface:
        text = str(text)
        key = (text, size, color, weight, math, alpha)
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        font = self.get(size, weight, math)
        if not math and not self.has_glyphs(font, text):
            font = self.get(size, weight, math=True)
        try:
            surf = font.render(text, True, color)
        except Exception:
            surf = pygame.font.Font(None, size).render(text, True, color)
        if alpha < 255:
            surf = surf.copy()
            surf.set_alpha(alpha)
        if len(self._cache) > 5000:
            self._cache.clear()
        self._cache[key] = surf
        return surf

    def draw(
        self,
        surface: pygame.Surface,
        text: str,
        size: int,
        color: tuple[int, int, int],
        pos: tuple[float, float],
        anchor: str = "topleft",
        weight: str = "regular",
        *,
        math: bool = False,
        alpha: int = 255,
    ) -> pygame.Rect:
        image = self.render(text, size, color, weight, math=math, alpha=alpha)
        rect = image.get_rect()
        setattr(rect, anchor, (round(pos[0]), round(pos[1])))
        surface.blit(image, rect)
        return rect

    def size(self, text: str, size: int, weight: str = "regular", math: bool = False) -> tuple[int, int]:
        return self.get(size, weight, math).size(text)

    def wrap(
        self,
        text: str,
        size: int,
        max_width: int,
        weight: str = "regular",
        *,
        math: bool = False,
    ) -> list[str]:
        font = self.get(size, weight, math)
        out: list[str] = []
        for paragraph in str(text).split("\n"):
            if not paragraph:
                out.append("")
                continue
            words = paragraph.split(" ")
            line = ""
            for word in words:
                candidate = word if not line else f"{line} {word}"
                if font.size(candidate)[0] <= max_width or not line:
                    line = candidate
                else:
                    out.append(line)
                    line = word
            if line:
                out.append(line)
        return out


# ---------------------------------------------------------------------------
# Avatares
# ---------------------------------------------------------------------------
def avatar_meta(avatar_id: str) -> dict:
    return C.AVATAR_BY_ID.get(avatar_id, C.AVATARS[0])


@lru_cache(maxsize=256)
def avatar_surface(avatar_id: str, size: int, active: bool = False) -> pygame.Surface:
    """Pieza de juego estilizada, renderizada con supersampling."""
    meta = avatar_meta(avatar_id)
    color = meta["color"]
    shape = meta["shape"]
    scale = 4
    s = size * scale
    surf = pygame.Surface((s, s), pygame.SRCALPHA)

    # Halo / pedestal.
    if active:
        for i in range(8, 0, -1):
            r = int(s * 0.47 * (0.7 + i * 0.04))
            a = int(10 + i * 3)
            pygame.draw.circle(surf, (*color, a), (s // 2, s // 2), r)
    pad = int(s * 0.07)
    disc = pygame.Rect(pad, pad, s - pad * 2, s - pad * 2)
    # Sombra y disco.
    pygame.draw.circle(surf, (0, 0, 0, 95), (s // 2 + scale * 2, s // 2 + scale * 3), disc.width // 2)
    pygame.draw.circle(surf, (14, 21, 45, 255), disc.center, disc.width // 2)
    # Degradado del disco.
    for i in range(24, 0, -1):
        rr = int(disc.width / 2 * i / 24)
        t = 1 - i / 24
        col = (
            int(lerp(22, color[0] * 0.42, t)),
            int(lerp(30, color[1] * 0.42, t)),
            int(lerp(62, color[2] * 0.42, t)),
            255,
        )
        pygame.draw.circle(surf, col, disc.center, rr)
    pygame.draw.circle(surf, (*color, 255), disc.center, disc.width // 2, max(2, scale * 2))
    pygame.draw.arc(
        surf,
        (255, 255, 255, 110),
        pygame.Rect(disc.x + scale * 2, disc.y + scale * 2, disc.width - scale * 4, disc.height - scale * 4),
        math.radians(35),
        math.radians(145),
        scale,
    )

    cx, cy = s / 2, s / 2
    unit = s * 0.235
    light = tuple(min(255, int(v * 1.35 + 25)) for v in color)
    dark = tuple(max(0, int(v * 0.62)) for v in color)
    outline = (9, 14, 30)

    def poly(points, fill, width=0):
        pygame.draw.polygon(surf, fill, points, width)

    if shape in {"star", "comet"}:
        if shape == "comet":
            # Estela.
            for i in range(5, 0, -1):
                t = i / 5
                pygame.draw.circle(
                    surf,
                    (*color, int(40 + 25 * (1 - t))),
                    (int(cx - unit * 1.1 * t), int(cy + unit * 0.55 * t)),
                    max(2, int(unit * 0.26 * (1 - t * 0.6))),
                )
        # Estrella de cuatro puntas.
        pts = []
        for i in range(8):
            ang = -math.pi / 2 + i * math.pi / 4
            r = unit * (1.0 if i % 2 == 0 else 0.34)
            pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
        poly(pts, light)
        inner = []
        for i in range(8):
            ang = -math.pi / 2 + i * math.pi / 4
            r = unit * (0.72 if i % 2 == 0 else 0.24)
            inner.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
        poly(inner, color)
        pygame.draw.circle(surf, (255, 255, 255, 190), (int(cx - unit * 0.18), int(cy - unit * 0.2)), max(2, int(unit * 0.11)))
    elif shape == "triangle":
        pts = [(cx, cy - unit * 1.02), (cx + unit * 0.94, cy + unit * 0.78), (cx - unit * 0.94, cy + unit * 0.78)]
        poly(pts, light)
        pts2 = [(cx, cy - unit * 0.68), (cx + unit * 0.63, cy + unit * 0.52), (cx - unit * 0.63, cy + unit * 0.52)]
        poly(pts2, color)
        pygame.draw.polygon(surf, outline, pts, scale)
    elif shape == "hex":
        pts = []
        for i in range(6):
            ang = -math.pi / 2 + i * math.pi / 3
            pts.append((cx + math.cos(ang) * unit, cy + math.sin(ang) * unit))
        poly(pts, light)
        pts2 = []
        for i in range(6):
            ang = -math.pi / 2 + i * math.pi / 3
            pts2.append((cx + math.cos(ang) * unit * 0.7, cy + math.sin(ang) * unit * 0.7))
        poly(pts2, color)
        pygame.draw.circle(surf, (*outline, 255), disc.center, disc.width // 2, max(2, scale * 2))
    elif shape == "diamond":
        pts = [(cx, cy - unit * 1.1), (cx + unit * 0.82, cy), (cx, cy + unit * 1.1), (cx - unit * 0.82, cy)]
        poly(pts, light)
        pts2 = [(cx, cy - unit * 0.74), (cx + unit * 0.5, cy), (cx, cy + unit * 0.74), (cx - unit * 0.5, cy)]
        poly(pts2, color)
        draw_line = pygame.draw.line
        draw_line(surf, (255, 255, 255, 110), (cx, cy - unit * 0.6), (cx, cy + unit * 0.6), scale)
    elif shape == "orbit":
        pygame.draw.circle(surf, light, (int(cx), int(cy)), int(unit * 0.62))
        pygame.draw.circle(surf, color, (int(cx), int(cy)), int(unit * 0.43))
        pygame.draw.ellipse(
            surf,
            (*light, 255),
            pygame.Rect(int(cx - unit * 1.1), int(cy - unit * 0.38), int(unit * 2.2), int(unit * 0.76)),
            max(2, scale),
        )
        pygame.draw.circle(surf, (*light, 255), (int(cx + unit * 0.92), int(cy - unit * 0.2)), max(2, int(unit * 0.16)))

    # Pequeño brillo frontal.
    pygame.draw.circle(surf, (255, 255, 255, 45), (int(cx - unit * 0.18), int(cy - unit * 0.3)), max(2, int(unit * 0.14)))
    return pygame.transform.smoothscale(surf, (size, size))


def draw_avatar(
    surface: pygame.Surface,
    avatar_id: str,
    center: tuple[float, float],
    size: int,
    *,
    active: bool = False,
    shadow: bool = True,
) -> pygame.Rect:
    if shadow:
        draw_glow(surface, center, int(size * 0.62), avatar_meta(avatar_id)["color"], 60 if not active else 100)
    image = avatar_surface(avatar_id, size, active)
    rect = image.get_rect(center=(round(center[0]), round(center[1])))
    surface.blit(image, rect)
    return rect


# ---------------------------------------------------------------------------
# Fondo animado
# ---------------------------------------------------------------------------
_MATH_GLYPHS = ["∫", "π", "∑", "√", "∞", "Δ", "≈", "∂", "λ", "θ", "e", "x²"]


class Backdrop:
    """Fondo con degradado, retícula, auroras y símbolos flotantes."""

    def __init__(self, size: tuple[int, int], variant: str = "auth", seed: int = 7) -> None:
        self.size = size
        self.variant = variant
        self.rng = random.Random(seed + (0 if variant == "auth" else 13))
        self.base = self._build_base()
        self.symbols = [
            {
                "text": self.rng.choice(_MATH_GLYPHS),
                "x": self.rng.uniform(0.02, 0.98),
                "y": self.rng.uniform(0.05, 0.95),
                "size": self.rng.randint(14, 34),
                "speed": self.rng.uniform(0.08, 0.25),
                "phase": self.rng.uniform(0, math.tau),
                "alpha": self.rng.randint(18, 48),
            }
            for _ in range(24 if variant == "auth" else 16)
        ]
        self.particles = [
            {
                "x": self.rng.uniform(0, 1),
                "y": self.rng.uniform(0, 1),
                "r": self.rng.uniform(0.6, 1.8),
                "speed": self.rng.uniform(0.008, 0.03),
                "phase": self.rng.uniform(0, math.tau),
                "color": self.rng.choice([C.CYAN, C.VIOLET, C.PINK, C.GOLD]),
            }
            for _ in range(46)
        ]
        self.time = 0.0

    def _build_base(self) -> pygame.Surface:
        w, h = self.size
        base = pygame.Surface((w, h)).convert()
        for y in range(h):
            t = y / max(1, h - 1)
            # Un tono ligeramente violeta en el centro.
            col = (
                int(lerp(C.BG_TOP[0], C.BG_BOTTOM[0], t)),
                int(lerp(C.BG_TOP[1], C.BG_BOTTOM[1], t)),
                int(lerp(C.BG_TOP[2], C.BG_BOTTOM[2], t)),
            )
            pygame.draw.line(base, col, (0, y), (w, y))
        # Retícula.
        grid = pygame.Surface((w, h), pygame.SRCALPHA)
        step = 44
        for x in range(0, w, step):
            pygame.draw.line(grid, (255, 255, 255, 5), (x, 0), (x, h))
        for y in range(0, h, step):
            pygame.draw.line(grid, (255, 255, 255, 5), (0, y), (w, y))
        base.blit(grid, (0, 0))
        # Puntos de referencia.
        for x in range(0, w, step):
            for y in range(0, h, step):
                pygame.draw.circle(grid, (100, 130, 200, 12), (x, y), 1)
        base.blit(grid, (0, 0))
        # Curvas de nivel tenues.
        curve = pygame.Surface((w, h), pygame.SRCALPHA)
        for k in range(4):
            pts = []
            for x in range(0, w, 12):
                y = h * (0.62 + 0.05 * k) + math.sin(x / 120 + k * 0.8) * (30 + 10 * k)
                pts.append((x, y))
            pygame.draw.lines(curve, (67, 120, 210, 12), False, pts, 1)
        base.blit(curve, (0, 0))
        # Viñeta.
        vignette = pygame.Surface((w, h), pygame.SRCALPHA)
        for i in range(12):
            alpha = int(6 + i * 2)
            pygame.draw.rect(
                vignette,
                (0, 0, 0, alpha),
                pygame.Rect(i * 12, i * 8, w - i * 24, h - i * 16),
                width=12,
                border_radius=0,
            )
        base.blit(vignette, (0, 0))
        return base

    def update(self, dt: float) -> None:
        self.time += dt

    def draw(self, surface: pygame.Surface) -> None:
        surface.blit(self.base, (0, 0))
        w, h = self.size
        t = self.time
        # Auroras.
        blobs = [
            (w * (0.18 + 0.02 * math.sin(t * 0.12)), h * (0.22 + 0.02 * math.cos(t * 0.1)), 320, C.VIOLET, 46),
            (w * (0.82 + 0.02 * math.cos(t * 0.08)), h * (0.68 + 0.015 * math.sin(t * 0.13)), 360, C.CYAN, 32),
            (w * (0.68 + 0.025 * math.sin(t * 0.06 + 1)), h * (0.18 + 0.02 * math.cos(t * 0.09)), 240, C.PINK, 22),
        ]
        if self.variant == "game":
            blobs = [b for b in blobs if b[3] != C.PINK]
            blobs.append((w * 0.58, h * 0.52, 280, C.BLUE, 18))
        for x, y, radius, color, alpha in blobs:
            surface.blit(glow_surface(radius, color, alpha), (round(x - radius), round(y - radius)))
        # Símbolos flotantes.
        for sym in self.symbols:
            x = sym["x"] * w + math.sin(t * sym["speed"] + sym["phase"]) * 14
            y = (sym["y"] * h + t * sym["speed"] * 16) % (h + 60) - 30
            surf = sym_font().render(sym["text"], True, (158, 186, 255))
            surf.set_alpha(sym["alpha"])
            surface.blit(surf, (int(x), int(y)))
        # Partículas ascendentes.
        for p in self.particles:
            py = (p["y"] - t * p["speed"]) % 1.0
            x = p["x"] * w + math.sin(t * 0.4 + p["phase"]) * 10
            y = py * h
            alpha = int(35 + 40 * (0.5 + 0.5 * math.sin(t * 0.7 + p["phase"])))
            radius = max(1, int(p["r"]))
            dot = pygame.Surface((radius * 2 + 2, radius * 2 + 2), pygame.SRCALPHA)
            pygame.draw.circle(dot, (*p["color"], alpha), (radius + 1, radius + 1), radius)
            surface.blit(dot, (int(x), int(y)))


@lru_cache(maxsize=1)
def _symbol_font() -> pygame.font.Font:
    return pygame.font.Font(str(C.FONT_DIR / "DejaVuSans.ttf"), 24)


def sym_font() -> pygame.font.Font:
    return _symbol_font()


def draw_logo_mark(
    surface: pygame.Surface,
    center: tuple[float, float],
    size: int,
    *,
    time_s: float = 0.0,
) -> None:
    """Marca de Integralia: un símbolo integral dentro de un hexágono."""
    x, y = center
    s = size
    # Halo.
    draw_glow(surface, center, int(s * 0.9), C.CYAN, 80)
    pts = []
    for i in range(6):
        ang = -math.pi / 2 + i * math.pi / 3
        pts.append((x + math.cos(ang) * s * 0.52, y + math.sin(ang) * s * 0.52))
    pygame.draw.polygon(surface, (15, 25, 55), pts)
    pygame.draw.polygon(surface, C.CYAN, pts, 2)
    # Integral estilizada.
    font = sym_font()
    text = font.render("∫", True, C.CYAN)
    text = pygame.transform.smoothscale(text, (int(s * 0.52), int(s * 0.78)))
    surface.blit(text, text.get_rect(center=(x, y + s * 0.01)))
    # Pequeñas partículas orbitales.
    for i, color in enumerate([C.VIOLET, C.PINK, C.GOLD]):
        ang = time_s * (0.45 + i * 0.18) + i * 2.1
        px = x + math.cos(ang) * s * 0.66
        py = y + math.sin(ang) * s * 0.45
        pygame.draw.circle(surface, color, (int(px), int(py)), max(2, int(s * 0.035)))


def draw_logo(
    surface: pygame.Surface,
    fonts: FontBook,
    center: tuple[float, float],
    size: int,
    *,
    time_s: float = 0.0,
    subtitle: bool = True,
) -> None:
    x, y = center
    draw_logo_mark(surface, (x - (size * 1.4 if subtitle else 0), y), size, time_s=time_s)
    if subtitle:
        fonts.draw(
            surface,
            "INTEGRALIA",
            int(size * 0.52),
            C.TEXT,
            (x - size * 0.7, y - size * 0.28),
            "midleft",
            "black",
        )
        fonts.draw(
            surface,
            "EL TABLERO DEL CÁLCULO",
            max(9, int(size * 0.13)),
            C.CYAN,
            (x - size * 0.69, y + size * 0.1),
            "midleft",
            "bold",
        )
