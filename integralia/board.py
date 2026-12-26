"""Tablero de 100 casillas, casillas especiales y su renderizado."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable

import pygame

from . import config as C
from .assets import FontBook, avatar_meta, avatar_surface
from .utils import (
    clamp,
    draw_gradient_rect,
    draw_glow,
    draw_ladder_icon,
    draw_panel,
    draw_slide_icon,
    draw_gift_icon,
    draw_bolt_icon,
    draw_trophy_icon,
    draw_arrow,
    draw_dashed_line,
    draw_text,
    glow_surface,
    lerp,
    pulse,
    wrap_text,
)

NORMAL = "normal"
LADDER = "ladder"
SLIDE = "slide"
CHALLENGE = "challenge"
REWARD = "reward"
FINISH = "finish"

KIND_NAMES = {
    NORMAL: "Casilla de cálculo",
    LADDER: "Escalera",
    SLIDE: "Tobogán",
    CHALLENGE: "Desafío",
    REWARD: "Recompensa",
    FINISH: "Meta",
}

KIND_COLORS = {
    NORMAL: (123, 158, 225),
    LADDER: C.MINT,
    SLIDE: C.PINK,
    CHALLENGE: C.GOLD,
    REWARD: C.GREEN,
    FINISH: C.GOLD,
}

SPECIAL_LAYOUT: dict[int, tuple[str, int | None]] = {
    # Escaleras
    4: (LADDER, 16),
    12: (LADDER, 29),
    22: (LADDER, 41),
    33: (LADDER, 52),
    45: (LADDER, 64),
    58: (LADDER, 77),
    69: (LADDER, 86),
    83: (LADDER, 96),
    # Toboganes
    19: (SLIDE, 8),
    31: (SLIDE, 18),
    43: (SLIDE, 27),
    55: (SLIDE, 39),
    67: (SLIDE, 53),
    79: (SLIDE, 62),
    88: (SLIDE, 71),
    93: (SLIDE, 82),
    98: (SLIDE, 89),
    # Desafíos
    7: (CHALLENGE, None),
    15: (CHALLENGE, None),
    26: (CHALLENGE, None),
    36: (CHALLENGE, None),
    48: (CHALLENGE, None),
    59: (CHALLENGE, None),
    70: (CHALLENGE, None),
    81: (CHALLENGE, None),
    91: (CHALLENGE, None),
    97: (CHALLENGE, None),
    # Recompensas
    5: (REWARD, None),
    11: (REWARD, None),
    24: (REWARD, None),
    30: (REWARD, None),
    40: (REWARD, None),
    51: (REWARD, None),
    63: (REWARD, None),
    74: (REWARD, None),
    85: (REWARD, None),
    94: (REWARD, None),
}


@dataclass(frozen=True)
class Tile:
    position: int
    kind: str
    destination: int | None = None

    @property
    def color(self) -> tuple[int, int, int]:
        return KIND_COLORS.get(self.kind, KIND_COLORS[NORMAL])

    @property
    def name(self) -> str:
        return KIND_NAMES.get(self.kind, "Casilla")


class Board:
    def __init__(self) -> None:
        self.tiles: dict[int, Tile] = {}
        for pos in range(1, C.BOARD_TILES + 1):
            if pos == C.BOARD_TILES:
                self.tiles[pos] = Tile(pos, FINISH, None)
            elif pos in SPECIAL_LAYOUT:
                kind, dest = SPECIAL_LAYOUT[pos]
                self.tiles[pos] = Tile(pos, kind, dest)
            else:
                self.tiles[pos] = Tile(pos, NORMAL, None)

    def tile(self, position: int) -> Tile:
        position = int(clamp(position, 1, C.BOARD_TILES))
        return self.tiles[position]

    def kind_at(self, position: int) -> str:
        return self.tile(position).kind

    def ladders(self) -> list[Tile]:
        return [t for t in self.tiles.values() if t.kind == LADDER]

    def slides(self) -> list[Tile]:
        return [t for t in self.tiles.values() if t.kind == SLIDE]

    def challenges(self) -> list[Tile]:
        return [t for t in self.tiles.values() if t.kind == CHALLENGE]

    def rewards(self) -> list[Tile]:
        return [t for t in self.tiles.values() if t.kind == REWARD]

    def effect_description(self, position: int) -> str:
        tile = self.tile(position)
        if tile.kind == NORMAL:
            return (
                "Si aciertas, conservas tu posición. Si fallas, pierdes una vida "
                "y permaneces en la casilla."
            )
        if tile.kind == LADDER:
            return (
                f"Si aciertas, subes por la escalera hasta la casilla {tile.destination}. "
                "Si fallas, permaneces aquí y pierdes una vida."
            )
        if tile.kind == SLIDE:
            return (
                f"Si fallas, desciendes hasta la casilla {tile.destination}. "
                "Si aciertas, ganas una tirada extra."
            )
        if tile.kind == CHALLENGE:
            return (
                "Pregunta de mayor dificultad. Si aciertas, avanzas 3 casillas. "
                "Si fallas, pierdes el turno y una vida."
            )
        if tile.kind == REWARD:
            return "Si aciertas, obtienes una tirada extra. Si fallas, pierdes una vida."
        return "Llega a la casilla 100 para completar el tablero."

    def tile_rule(self, position: int) -> str:
        tile = self.tile(position)
        if tile.kind == NORMAL:
            return "Acierto: mantienes la posición · Fallo: −1 vida"
        if tile.kind == LADDER:
            return f"Acierto: subes al {tile.destination} · Fallo: −1 vida"
        if tile.kind == SLIDE:
            return f"Acierto: tirada extra · Fallo: bajas al {tile.destination}"
        if tile.kind == CHALLENGE:
            return "Acierto: +3 casillas · Fallo: pierdes turno y vida"
        if tile.kind == REWARD:
            return "Acierto: tirada extra · Fallo: −1 vida"
        return "La meta del tablero"


class BoardRenderer:
    """Renderiza el tablero una vez y luego añade capas dinámicas."""

    def __init__(self, board: Board, fonts: FontBook) -> None:
        self.board = board
        self.fonts = fonts
        self.panel = pygame.Rect(C.BOARD_PANEL)
        self.surface = pygame.Surface(self.panel.size, pygame.SRCALPHA)
        self.pad = C.BOARD_INNER_PAD
        self.tile = C.TILE_SIZE
        self.gap = C.TILE_GAP
        self._build_static()
        self._tooltip_tile: int | None = None
        self._tooltip_timer = 0.0

    # -- Geometría ----------------------------------------------------------
    def tile_rect_local(self, position: int) -> pygame.Rect:
        idx = int(position) - 1
        row = idx // C.BOARD_COLS
        col = idx % C.BOARD_COLS
        if row % 2 == 1:
            col = C.BOARD_COLS - 1 - col
        x = self.pad + col * (self.tile + self.gap)
        y = self.pad + (C.BOARD_ROWS - 1 - row) * (self.tile + self.gap)
        return pygame.Rect(x, y, self.tile, self.tile)

    def tile_rect(self, position: int) -> pygame.Rect:
        r = self.tile_rect_local(position)
        return r.move(self.panel.x, self.panel.y)

    def tile_center_local(self, position: float) -> tuple[float, float]:
        if position <= 0:
            r = self.tile_rect_local(1)
            return r.centerx - (self.tile + self.gap), r.centery
        lo = int(math.floor(position))
        hi = int(math.ceil(position))
        lo = int(clamp(lo, 1, C.BOARD_TILES))
        hi = int(clamp(hi, 1, C.BOARD_TILES))
        a = self.tile_rect_local(lo).center
        b = self.tile_rect_local(hi).center
        t = position - math.floor(position)
        return (lerp(a[0], b[0], t), lerp(a[1], b[1], t))

    def tile_center(self, position: float) -> tuple[float, float]:
        x, y = self.tile_center_local(position)
        return x + self.panel.x, y + self.panel.y

    def position_at_screen(self, pos: tuple[int, int]) -> int | None:
        local = (pos[0] - self.panel.x, pos[1] - self.panel.y)
        if not self.surface.get_rect().collidepoint(local):
            return None
        for p in range(1, C.BOARD_TILES + 1):
            if self.tile_rect_local(p).collidepoint(local):
                return p
        return None

    # -- Fondo estático -----------------------------------------------------
    def _build_static(self) -> None:
        surf = self.surface
        # Marco exterior.
        draw_panel(
            surf,
            surf.get_rect(),
            fill=(13, 20, 42),
            alpha=245,
            border=(45, 61, 106),
            radius=22,
            shadow=False,
        )
        # Halo interior.
        surf.blit(glow_surface(310, C.BLUE, 20), (350 - 310, 350 - 310))
        # Retícula.
        grid = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
        for x in range(self.pad, surf.get_width() - self.pad, 12):
            pygame.draw.line(grid, (255, 255, 255, 4), (x, self.pad), (x, surf.get_height() - self.pad))
        for y in range(self.pad, surf.get_height() - self.pad, 12):
            pygame.draw.line(grid, (255, 255, 255, 4), (self.pad, y), (surf.get_width() - self.pad, y))
        surf.blit(grid, (0, 0))
        # Casillas.
        for pos in range(1, C.BOARD_TILES + 1):
            self._draw_tile(surf, self.board.tile(pos))
        # Escaleras y toboganes.
        self._draw_ladders(surf)
        self._draw_slides(surf)
        # Viñeta interior.
        border_inner = pygame.Rect(
            self.pad - 4, self.pad - 4,
            surf.get_width() - (self.pad - 4) * 2,
            surf.get_height() - (self.pad - 4) * 2,
        )
        pygame.draw.rect(surf, (70, 90, 145, 55), border_inner, width=1, border_radius=12)

    def _draw_tile(self, surf: pygame.Surface, tile: Tile) -> None:
        rect = self.tile_rect_local(tile.position)
        top, bottom = C.TILE_COLORS.get(tile.kind, C.TILE_COLORS[NORMAL])
        radius = 10
        # Sombra individual.
        shadow = pygame.Surface((rect.width + 4, rect.height + 4), pygame.SRCALPHA)
        pygame.draw.rect(shadow, (0, 0, 0, 55), (2, 3, rect.width, rect.height), border_radius=radius)
        surf.blit(shadow, rect.move(-2, 1).topleft)
        draw_gradient_rect(surf, rect, top, bottom, radius)
        # Borde con el color del tipo.
        color = KIND_COLORS[tile.kind]
        border_col = (
            int(color[0] * 0.45 + 22),
            int(color[1] * 0.45 + 25),
            int(color[2] * 0.45 + 45),
        )
        pygame.draw.rect(surf, border_col, rect, width=1, border_radius=radius)
        # Brillo superior.
        pygame.draw.line(
            surf,
            (*color, 80),
            (rect.x + radius, rect.y + 1),
            (rect.right - radius, rect.y + 1),
            1,
        )
        # Número.
        num_col = (200, 214, 244) if tile.kind != NORMAL else (139, 158, 199)
        self.fonts.draw(
            surf,
            str(tile.position),
            9 if tile.position < 100 else 8,
            num_col,
            (rect.x + 6, rect.y + 4),
            "topleft",
            "bold",
            alpha=225,
        )
        cx, cy = rect.center
        if tile.kind == NORMAL:
            glyph = self.fonts.render("∫", 22, (150, 184, 250), "regular", math=True, alpha=42)
            surf.blit(glyph, glyph.get_rect(center=(cx, cy + 2)))
            # Pequeño detalle inferior.
            pygame.draw.line(
                surf, (89, 116, 176, 40), (rect.x + 18, rect.bottom - 6), (rect.right - 18, rect.bottom - 6), 1
            )
        elif tile.kind == LADDER:
            draw_ladder_icon(surf, (cx, cy + 1), 31, C.MINT, 2)
            if tile.destination:
                self.fonts.draw(
                    surf,
                    f"↑{tile.destination}",
                    7,
                    (162, 255, 224),
                    (rect.right - 4, rect.bottom - 3),
                    "bottomright",
                    "bold",
                    alpha=220,
                )
        elif tile.kind == SLIDE:
            draw_slide_icon(surf, (cx, cy + 1), 31, (255, 155, 184), 2)
            if tile.destination:
                self.fonts.draw(
                    surf,
                    f"↓{tile.destination}",
                    7,
                    (255, 176, 198),
                    (rect.right - 4, rect.bottom - 3),
                    "bottomright",
                    "bold",
                    alpha=220,
                )
        elif tile.kind == CHALLENGE:
            draw_bolt_icon(surf, (cx, cy + 1), 30, C.GOLD)
            self.fonts.draw(
                surf, "+3", 7, (255, 225, 154), (rect.right - 4, rect.bottom - 3), "bottomright", "black", alpha=230
            )
        elif tile.kind == REWARD:
            draw_gift_icon(surf, (cx, cy + 1), 31, (147, 255, 206), 2)
            self.fonts.draw(
                surf, "★", 8, (208, 255, 228), (rect.right - 5, rect.bottom - 3), "bottomright", "bold", alpha=220
            )
        elif tile.kind == FINISH:
            draw_trophy_icon(surf, (cx, cy + 2), 32, C.GOLD, 2)
            self.fonts.draw(
                surf, "META", 7, (255, 230, 164), (rect.centerx, rect.bottom - 3), "midbottom", "black", alpha=235
            )
            pygame.draw.rect(surf, (255, 209, 102, 95), rect, width=1, border_radius=radius)

    def _draw_ladders(self, surf: pygame.Surface) -> None:
        for tile in self.board.ladders():
            if tile.destination is None:
                continue
            start = pygame.Vector2(self.tile_rect_local(tile.position).center)
            end = pygame.Vector2(self.tile_rect_local(tile.destination).center)
            direction = end - start
            if direction.length_squared() < 1:
                continue
            perp = pygame.Vector2(-direction.y, direction.x).normalize() * 8
            # Rieles.
            a, b = start + perp, start - perp
            c, d = end + perp, end - perp
            rail = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
            pygame.draw.line(rail, (*C.MINT, 58), a, c, 3)
            pygame.draw.line(rail, (*C.MINT, 58), b, d, 3)
            # Peldaños.
            count = max(4, int(direction.length() / 28))
            for i in range(1, count):
                t = i / count
                p = start.lerp(end, t)
                pygame.draw.line(rail, (*C.MINT, 44), p + perp, p - perp, 2)
            # Brillo central tenue.
            pygame.draw.line(rail, (*C.MINT, 20), start, end, 9)
            surf.blit(rail, (0, 0))
            # Destino.
            pygame.draw.circle(surf, (*C.MINT, 120), (int(end.x), int(end.y)), 3)

    def _draw_slides(self, surf: pygame.Surface) -> None:
        for tile in self.board.slides():
            if tile.destination is None:
                continue
            start = pygame.Vector2(self.tile_rect_local(tile.position).center)
            end = pygame.Vector2(self.tile_rect_local(tile.destination).center)
            mid = start.lerp(end, 0.5)
            perp = pygame.Vector2(-(end.y - start.y), end.x - start.x)
            if perp.length_squared() > 0:
                perp = perp.normalize() * (38 if tile.position % 2 == 0 else -38)
            mid += perp
            points = []
            for i in range(31):
                t = i / 30
                p = (
                    (1 - t) ** 2 * start
                    + 2 * (1 - t) * t * mid
                    + t**2 * end
                )
                points.append((p.x, p.y))
            rail = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
            pygame.draw.lines(rail, (*C.PINK, 26), False, points, 11)
            pygame.draw.lines(rail, (*C.PINK, 80), False, points, 4)
            pygame.draw.lines(rail, (255, 190, 210, 95), False, points, 1)
            # Aros decorativos.
            for t in (0.25, 0.5, 0.75):
                idx = int(t * (len(points) - 1))
                pygame.draw.circle(rail, (*C.PINK, 70), (int(points[idx][0]), int(points[idx][1])), 5, 1)
            surf.blit(rail, (0, 0))
            pygame.draw.circle(surf, (*C.PINK, 130), (int(end.x), int(end.y)), 3)

    # -- Capas dinámicas ----------------------------------------------------
    def draw(
        self,
        screen: pygame.Surface,
        time_s: float,
        players: Iterable[dict],
        active_id: str | None,
        mouse_local: tuple[int, int] | None = None,
        *,
        hover_enabled: bool = True,
    ) -> None:
        screen.blit(self.surface, self.panel.topleft)
        active_tile = None
        for p in players:
            if p["id"] == active_id:
                active_tile = p["position"]
                break
        # Resplandor de la casilla activa.
        if active_tile is not None:
            rect = self.tile_rect(int(round(active_tile)))
            glow = pulse(time_s, 3.0, 30, 80)
            pulse_rect = rect.inflate(10, 10)
            overlay = pygame.Surface(pulse_rect.size, pygame.SRCALPHA)
            pygame.draw.rect(overlay, (*C.CYAN, int(glow)), overlay.get_rect(), width=2, border_radius=13)
            screen.blit(overlay, pulse_rect.topleft)
            draw_glow(screen, rect.center, 45, C.CYAN, int(glow * 0.55))
        # Hover.
        hovered = None
        if mouse_local is not None and hover_enabled:
            mx, my = mouse_local
            if self.panel.collidepoint(mx, my):
                hovered = self.position_at_screen((mx, my))
        if hovered:
            rect = self.tile_rect(hovered)
            overlay = pygame.Surface(rect.inflate(6, 6).size, pygame.SRCALPHA)
            pygame.draw.rect(overlay, (255, 255, 255, 125), overlay.get_rect(), width=1, border_radius=12)
            screen.blit(overlay, rect.inflate(6, 6).topleft)
        # Fichas.
        self._draw_tokens(screen, players, active_id, time_s)
        # Tooltip.
        if hovered:
            self._draw_tooltip(screen, hovered)

    def _draw_tokens(
        self,
        screen: pygame.Surface,
        players: Iterable[dict],
        active_id: str | None,
        time_s: float,
    ) -> None:
        players = list(players)
        # Agrupamos por casilla visual para repartir las fichas.
        by_tile: dict[int, list[dict]] = {}
        for p in players:
            key = int(round(p["position"]))
            by_tile.setdefault(key, []).append(p)
        offsets = {
            1: [(0, 0)],
            2: [(-8, -6), (8, 6)],
            3: [(-9, -7), (9, -6), (0, 8)],
            4: [(-10, -8), (10, -8), (-10, 9), (10, 9)],
        }
        for pos, group in sorted(by_tile.items(), key=lambda kv: self.tile_rect(kv[0]).centery):
            group = sorted(group, key=lambda p: str(p["id"]))
            offs = offsets.get(len(group), [(0, 0)] * len(group))
            for i, p in enumerate(group):
                # Usamos la posición exacta (puede ser fraccionaria durante la animación).
                cx, cy = self.tile_center(p["position"])
                ox, oy = offs[min(i, len(offs) - 1)]
                # Menos desplazamiento si está en movimiento.
                frac = abs(p["position"] - round(p["position"]))
                cx += ox * (1 - min(0.85, frac * 1.6))
                cy += oy * (1 - min(0.85, frac * 1.6))
                active = p["id"] == active_id
                size = 34 if active else 30
                # Sombra.
                shadow = pygame.Surface((size + 10, size // 2 + 6), pygame.SRCALPHA)
                pygame.draw.ellipse(shadow, (0, 0, 0, 80), shadow.get_rect())
                screen.blit(shadow, shadow.get_rect(center=(int(cx), int(cy + size * 0.42))))
                if active:
                    draw_glow(screen, (cx, cy), 30, C.CYAN, int(pulse(time_s, 3.4, 60, 115)))
                image = avatar_surface(p.get("avatar", "nova"), size, active)
                screen.blit(image, image.get_rect(center=(int(cx), int(cy))))
                # Inicial del jugador.
                initial = (p.get("name") or "?")[:1].upper()
                self.fonts.draw(
                    screen,
                    initial,
                    10,
                    (255, 255, 255),
                    (cx, cy + 1),
                    "center",
                    "black",
                    alpha=230,
                )

    def _draw_tooltip(self, screen: pygame.Surface, position: int) -> None:
        tile = self.board.tile(position)
        text = self.board.effect_description(position)
        max_w = 250
        font = self.fonts.get(12, "medium")
        lines = wrap_text(text, font, max_w - 24)
        h = 54 + len(lines) * 16
        rect = self.tile_rect(position)
        x = rect.centerx - max_w // 2
        y = rect.y - h - 10
        if y < self.panel.y + 8:
            y = rect.bottom + 10
        x = int(clamp(x, self.panel.x + 8, self.panel.right - max_w - 8))
        tip = pygame.Rect(x, y, max_w, h)
        draw_panel(screen, tip, fill=(10, 17, 37), alpha=248, border=tile.color, radius=12, shadow=True)
        self.fonts.draw(screen, f"#{position} · {tile.name}", 12, tile.color, (tip.x + 12, tip.y + 9), "topleft", "bold")
        yy = tip.y + 30
        for line in lines:
            self.fonts.draw(screen, line, 11, C.TEXT_SOFT, (tip.x + 12, yy))
            yy += 15

    def draw_dynamic_path(
        self,
        screen: pygame.Surface,
        start: float,
        end: float,
        color: tuple[int, int, int],
        progress: float,
        time_s: float,
    ) -> None:
        a = self.tile_center(start)
        b = self.tile_center(end)
        overlay = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
        # Línea de fondo.
        pygame.draw.line(overlay, (*color, 35), a, b, 10)
        pygame.draw.line(overlay, (*color, 135), a, b, 3)
        # Puntos animados.
        n = max(2, int(math.dist(a, b) / 18))
        for i in range(n):
            t = ((i / n) + progress * 2) % 1.0
            p = (lerp(a[0], b[0], t), lerp(a[1], b[1], t))
            r = int(2 + 3 * (0.5 + 0.5 * math.sin(time_s * 8 + i)))
            pygame.draw.circle(overlay, (*color, 210), (int(p[0]), int(p[1])), r)
        screen.blit(overlay, (0, 0))
        draw_arrow(screen, a, b, color, 2, 10)
