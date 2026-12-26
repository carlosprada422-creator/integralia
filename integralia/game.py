"""Reglas de la partida: turnos, vidas, rachas y efectos de casillas."""
from __future__ import annotations

import random
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from . import config as C
from .board import Board, Tile, CHALLENGE, FINISH, LADDER, NORMAL, REWARD, SLIDE
from .questions import Question, QuestionGenerator


@dataclass
class MoveAction:
    target: int
    kind: str
    label: str
    detail: str = ""
    sound: str = "move"


@dataclass
class Resolution:
    correct: bool
    moves: list[MoveAction] = field(default_factory=list)
    messages: list[str] = field(default_factory=list)
    extra_roll: bool = False
    lost_life: bool = False
    lives_restored: bool = False
    streak_used: bool = False
    won: bool = False
    start_position: int = 1
    final_position: int = 1


@dataclass
class Event:
    time: float
    text: str
    kind: str = "info"


@dataclass
class Player:
    id: str
    name: str
    avatar: str
    username: str = ""
    is_guest: bool = False
    is_cpu: bool = False
    cpu_skill: float = 0.72
    position: int = C.START_POSITION
    lives: int = C.START_LIVES
    streak: int = 0
    correct: int = 0
    wrong: int = 0
    turns: int = 0
    best_streak: int = 0
    extra_roll: bool = False
    rank: int = 0
    score: int = 0

    @property
    def accuracy(self) -> float:
        total = self.correct + self.wrong
        return self.correct / total if total else 0.0

    @property
    def cpu_level(self) -> str:
        """Etiqueta legible del nivel de la CPU."""
        if self.cpu_skill >= 0.82:
            return "Difícil"
        if self.cpu_skill >= 0.66:
            return "Normal"
        return "Fácil"


