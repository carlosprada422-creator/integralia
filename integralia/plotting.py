"""Dibujo de gráficas de funciones para las preguntas visuales."""
from __future__ import annotations

import math

import pygame

from . import config as C
from .assets import FontBook
from .questions import PlotSpec
from .utils import clamp, draw_text, fit_text, lerp, pulse


def _sample(f, x0: float, x1: float, n: int = 260) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for i in range(n):
        t = i / (n - 1)
        x = lerp(x0, x1, t)
        try:
            y = float(f(x))
        except Exception:
            y = 0.0
        if math.isfinite(y):
            pts.append((x, y))
        else:
            pts.append((x, 0.0))
    return pts


def draw_plot(
    surface: pygame.Surface,
    rect: pygame.Rect,
    spec: PlotSpec,
    fonts: FontBook,
    time_s: float = 0.0,
) -> None:
    """Dibuja ejes, curvas y región sombreada dentro de ``rect``."""
    bg = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(bg, (8, 14, 31, 235), bg.get_rect(), border_radius=14)
    surface.blit(bg, rect.topleft)
    pygame.draw.rect(surface, (47, 66, 111), rect, width=1, border_radius=14)

    pad_l, pad_r, pad_t, pad_b = 44, 22, 48, 36
    plot_rect = pygame.Rect(
        rect.x + pad_l,
        rect.y + pad_t,
        rect.width - pad_l - pad_r,
        rect.height - pad_t - pad_b,
    )
    if plot_rect.width <= 10 or plot_rect.height <= 10:
        return
    x_min = spec.x_min if spec.x_min is not None else spec.a - (spec.b - spec.a) * 0.18
    x_max = spec.x_max if spec.x_max is not None else spec.b + (spec.b - spec.a) * 0.18
    if x_max <= x_min:
        x_max = x_min + 1
    pts_f = _sample(spec.f, x_min, x_max)
    pts_g = _sample(spec.g, x_min, x_max) if spec.g else None

    ys = [y for _, y in pts_f]
    if pts_g:
        ys += [y for _, y in pts_g]
    ys.append(0.0)
    y_min, y_max = min(ys), max(ys)
    span = max(0.5, y_max - y_min)
    y_min -= span * 0.14
    y_max += span * 0.2

    def sx(x: float) -> float:
        return plot_rect.x + (x - x_min) / (x_max - x_min) * plot_rect.width

    def sy(y: float) -> float:
        return plot_rect.bottom - (y - y_min) / (y_max - y_min) * plot_rect.height

    # Retícula.
    grid = pygame.Surface(rect.size, pygame.SRCALPHA)
    for i in range(1, 5):
        y = plot_rect.y + i * plot_rect.height / 5
        pygame.draw.line(grid, (255, 255, 255, 12), (plot_rect.x, y), (plot_rect.right, y), 1)
    for i in range(1, 6):
        x = plot_rect.x + i * plot_rect.width / 6
        pygame.draw.line(grid, (255, 255, 255, 10), (x, plot_rect.y), (x, plot_rect.bottom), 1)
    surface.blit(grid, rect.topleft)

    # Ejes.
    y0 = sy(clamp(0.0, y_min, y_max))
    y0 = int(clamp(y0, plot_rect.y, plot_rect.bottom))
    x0 = sx(0.0) if x_min <= 0 <= x_max else plot_rect.x
    x0 = int(clamp(x0, plot_rect.x, plot_rect.right))
    pygame.draw.line(surface, (86, 110, 163), (plot_rect.x, y0), (plot_rect.right, y0), 1)
    pygame.draw.line(surface, (86, 110, 163), (x0, plot_rect.y), (x0, plot_rect.bottom), 1)
    # Marcas.
    for val in {spec.a, spec.b}:
        px = int(sx(val))
        pygame.draw.line(surface, (104, 129, 182), (px, y0 - 4), (px, y0 + 4), 1)
        label = _fmt(val)
        fonts.draw(surface, label, 10, C.MUTED, (px, y0 + 8), "midtop")
    # Etiquetas de ejes.
    fonts.draw(surface, "x", 11, C.MUTED, (plot_rect.right + 2, y0 - 4), "midleft", "semibold", math=True)
    fonts.draw(surface, "y", 11, C.MUTED, (x0 + 6, plot_rect.y - 4), "midleft", "semibold", math=True)

    # Región sombreada.
    shade = pygame.Surface(rect.size, pygame.SRCALPHA)
    samples = max(30, int((spec.b - spec.a) / (x_max - x_min) * 240))
    samples = min(300, samples)
    fill_pts: list[tuple[int, int]] = []
    for i in range(samples + 1):
        t = i / samples
        x = lerp(spec.a, spec.b, t)
        try:
            y = float(spec.f(x))
        except Exception:
            y = 0.0
        fill_pts.append((int(sx(x)), int(sy(y))))
    if spec.g is not None:
        for i in range(samples, -1, -1):
            t = i / samples
            x = lerp(spec.a, spec.b, t)
            try:
                y = float(spec.g(x))
            except Exception:
                y = 0.0
            fill_pts.append((int(sx(x)), int(sy(y))))
    else:
        fill_pts.append((int(sx(spec.b)), int(sy(0.0))))
        fill_pts.append((int(sx(spec.a)), int(sy(0.0))))
    clip_old = surface.get_clip()
    surface.set_clip(plot_rect)
    if len(fill_pts) >= 3:
        pygame.draw.polygon(shade, (*C.CYAN, 42), fill_pts)
        # Borde inferior de la región.
        pygame.draw.lines(shade, (*C.CYAN, 70), False, fill_pts[: samples + 1], 1)
    surface.blit(shade, (0, 0))
    surface.set_clip(clip_old)

    # Curvas.
    def draw_curve(points: list[tuple[float, float]], color: tuple[int, int, int], width: int = 3) -> None:
        screen_pts = [(int(sx(x)), int(sy(y))) for x, y in points]
        clip_old = surface.get_clip()
        surface.set_clip(plot_rect)
        glow = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.lines(glow, (*color, 38), False, [(p[0] - rect.x, p[1] - rect.y) for p in screen_pts], width + 6)
        surface.blit(glow, rect.topleft)
        pygame.draw.lines(surface, color, False, screen_pts, width)
        pygame.draw.aalines(surface, color, False, screen_pts)
        surface.set_clip(clip_old)

    draw_curve(pts_f, C.CYAN, 2)
    if pts_g:
        draw_curve(pts_g, C.PINK, 2)

    # Leyenda.
    lx = rect.x + 14
    ly = rect.y + 12
    fonts.draw(surface, "ÁREA SOMBREADA", 7, C.CYAN, (lx, ly), "topleft", "bold")
    # Título.
    title = fit_text(spec.title, fonts.get(11, "bold"), rect.width - 30)
    fonts.draw(surface, title, 11, C.TEXT_SOFT, (rect.x + 14, rect.y + 24), "topleft", "bold")
    # Etiquetas de funciones.
    label_y = rect.y + 12
    f_label = fit_text(spec.label_f, fonts.get(9, "semibold", math=True), 180)
    fonts.draw(surface, f_label, 9, C.CYAN, (rect.right - 14, label_y), "topright", "semibold", math=True)
    if spec.label_g:
        g_label = fit_text(spec.label_g, fonts.get(9, "semibold", math=True), 170)
        fonts.draw(surface, g_label, 9, C.PINK, (rect.right - 14, label_y + 15), "topright", "semibold", math=True)
    # Punto brillante sobre la curva.
    px = int(sx(lerp(spec.a, spec.b, 0.5 + 0.45 * math.sin(time_s * 0.7))))
    try:
        py = int(sy(float(spec.f(lerp(spec.a, spec.b, 0.5 + 0.45 * math.sin(time_s * 0.7))))))
    except Exception:
        py = y0
    if plot_rect.collidepoint(px, py):
        pygame.draw.circle(surface, C.CYAN, (px, py), 3)
        pygame.draw.circle(surface, (255, 255, 255), (px, py), 1)


def _fmt(value: float) -> str:
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return f"{value:.1f}".replace(".", ",")
