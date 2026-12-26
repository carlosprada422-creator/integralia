"""Logros de Integralia y su sincronización con la base documental."""
from __future__ import annotations

from typing import Any, Callable

from . import config as C


def _stat(name: str) -> Callable[[dict[str, Any]], bool]:
    return lambda stats: int(stats.get(name, 0) or 0) > 0


ACHIEVEMENTS: list[dict[str, Any]] = [
    {
        "id": "first_question",
        "title": "Primer trazo",
        "description": "Responde tu primera pregunta de cálculo.",
        "hint": "Juega tu primera partida.",
        "icon": "∫",
        "color": C.CYAN,
        "check": lambda s: int(s.get("questions", 0)) >= 1,
    },
    {
        "id": "streak_3",
        "title": "En racha",
        "description": "Encadena 3 respuestas correctas.",
        "hint": "Consigue una racha de 3.",
        "icon": "✦",
        "color": C.PINK,
        "check": lambda s: int(s.get("best_streak", 0)) >= 3,
    },
    {
        "id": "streak_5",
        "title": "Imparable",
        "description": "Alcanza una racha de 5 aciertos.",
        "hint": "Consigue una racha de 5.",
        "icon": "✶",
        "color": C.GOLD,
        "check": lambda s: int(s.get("best_streak", 0)) >= 5,
    },
    {
        "id": "correct_10",
        "title": "Calculista",
        "description": "Acierta 10 preguntas en total.",
        "hint": "Acierta 10 preguntas.",
        "icon": "✓",
        "color": C.GREEN,
        "check": lambda s: int(s.get("correct", 0)) >= 10,
    },
    {
        "id": "correct_100",
        "title": "Maestría integral",
        "description": "Acierta 100 preguntas en total.",
        "hint": "Acierta 100 preguntas.",
        "icon": "∞",
        "color": C.VIOLET,
        "check": lambda s: int(s.get("correct", 0)) >= 100,
    },
    {
        "id": "reach_50",
        "title": "Media tabla",
        "description": "Llega a la casilla 50.",
        "hint": "Alcanza la casilla 50.",
        "icon": "↗",
        "color": C.BLUE,
        "check": lambda s: int(s.get("best_position", 1)) >= 50,
    },
    {
        "id": "reach_100",
        "title": "Cima del cálculo",
        "description": "Completa el tablero y llega a la casilla 100.",
        "hint": "Gana una partida.",
        "icon": "♛",
        "color": C.GOLD,
        "check": lambda s: int(s.get("best_position", 1)) >= 100,
    },
    {
        "id": "ladder_10",
        "title": "Escalador",
        "description": "Sube por 10 escaleras.",
        "hint": "Acierta en 10 casillas de escalera.",
        "icon": "⌂",
        "color": C.MINT,
        "check": lambda s: int(s.get("ladders", 0)) >= 10,
    },
    {
        "id": "games_5",
        "title": "Constancia",
        "description": "Juega 5 partidas.",
        "hint": "Completa 5 partidas.",
        "icon": "▣",
        "color": C.CYAN,
        "check": lambda s: int(s.get("games", 0)) >= 5,
    },
    {
        "id": "wins_1",
        "title": "Primera victoria",
        "description": "Gana tu primera partida.",
        "hint": "Gana una partida.",
        "icon": "★",
        "color": C.GOLD,
        "check": lambda s: int(s.get("wins", 0)) >= 1,
    },
    {
        "id": "wins_5",
        "title": "Coleccionista de metas",
        "description": "Gana 5 partidas.",
        "hint": "Gana 5 partidas.",
        "icon": "♦",
        "color": C.ORANGE,
        "check": lambda s: int(s.get("wins", 0)) >= 5,
    },
    {
        "id": "scholar",
        "title": "Cálculo sereno",
        "description": "Acumula 1000 segundos de juego.",
        "hint": "Juega durante 1000 segundos.",
        "icon": "◷",
        "color": C.MINT,
        "check": lambda s: int(s.get("play_seconds", 0)) >= 1000,
    },
]

ACHIEVEMENT_BY_ID: dict[str, dict[str, Any]] = {a["id"]: a for a in ACHIEVEMENTS}


def unlocked_ids(user: dict[str, Any] | None) -> set[str]:
    if not user:
        return set()
    return set(user.get("achievements", []) or [])


def evaluate(user: dict[str, Any] | None) -> list[str]:
    """Devuelve los ids de logros que las estadísticas ya satisfacen."""
    if not user:
        return []
    stats = user.get("stats", {}) or {}
    earned: list[str] = []
    for achievement in ACHIEVEMENTS:
        try:
            if achievement["check"](stats):
                earned.append(achievement["id"])
        except Exception:
            continue
    return earned


def sync(db: Any, username: str) -> list[dict[str, Any]]:
    """Desbloquea los logros pendientes y devuelve los recién obtenidos."""
    if not username:
        return []
    user = db.get_user(username)
    if not user:
        return []
    newly: list[dict[str, Any]] = []
    for achievement_id in evaluate(user):
        if db.unlock_achievement(username, achievement_id):
            newly.append(ACHIEVEMENT_BY_ID[achievement_id])
    return newly
