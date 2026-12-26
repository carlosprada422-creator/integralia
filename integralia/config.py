"""Configuración global de Integralia."""
from __future__ import annotations

from pathlib import Path

# ---------------------------------------------------------------------------
# Ventana
# ---------------------------------------------------------------------------
TITLE = "INTEGRALIA · El tablero del cálculo"
TAGLINE = "Academia Aeterna: restaura el saber del cálculo integral"
STORY = (
    "Eres un Guardián de la Academia Aeterna. Una tormenta de funciones ha "
    "fragmentado el Gran Teorema Integral y sus piezas quedaron dispersas en "
    "100 casillas. Tu misión: avanzar por el tablero, resolver integrales y "
    "restaurar el conocimiento antes que los demás guardianes."
)
PLAYER_ROLE = "Guardián del Cálculo"
VERSION = "1.0.0"
WIDTH, HEIGHT = 1280, 800
FPS = 60

# ---------------------------------------------------------------------------
# Rutas
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
ASSET_DIR = BASE_DIR / "assets"
FONT_DIR = ASSET_DIR / "fonts"
AUDIO_DIR = ASSET_DIR / "audio"
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "integralia_db.json"
SETTINGS_PATH = DATA_DIR / "settings.json"
SCREENSHOT_DIR = BASE_DIR / "docs" / "screenshots"

# ---------------------------------------------------------------------------
# Layout del juego
# ---------------------------------------------------------------------------
HEADER_H = 76
BOARD_PANEL = (28, 92, 696, 696)
SIDEBAR = (744, 92, 508, 696)
BOARD_INNER_PAD = 21
TILE_SIZE = 60
TILE_GAP = 6
BOARD_COLS = 10
BOARD_ROWS = 10
BOARD_TILES = 100

# ---------------------------------------------------------------------------
# Paleta
# ---------------------------------------------------------------------------
BG_TOP = (6, 9, 22)
BG_BOTTOM = (12, 18, 43)
NAVY = (8, 13, 30)
PANEL = (16, 23, 47)
PANEL_2 = (20, 29, 58)
CARD = (23, 32, 65)
CARD_HOVER = (31, 43, 85)
CARD_DEEP = (14, 20, 42)
BORDER = (48, 65, 112)
BORDER_SOFT = (34, 47, 86)
BORDER_LIGHT = (74, 96, 155)

TEXT = (242, 246, 255)
TEXT_SOFT = (206, 217, 242)
MUTED = (144, 161, 199)
DIM = (96, 112, 153)
WHITE = (255, 255, 255)

CYAN = (70, 224, 255)
CYAN_DEEP = (21, 150, 190)
VIOLET = (139, 92, 246)
VIOLET_DEEP = (91, 54, 183)
PINK = (255, 92, 138)
GOLD = (255, 209, 102)
GOLD_DEEP = (186, 133, 35)
GREEN = (67, 230, 160)
GREEN_DEEP = (23, 150, 105)
RED = (255, 93, 115)
RED_DEEP = (178, 42, 68)
BLUE = (76, 132, 255)
ORANGE = (255, 155, 92)
MINT = (92, 255, 214)

# Tipos de casilla -----------------------------------------------------------
TILE_COLORS = {
    "normal": ((27, 39, 74), (15, 23, 48)),
    "ladder": ((21, 91, 83), (12, 48, 50)),
    "slide": ((92, 39, 74), (48, 24, 48)),
    "challenge": ((105, 73, 25), (54, 38, 18)),
    "reward": ((27, 87, 61), (15, 48, 40)),
    "finish": ((120, 91, 30), (63, 44, 17)),
}

AVATARS = [
    {"id": "nova", "name": "Nova", "color": CYAN, "shape": "star"},
    {"id": "prisma", "name": "Prisma", "color": VIOLET, "shape": "triangle"},
    {"id": "lumen", "name": "Lumen", "color": GOLD, "shape": "hex"},
    {"id": "pulso", "name": "Pulso", "color": PINK, "shape": "diamond"},
    {"id": "orbita", "name": "Órbita", "color": GREEN, "shape": "orbit"},
    {"id": "cometa", "name": "Cometa", "color": ORANGE, "shape": "comet"},
]
AVATAR_BY_ID = {a["id"]: a for a in AVATARS}

# Reglas --------------------------------------------------------------------
START_LIVES = 3
MAX_LIVES = 5
START_POSITION = 1
QUESTIONS_TO_STREAK = 3
DICE_MIN, DICE_MAX = 1, 6
MIN_PLAYERS, MAX_PLAYERS = 1, 4

# Dificultad por tramo del tablero
def difficulty_for_position(position: int, challenge: bool = False) -> int:
    if position <= 25:
        d = 1
    elif position <= 50:
        d = 2
    elif position <= 75:
        d = 3
    else:
        d = 4
    if challenge:
        d = min(4, d + 1)
    return d


# Rendimiento / estilo -------------------------------------------------------
SHADOW_ALPHA = 90
ANIM_FAST = 0.16
ANIM_NORMAL = 0.32
ANIM_SLOW = 0.6