class GameSession:
    def __init__(
        self,
        players: list[Player],
        *,
        seed: int | None = None,
        board: Board | None = None,
    ) -> None:
        if not players:
            raise ValueError("Se necesita al menos un jugador")
        self.players = players
        self.board = board or Board()
        self.rng = random.Random(seed)
        self.question_gen = QuestionGenerator(seed=seed)
        self.current_index = 0
        self.started_at = time.monotonic()
        self.finished_at: float | None = None
        self.turn_number = 0
        self.finished = False
        self.winner: Player | None = None
        self.events: list[Event] = []
        self.last_question: Question | None = None
        word = "jugador" if len(players) == 1 else "jugadores"
        self.log(f"Comienza la partida · {len(players)} {word}", "start")

    # -- Utilidades ---------------------------------------------------------
    def log(self, text: str, kind: str = "info") -> None:
        self.events.insert(0, Event(time.monotonic() - self.started_at, text, kind))
        del self.events[30:]

    @property
    def current(self) -> Player:
        return self.players[self.current_index]

    @property
    def elapsed(self) -> float:
        end = self.finished_at if self.finished_at is not None else time.monotonic()
        return max(0.0, end - self.started_at)

    def tile_for(self, player: Player) -> Tile:
        return self.board.tile(player.position)

    def roll_dice(self) -> int:
        return self.rng.randint(C.DICE_MIN, C.DICE_MAX)

    def target_after_roll(self, player: Player, value: int) -> int:
        return min(C.BOARD_TILES, player.position + value)

    def make_question(self) -> Question:
        player = self.current
        tile = self.tile_for(player)
        difficulty = C.difficulty_for_position(player.position)
        question = self.question_gen.generate(difficulty, tile.kind)
        self.last_question = question
        return question

    # -- Movimiento ---------------------------------------------------------
    def move_player(self, player: Player, target: int) -> int:
        player.position = int(max(1, min(C.BOARD_TILES, target)))
        if player.position >= C.BOARD_TILES and not self.finished:
            self.trigger_finish(player)
        return player.position

    def trigger_finish(self, player: Player) -> None:
        if self.finished:
            return
        player.position = C.BOARD_TILES
        self.finished = True
        self.finished_at = time.monotonic()
        self.winner = player
        self._assign_ranks()
        self.log(f"🏆 {player.name} gana la partida", "win")

    def _assign_ranks(self) -> None:
        ordered = sorted(
            self.players,
            key=lambda p: (p.position, p.lives, p.correct, -p.wrong),
            reverse=True,
        )
        if self.winner is not None and self.winner in ordered:
            ordered.remove(self.winner)
            ordered.insert(0, self.winner)
        for rank, p in enumerate(ordered, start=1):
            p.rank = rank

    def _award_score(self, player: Player, question: Question, resolution: Resolution) -> None:
        """Sistema de puntaje ABJ: premia aciertos, retos y progreso."""
        if resolution.correct:
            points = 80 + question.difficulty * 25
            if question.tile_kind == "challenge":
                points += 60
            if question.tile_kind == "reward":
                points += 30
            for move in resolution.moves:
                if move.kind == "ladder":
                    points += 50
                elif move.kind == "streak":
                    points += 80
                elif move.kind == "challenge":
                    points += 40
            player.score += points
        else:
            player.score = max(0, player.score - 10)
        if resolution.won:
            player.score += 300

    # -- Resolver respuesta -------------------------------------------------
    def resolve_answer(self, question: Question, correct: bool) -> Resolution:
        player = self.current
        tile = self.tile_for(player)
        start_pos = player.position
        resolution = Resolution(correct=correct, start_position=start_pos)
        player.turns += 1
        self.turn_number += 1

        if correct:
            player.correct += 1
            player.streak += 1
            player.best_streak = max(player.best_streak, player.streak)
            self.log(
                f"{player.name} acierta · racha {player.streak} · casilla {player.position}",
                "correct",
            )
            if tile.kind == LADDER and tile.destination:
                resolution.moves.append(
                    MoveAction(
                        target=tile.destination,
                        kind="ladder",
                        label=f"Escalera +{tile.destination - player.position}",
                        detail=f"Subes de la casilla {player.position} a la {tile.destination}.",
                        sound="ladder",
                    )
                )
                resolution.messages.append(f"¡Escalera superada! Subes al {tile.destination}.")
            elif tile.kind == CHALLENGE:
                target = min(C.BOARD_TILES, player.position + 3)
                resolution.moves.append(
                    MoveAction(
                        target=target,
                        kind="challenge",
                        label="Desafío +3",
                        detail=f"Avanzas 3 casillas hasta la {target}.",
                        sound="reward",
                    )
                )
                resolution.messages.append("¡Desafío resuelto! Avanzas 3 casillas.")
            elif tile.kind == SLIDE:
                resolution.extra_roll = True
                resolution.messages.append("¡Correcto! Ganaste una tirada extra.")
            elif tile.kind == REWARD:
                resolution.extra_roll = True
                resolution.messages.append("¡Recompensa obtenida! Tirada extra.")
            else:
                resolution.messages.append("¡Correcto! Conservas tu posición.")

            # Escalera dinámica por racha. No se genera si el movimiento
            # anterior ya alcanzó la meta.
            projected = resolution.moves[-1].target if resolution.moves else player.position
            if player.streak >= C.QUESTIONS_TO_STREAK and projected < C.BOARD_TILES:
                length = self.rng.randint(3, 6)
                target = min(C.BOARD_TILES, projected + length)
                resolution.moves.append(
                    MoveAction(
                        target=target,
                        kind="streak",
                        label=f"Racha x{player.streak} · +{length}",
                        detail=f"Escalera dinámica: subes {length} casillas.",
                        sound="streak",
                    )
                )
                resolution.messages.append(
                    f"¡Racha de {player.streak}! Escalera dinámica: +{length} casillas."
                )
                resolution.streak_used = True
                player.streak = 0
        else:
            player.wrong += 1
            player.streak = 0
            player.lives = max(0, player.lives - 1)
            resolution.lost_life = True
            self.log(
                f"{player.name} falla en la casilla {player.position} · vida perdida",
                "wrong",
            )
            resolution.messages.append("Respuesta incorrecta. Pierdes una vida.")
            if tile.kind == SLIDE and tile.destination:
                resolution.moves.append(
                    MoveAction(
                        target=tile.destination,
                        kind="slide",
                        label=f"Tobogán −{player.position - tile.destination}",
                        detail=f"Desciendes de la casilla {player.position} a la {tile.destination}.",
                        sound="slide",
                    )
                )
                resolution.messages.append(f"El tobogán te arrastra al {tile.destination}.")
            elif tile.kind == CHALLENGE:
                resolution.messages.append("El desafío falla: pierdes el turno.")
            elif tile.kind == LADDER:
                resolution.messages.append("La escalera queda bloqueada: permaneces aquí.")
            elif tile.kind == REWARD:
                resolution.messages.append("No obtienes la recompensa.")
            # Sin vidas: tobogán dinámico y recuperación de una vida.
            # Se calcula desde el destino del tobogán (si lo hubo) para que el
            # retroceso dinámico siempre acerque al jugador al inicio.
            if player.lives == 0:
                back = self.rng.randint(3, 6)
                origin = resolution.moves[-1].target if resolution.moves else player.position
                target = max(1, origin - back)
                actual_back = origin - target
                resolution.moves.append(
                    MoveAction(
                        target=target,
                        kind="dynamic_slide",
                        label=f"Sin vidas · −{actual_back}",
                        detail=f"Tobogán dinámico: retrocedes {actual_back} casillas y recuperas 1 vida.",
                        sound="slide",
                    )
                )
                resolution.messages.append(
                    f"Te quedaste sin vidas: tobogán dinámico de −{actual_back}. Recuperas 1 vida."
                )
                player.lives = 1
                resolution.lives_restored = True
                self.log(f"Tobogán dinámico para {player.name}: −{back} y +1 vida", "life")

        # Aplicar movimientos al estado final.
        for action in resolution.moves:
            player.position = int(max(1, min(C.BOARD_TILES, action.target)))
            if action.kind == "ladder":
                self.log(f"{player.name} sube por una escalera al {player.position}", "ladder")
            elif action.kind == "slide":
                self.log(f"{player.name} cae por un tobogán al {player.position}", "slide")
            elif action.kind == "dynamic_slide":
                self.log(f"Tobogán dinámico: {player.name} retrocede al {player.position}", "life")
            elif action.kind == "streak":
                self.log(f"Racha de {player.name}: escala al {player.position}", "streak")
        resolution.final_position = player.position
        player.extra_roll = resolution.extra_roll
        if player.position >= C.BOARD_TILES:
            self.trigger_finish(player)
            resolution.won = True
        self._award_score(player, question, resolution)
        return resolution

    # -- Turnos -------------------------------------------------------------
    def begin_extra_turn(self) -> None:
        if self.finished:
            return
        self.current.extra_roll = True
        self.log(f"{self.current.name} tiene una tirada extra", "extra")

    def next_turn(self) -> Player:
        if self.finished:
            return self.current
        for p in self.players:
            p.extra_roll = False
        self.current_index = (self.current_index + 1) % len(self.players)
        while self.current.position >= C.BOARD_TILES and not self.finished:
            self.current_index = (self.current_index + 1) % len(self.players)
        self.log(f"Turno de {self.current.name}", "turn")
        return self.current

    def ranking(self) -> list[Player]:
        ordered = sorted(
            self.players,
            key=lambda p: (p.rank if p.rank else 99, p.position, p.lives, p.correct),
        )
        return ordered

    def summary(self) -> list[dict[str, Any]]:
        return [
            {
                "name": p.name,
                "username": p.username,
                "avatar": p.avatar,
                "position": p.position,
                "lives": p.lives,
                "correct": p.correct,
                "wrong": p.wrong,
                "accuracy": p.accuracy,
                "rank": p.rank,
                "is_guest": p.is_guest,
                "is_cpu": p.is_cpu,
                "cpu_level": p.cpu_level if p.is_cpu else "",
                "score": p.score,
            }
            for p in self.ranking()
        ]


