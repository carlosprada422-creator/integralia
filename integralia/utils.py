"""Utilidades de dibujo, animación y formato."""
from __future__ import annotations

import math
import re
from datetime import datetime
from functools import lru_cache
from typing import Iterable, Sequence

import pygame


# ---------------------------------------------------------------------------
# Matemáticas / animación
# ---------------------------------------------------------------------------
def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def smoothstep(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def ease_out_cubic(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return 1 - (1 - t) ** 3


def ease_in_out_cubic(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return 4 * t**3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def ease_out_back(t: float, overshoot: float = 1.6) -> float:
    t = clamp(t, 0.0, 1.0)
    c3 = overshoot + 1
    return 1 + c3 * (t - 1) ** 3 + overshoot * (t - 1) ** 2


def pulse(time_s: float, speed: float = 2.0, low: float = 0.0, high: float = 1.0) -> float:
    v = (math.sin(time_s * speed) + 1) / 2
    return low + (high - low) * v


def angle_lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


# ---------------------------------------------------------------------------
# Texto
# ---------------------------------------------------------------------------
def draw_text(
    surface: pygame.Surface,
    font: pygame.font.Font,
    text: str,
    color: tuple[int, int, int],
    pos: tuple[float, float],
    anchor: str = "topleft",
    alpha: int = 255,
) -> pygame.Rect:
    image = font.render(text, True, color)
    if alpha < 255:
        image = image.copy()
        image.set_alpha(alpha)
    rect = image.get_rect()
    setattr(rect, anchor, (round(pos[0]), round(pos[1])))
    surface.blit(image, rect)
    return rect


def wrap_text(text: str, font: pygame.font.Font, max_width: int) -> list[str]:
    """Ajusta texto a un ancho, respetando saltos de línea explícitos."""
    out: list[str] = []
    for paragraph in text.split("\n"):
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


def fit_text(text: str, font: pygame.font.Font, max_width: int) -> str:
    if font.size(text)[0] <= max_width:
        return text
    ellipsis = "…"
    low, high = 0, len(text)
    while low < high:
        mid = (low + high + 1) // 2
        if font.size(text[:mid] + ellipsis)[0] <= max_width:
            low = mid
        else:
            high = mid - 1
    return text[:low].rstrip() + ellipsis


def format_duration(seconds: float) -> str:
    seconds = max(0, int(seconds))
    m, s = divmod(seconds, 60)
    if m >= 60:
        h, m = divmod(m, 60)
        return f"{h}h {m:02d}m"
    return f"{m}:{s:02d}"


def format_date(iso: str | None) -> str:
    if not iso:
        return "—"
    try:
        dt = datetime.fromisoformat(iso)
        return dt.strftime("%d/%m/%Y · %H:%M")
    except ValueError:
        return iso[:16].replace("T", " ")


# ---------------------------------------------------------------------------
# Superficies y paneles
# ---------------------------------------------------------------------------
def make_vertical_gradient(
    size: tuple[int, int],
    top: tuple[int, int, int],
    bottom: tuple[int, int, int],
) -> pygame.Surface:
    w, h = size
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    if h <= 1:
        surf.fill((*top, 255))
        return surf
    for y in range(h):
        t = y / (h - 1)
        col = (
            int(lerp(top[0], bottom[0], t)),
            int(lerp(top[1], bottom[1], t)),
            int(lerp(top[2], bottom[2], t)),
            255,
        )
        pygame.draw.line(surf, col, (0, y), (w, y))
    return surf


@lru_cache(maxsize=128)
def _rounded_gradient(
    w: int, h: int, radius: int, top: tuple[int, int, int], bottom: tuple[int, int, int]
) -> pygame.Surface:
    grad = make_vertical_gradient((w, h), top, bottom)
    mask = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), (0, 0, w, h), border_radius=radius)
    grad.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return grad


def draw_gradient_rect(
    surface: pygame.Surface,
    rect: pygame.Rect,
    top: tuple[int, int, int],
    bottom: tuple[int, int, int],
    radius: int = 12,
) -> None:
    if rect.width <= 0 or rect.height <= 0:
        return
    surf = _rounded_gradient(rect.width, rect.height, radius, top, bottom).copy()
    surface.blit(surf, rect.topleft)


@lru_cache(maxsize=64)
def glow_surface(radius: int, color: tuple[int, int, int], alpha: int = 120) -> pygame.Surface:
    radius = max(2, radius)
    surf = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    steps = 28
    for i in range(steps, 0, -1):
        t = i / steps
        r = int(radius * t)
        a = int(alpha * (1 - t) ** 2.1)
        if r > 0 and a > 0:
            pygame.draw.circle(surf, (*color, a), (radius, radius), r)
    return surf


def draw_glow(
    surface: pygame.Surface,
    center: tuple[float, float],
    radius: int,
    color: tuple[int, int, int],
    alpha: int = 100,
) -> None:
    glow = glow_surface(radius, color, alpha)
    surface.blit(glow, (round(center[0] - radius), round(center[1] - radius)))


def draw_shadow(
    surface: pygame.Surface,
    rect: pygame.Rect,
    radius: int = 16,
    offset: tuple[int, int] = (0, 8),
    alpha: int = 80,
    spread: int = 6,
) -> None:
    shadow = pygame.Surface(
        (rect.width + spread * 2, rect.height + spread * 2), pygame.SRCALPHA
    )
    pygame.draw.rect(
        shadow,
        (0, 0, 0, alpha),
        (spread, spread, rect.width, rect.height),
        border_radius=radius + 3,
    )
    surface.blit(shadow, (rect.x - spread + offset[0], rect.y - spread + offset[1]))


def draw_panel(
    surface: pygame.Surface,
    rect: pygame.Rect,
    *,
    fill: tuple[int, int, int] = (17, 25, 50),
    alpha: int = 238,
    border: tuple[int, int, int] | None = (43, 58, 100),
    radius: int = 18,
    shadow: bool = True,
    highlight: bool = True,
    border_width: int = 1,
) -> None:
    if shadow:
        draw_shadow(surface, rect, radius=radius, alpha=55)
    panel = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(panel, (*fill, alpha), panel.get_rect(), border_radius=radius)
    # Sutil degradado superior.
    gloss = pygame.Surface(rect.size, pygame.SRCALPHA)
    for i in range(min(36, rect.height // 3)):
        a = int(10 * (1 - i / max(1, min(36, rect.height // 3))))
        pygame.draw.line(gloss, (255, 255, 255, a), (0, i), (rect.width, i))
    panel.blit(gloss, (0, 0))
    surface.blit(panel, rect.topleft)
    if highlight:
        pygame.draw.line(
            surface,
            (91, 113, 170),
            (rect.x + radius, rect.y + 1),
            (rect.right - radius, rect.y + 1),
            1,
        )
    if border:
        pygame.draw.rect(surface, border, rect, width=border_width, border_radius=radius)


def draw_glass(
    surface: pygame.Surface,
    rect: pygame.Rect,
    *,
    color: tuple[int, int, int] = (24, 34, 68),
    alpha: int = 165,
    radius: int = 14,
    border: tuple[int, int, int] = (53, 71, 122),
) -> None:
    panel = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(panel, (*color, alpha), panel.get_rect(), border_radius=radius)
    surface.blit(panel, rect.topleft)
    pygame.draw.rect(surface, border, rect, width=1, border_radius=radius)


def draw_chip(
    surface: pygame.Surface,
    rect: pygame.Rect,
    text: str,
    font: pygame.font.Font,
    *,
    fg: tuple[int, int, int] = (206, 217, 242),
    bg: tuple[int, int, int] = (32, 45, 84),
    border: tuple[int, int, int] | None = None,
    radius: int = 999,
    pad_x: int = 12,
) -> pygame.Rect:
    width = max(rect.width, font.size(text)[0] + pad_x * 2)
    rect = pygame.Rect(rect.x, rect.y, width, rect.height)
    draw_glass(surface, rect, color=bg, alpha=220, radius=radius, border=border or bg)
    draw_text(surface, font, text, fg, rect.center, "center")
    return rect


def draw_progress_bar(
    surface: pygame.Surface,
    rect: pygame.Rect,
    progress: float,
    color: tuple[int, int, int],
    *,
    bg: tuple[int, int, int] = (29, 40, 75),
    radius: int = 999,
) -> None:
    pygame.draw.rect(surface, bg, rect, border_radius=radius)
    progress = clamp(progress, 0, 1)
    if progress > 0:
        width = max(radius * 2, int(rect.width * progress))
        fill = pygame.Rect(rect.x, rect.y, width, rect.height)
        pygame.draw.rect(surface, color, fill, border_radius=radius)
        shine = pygame.Rect(rect.x, rect.y, width, max(2, rect.height // 2))
        pygame.draw.rect(surface, (255, 255, 255), shine, border_radius=radius)
        # El brillo debe ser muy sutil.
        overlay = pygame.Surface(shine.size, pygame.SRCALPHA)
        overlay.fill((255, 255, 255, 24))
        surface.blit(overlay, shine.topleft)


def draw_dashed_line(
    surface: pygame.Surface,
    color: tuple[int, int, int],
    start: tuple[float, float],
    end: tuple[float, float],
    width: int = 1,
    dash: int = 6,
    gap: int = 5,
) -> None:
    dx, dy = end[0] - start[0], end[1] - start[1]
    distance = math.hypot(dx, dy)
    if distance == 0:
        return
    ux, uy = dx / distance, dy / distance
    pos = 0.0
    while pos < distance:
        p1 = (start[0] + ux * pos, start[1] + uy * pos)
        p2 = (start[0] + ux * min(pos + dash, distance), start[1] + uy * min(pos + dash, distance))
        pygame.draw.line(surface, color, p1, p2, width)
        pos += dash + gap


# ---------------------------------------------------------------------------
# Iconos vectoriales
# ---------------------------------------------------------------------------
@lru_cache(maxsize=128)
def heart_surface(size: int, color: tuple[int, int, int], filled: bool = True) -> pygame.Surface:
    scale = 4
    s = size * scale
    surf = pygame.Surface((s, s), pygame.SRCALPHA)
    points: list[tuple[float, float]] = []
    for i in range(80):
        t = math.tau * i / 80
        x = 16 * math.sin(t) ** 3
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        points.append((s / 2 + x * s / 36, s / 2 + y * s / 36))
    if filled:
        pygame.draw.polygon(surf, (*color, 255), points)
        pygame.draw.polygon(surf, (255, 255, 255, 55), points, width=max(1, scale))
    else:
        pygame.draw.polygon(surf, (*color, 255), points, width=2 * scale)
    return pygame.transform.smoothscale(surf, (size, size))


def draw_heart(
    surface: pygame.Surface,
    center: tuple[float, float],
    size: int,
    color: tuple[int, int, int],
    filled: bool = True,
) -> None:
    image = heart_surface(size, color, filled)
    surface.blit(image, image.get_rect(center=center))


@lru_cache(maxsize=64)
def flame_surface(size: int, color: tuple[int, int, int]) -> pygame.Surface:
    scale = 4
    s = size * scale
    surf = pygame.Surface((s, s), pygame.SRCALPHA)
    # Llama estilizada.
    outer = [
        (0.50, 0.02),
        (0.66, 0.25),
        (0.83, 0.38),
        (0.82, 0.62),
        (0.70, 0.84),
        (0.50, 0.98),
        (0.30, 0.84),
        (0.18, 0.62),
        (0.17, 0.38),
        (0.32, 0.25),
        (0.40, 0.42),
        (0.45, 0.20),
    ]
    pts = [(x * s, y * s) for x, y in outer]
    pygame.draw.polygon(surf, (*color, 255), pts)
    inner = [(0.5 + (x - 0.5) * 0.52, 0.55 + (y - 0.55) * 0.52) for x, y in outer[3:9]]
    pygame.draw.polygon(surf, (255, 255, 255, 80), [(x * s, y * s) for x, y in inner])
    return pygame.transform.smoothscale(surf, (size, size))


def draw_flame(surface: pygame.Surface, center: tuple[float, float], size: int, color: tuple[int, int, int]) -> None:
    image = flame_surface(size, color)
    surface.blit(image, image.get_rect(center=center))


def draw_sparkle(
    surface: pygame.Surface,
    center: tuple[float, float],
    size: float,
    color: tuple[int, int, int],
    alpha: int = 255,
) -> None:
    x, y = center
    overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    pts1 = [(x, y - size), (x + size * 0.16, y - size * 0.16), (x + size, y), (x + size * 0.16, y + size * 0.16), (x, y + size), (x - size * 0.16, y + size * 0.16), (x - size, y), (x - size * 0.16, y - size * 0.16)]
    pygame.draw.polygon(overlay, (*color, alpha), pts1)
    surface.blit(overlay, (0, 0))


def draw_check(surface: pygame.Surface, center: tuple[float, float], size: int, color: tuple[int, int, int], width: int = 3) -> None:
    x, y = center
    pygame.draw.lines(
        surface,
        color,
        False,
        [(x - size * 0.42, y + size * 0.02), (x - size * 0.10, y + size * 0.34), (x + size * 0.46, y - size * 0.35)],
        width,
    )


def draw_cross(surface: pygame.Surface, center: tuple[float, float], size: int, color: tuple[int, int, int], width: int = 3) -> None:
    x, y = center
    d = size * 0.38
    pygame.draw.line(surface, color, (x - d, y - d), (x + d, y + d), width)
    pygame.draw.line(surface, color, (x - d, y + d), (x + d, y - d), width)


def draw_ladder_icon(surface: pygame.Surface, center: tuple[float, float], size: int, color: tuple[int, int, int], width: int = 2) -> None:
    x, y = center
    h = size * 0.52
    w = size * 0.26
    pygame.draw.line(surface, color, (x - w, y - h), (x - w, y + h), width)
    pygame.draw.line(surface, color, (x + w, y - h), (x + w, y + h), width)
    for i in range(4):
        yy = y - h + (i + 0.5) * (2 * h / 4)
        pygame.draw.line(surface, color, (x - w, yy), (x + w, yy), max(1, width - 1))


def draw_slide_icon(surface: pygame.Surface, center: tuple[float, float], size: int, color: tuple[int, int, int], width: int = 2) -> None:
    x, y = center
    # Tobogán con curvas.
    pts = []
    for i in range(21):
        t = i / 20
        px = x - size * 0.34 + t * size * 0.68
        py = y - size * 0.34 + (t**2) * size * 0.68
        pts.append((px, py))
    pygame.draw.lines(surface, color, False, pts, width)
    pygame.draw.line(surface, color, (x - size * 0.34, y - size * 0.34), (x - size * 0.34, y - size * 0.10), width)
    pygame.draw.circle(surface, color, (int(x + size * 0.34), int(y + size * 0.34)), max(2, width + 1))


def draw_gift_icon(surface: pygame.Surface, center: tuple[float, float], size: int, color: tuple[int, int, int], width: int = 2) -> None:
    x, y = center
    s = size * 0.5
    box = pygame.Rect(x - s * 0.65, y - s * 0.25, s * 1.3, s * 0.9)
    pygame.draw.rect(surface, color, box, width=width, border_radius=2)
    pygame.draw.line(surface, color, (x, y - s * 0.4), (x, y + s * 0.65), width)
    pygame.draw.line(surface, color, (x - s * 0.75, y - s * 0.28), (x + s * 0.75, y - s * 0.28), width)
    pygame.draw.arc(surface, color, (x - s * 0.62, y - s * 0.78, s * 0.62, s * 0.56), 0, math.pi, width)
    pygame.draw.arc(surface, color, (x, y - s * 0.78, s * 0.62, s * 0.56), 0, math.pi, width)


def draw_bolt_icon(surface: pygame.Surface, center: tuple[float, float], size: int, color: tuple[int, int, int]) -> None:
    x, y = center
    s = size * 0.5
    pts = [(x + s * 0.15, y - s), (x - s * 0.55, y + s * 0.12), (x - s * 0.05, y + s * 0.12), (x - s * 0.22, y + s), (x + s * 0.58, y - s * 0.18), (x + s * 0.06, y - s * 0.18)]
    pygame.draw.polygon(surface, color, pts)


def draw_trophy_icon(surface: pygame.Surface, center: tuple[float, float], size: int, color: tuple[int, int, int], width: int = 2) -> None:
    x, y = center
    s = size * 0.5
    pygame.draw.arc(surface, color, (x - s * 0.82, y - s * 0.8, s * 1.2, s * 1.1), 0.15, math.pi - 0.15, width)
    pygame.draw.arc(surface, color, (x - s * 0.38, y - s * 0.8, s * 1.2, s * 1.1), 0.15, math.pi - 0.15, width)
    pygame.draw.line(surface, color, (x - s * 0.22, y + s * 0.05), (x - s * 0.22, y + s * 0.48), width)
    pygame.draw.line(surface, color, (x + s * 0.22, y + s * 0.05), (x + s * 0.22, y + s * 0.48), width)
    pygame.draw.line(surface, color, (x - s * 0.46, y + s * 0.55), (x + s * 0.46, y + s * 0.55), width)
    pygame.draw.circle(surface, color, (int(x), int(y + s * 0.04)), max(2, int(s * 0.16)))


def draw_die(
    surface: pygame.Surface,
    rect: pygame.Rect,
    value: int,
    *,
    angle: float = 0.0,
    accent: tuple[int, int, int] = (70, 224, 255),
    alpha: int = 255,
) -> None:
    """Dado estilizado con pips y un ligero efecto 3D."""
    scale = 3
    s = rect.width
    surf = pygame.Surface((s * scale, s * scale), pygame.SRCALPHA)
    r = pygame.Rect(scale * 3, scale * 3, (s - 6) * scale, (s - 6) * scale)
    radius = int(s * scale * 0.22)
    for i in range(6, 0, -1):
        sh = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
        pygame.draw.rect(sh, (0, 0, 0, 26), r.move(0, i * scale), border_radius=radius)
        surf.blit(sh, (0, 0))
    grad = _rounded_gradient(r.width, r.height, radius, (244, 249, 255), (185, 203, 230)).copy()
    surf.blit(grad, r.topleft)
    pygame.draw.rect(surf, (*accent, 255), r, width=2 * scale, border_radius=radius)
    # Brillo superior.
    pygame.draw.line(surf, (255, 255, 255, 200), (r.x + radius, r.y + 2 * scale), (r.right - radius, r.y + 2 * scale), scale)
    pip = max(2 * scale, int(s * scale * 0.075))
    dark = (24, 34, 60)
    positions = {
        1: [(0.5, 0.5)],
        2: [(0.28, 0.28), (0.72, 0.72)],
        3: [(0.26, 0.26), (0.5, 0.5), (0.74, 0.74)],
        4: [(0.28, 0.28), (0.72, 0.28), (0.28, 0.72), (0.72, 0.72)],
        5: [(0.27, 0.27), (0.73, 0.27), (0.5, 0.5), (0.27, 0.73), (0.73, 0.73)],
        6: [(0.28, 0.24), (0.72, 0.24), (0.28, 0.5), (0.72, 0.5), (0.28, 0.76), (0.72, 0.76)],
    }
    for px, py in positions.get(value, positions[1]):
        cx = r.x + px * r.width
        cy = r.y + py * r.height
        pygame.draw.circle(surf, (0, 0, 0, 35), (int(cx + scale), int(cy + scale)), pip)
        pygame.draw.circle(surf, (*dark, 255), (int(cx), int(cy)), pip)
        pygame.draw.circle(surf, (255, 255, 255, 60), (int(cx - pip * 0.3), int(cy - pip * 0.3)), max(1, pip // 3))
    if angle:
        surf = pygame.transform.rotozoom(surf, angle, 1.0)
    surf = pygame.transform.smoothscale(surf, (surf.get_width() // scale, surf.get_height() // scale))
    if alpha < 255:
        surf.set_alpha(alpha)
    surface.blit(surf, surf.get_rect(center=rect.center))


def draw_arrow(
    surface: pygame.Surface,
    start: tuple[float, float],
    end: tuple[float, float],
    color: tuple[int, int, int],
    width: int = 2,
    head: int = 8,
) -> None:
    pygame.draw.line(surface, color, start, end, width)
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    p1 = (end[0] - head * math.cos(angle - 0.5), end[1] - head * math.sin(angle - 0.5))
    p2 = (end[0] - head * math.cos(angle + 0.5), end[1] - head * math.sin(angle + 0.5))
    pygame.draw.polygon(surface, color, [end, p1, p2])


# ---------------------------------------------------------------------------
# Formato matemático
# ---------------------------------------------------------------------------
SUPERSCRIPTS = str.maketrans("0123456789+-=()nxi", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿˣⁱ")
SUBSCRIPTS = str.maketrans("0123456789+-=()aeiox", "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑᵢₒₓ")


def superscript(text: str) -> str:
    return text.translate(SUPERSCRIPTS)


def subscript(text: str) -> str:
    return text.translate(SUBSCRIPTS)


def pretty_expr(expr: str) -> str:
    """Convierte una expresión de SymPy a una versión legible en Unicode."""
    s = str(expr)
    s = s.replace("**", "^")
    s = re.sub(r"\^\(([-+]?\d+)\)", lambda m: superscript(m.group(1)), s)
    s = re.sub(r"\^([-+]?\d+)", lambda m: superscript(m.group(1)), s)
    s = s.replace("^x", "ˣ")
    s = s.replace("^n", "ⁿ")
    s = s.replace("exp(x)", "eˣ")
    s = s.replace("exp(", "e^(")
    s = s.replace("log(", "ln(")
    s = s.replace("sqrt(", "√(")
    s = s.replace("*", "·")
    s = s.replace(" - ", " − ").replace(" + ", " + ")
    s = re.sub(r"(?<=\w) - (?=\w)", " − ", s)
    s = s.replace("1·", "")
    s = s.replace("-1·", "−")
    s = s.replace("x·", "x·")
    s = s.replace("(x)", "x")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def plural(count: int, singular: str, plural_word: str | None = None) -> str:
    return singular if count == 1 else (plural_word or singular + "s")


def accuracy(correct: int, wrong: int) -> float:
    total = correct + wrong
    return correct / total if total else 0.0


def star_rating(difficulty: int) -> str:
    return "●" * difficulty + "○" * (4 - difficulty)


def short_number(value: float) -> str:
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return f"{value:.2f}".rstrip("0").rstrip(".")


def draw_wrapped(
    surface: pygame.Surface,
    font: pygame.font.Font,
    text: str,
    color: tuple[int, int, int],
    pos: tuple[int, int],
    max_width: int,
    line_height: int | None = None,
    max_lines: int | None = None,
) -> int:
    lines = wrap_text(text, font, max_width)
    if max_lines is not None and len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = fit_text(lines[-1] + "…", font, max_width)
    lh = line_height or font.get_linesize()
    x, y = pos
    for i, line in enumerate(lines):
        draw_text(surface, font, line, color, (x, y + i * lh))
    return len(lines) * lh


def blend(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return (
        int(lerp(c1[0], c2[0], t)),
        int(lerp(c1[1], c2[1], t)),
        int(lerp(c1[2], c2[2], t)),
    )


def safe_ratio(value: float, total: float) -> float:
    return value / total if total else 0.0


def dedupe(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


def clamp_rect(rect: pygame.Rect, bounds: pygame.Rect) -> pygame.Rect:
    r = rect.copy()
    if r.right > bounds.right:
        r.x = bounds.right - r.width
    if r.x < bounds.x:
        r.x = bounds.x
    if r.bottom > bounds.bottom:
        r.y = bounds.bottom - r.height
    if r.y < bounds.y:
        r.y = bounds.y
    return r


def concat_lines(*chunks: Sequence[str]) -> list[str]:
    out: list[str] = []
    for chunk in chunks:
        out.extend(chunk)
    return out