def make_guest(index: int, avatar: str | None = None) -> Player:
    avatars = list(C.AVATARS)
    return Player(
        id=f"guest_{uuid.uuid4().hex[:8]}",
        name=f"Invitado {index}",
        avatar=avatar or avatars[(index - 1) % len(avatars)]["id"],
        username="",
        is_guest=True,
    )


def make_cpu(
    index: int = 1,
    avatar: str | None = None,
    skill: float = 0.72,
) -> Player:
    """Crea una computadora con avatar propio y nivel de acierto ajustable."""
    avatars = list(C.AVATARS)
    chosen = avatar or avatars[(index - 1) % len(avatars)]["id"]
    meta = next((a for a in avatars if a["id"] == chosen), avatars[0])
    return Player(
        id=f"cpu_{uuid.uuid4().hex[:8]}",
        name=f"CPU {meta.get('name', 'Nova')}",
        avatar=str(meta["id"]),
        username="",
        is_guest=False,
        is_cpu=True,
        cpu_skill=max(0.3, min(0.92, float(skill))),
    )


def player_from_user(user: dict[str, Any]) -> Player:
    return Player(
        id="user:" + str(user.get("username", "")).lower(),
        name=str(user.get("display_name") or user.get("username") or "Jugador"),
        avatar=str(user.get("avatar") or C.AVATARS[0]["id"]),
        username=str(user.get("username") or ""),
        is_guest=False,
    )
