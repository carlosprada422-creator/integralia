#!/usr/bin/env python3
"""Genera capturas de documentación de Integralia sin abrir una ventana.

Uso:
    SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python3 tools/capture.py
"""
from __future__ import annotations

import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

from integralia import config as C  # noqa: E402
from integralia.app import App  # noqa: E402
from integralia.game import GameSession, Player, make_cpu, make_guest, player_from_user  # noqa: E402
from integralia.questions import QuestionGenerator  # noqa: E402
from integralia.scenes.auth import AuthScene  # noqa: E402
from integralia.scenes.game_scene import FEEDBACK, QUESTION, ROLL, GameScene  # noqa: E402
from integralia.scenes.lobby import LobbyScene  # noqa: E402
from integralia.scenes.profile import ProfileScene  # noqa: E402
from integralia.scenes.results import ResultsScene  # noqa: E402

OUT = ROOT / "docs" / "screenshots"
SURFACE = pygame.Surface((C.WIDTH, C.HEIGHT))


def iso(days_ago: float = 0.0) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days_ago)).isoformat(timespec="seconds")


def seed_database(app: App) -> None:
    users = [
        ("sofia", "clave123", "nova", "Sofía"),
        ("diego", "clave123", "lumen", "Diego"),
        ("vale", "clave123", "prisma", "Valeria"),
        ("mateo", "clave123", "cometa", "Mateo"),
    ]
    for username, password, avatar, display in users:
        user, error = app.db.create_user(username, password, avatar)
        assert user is not None, error
        doc = app.db.data["users"][username]
        doc["display_name"] = display
        doc["created_at"] = iso(34)

    sofia = app.db.data["users"]["sofia"]
    sofia["stats"].update(
        {
            "games": 12,
            "wins": 7,
            "best_position": 100,
            "correct": 86,
            "wrong": 21,
            "questions": 107,
            "best_streak": 6,
            "ladders": 14,
            "slides": 9,
            "play_seconds": 4210,
        }
    )
    sofia["last_run"] = {"position": 100, "lives": 2, "streak": 0, "updated_at": iso(0)}
    sofia["achievements"] = [
        "first_question", "streak_3", "streak_5", "correct_10",
        "reach_50", "reach_100", "ladder_10", "games_5", "wins_1", "wins_5",
    ]
    history = [
        ("win", 1, 100, 13, 2, 412, 2),
        ("win", 1, 100, 11, 3, 388, 1),
        ("loss", 2, 87, 9, 5, 355, 0.5),
        ("win", 1, 100, 12, 2, 401, 0.2),
        ("loss", 3, 74, 7, 6, 299, 1.5),
        ("abandoned", 2, 61, 6, 4, 188, 2.2),
        ("win", 1, 100, 10, 3, 372, 3.0),
        ("loss", 2, 91, 8, 5, 340, 4.1),
    ]
    sofia["history"] = [
        {
            "date": iso(age),
            "mode": "local",
            "players": 2,
            "rank": rank,
            "position": pos,
            "correct": ok,
            "wrong": bad,
            "duration": dur,
            "result": result,
        }
        for result, rank, pos, ok, bad, dur, age in history
    ]

    others = {
        "diego": {"games": 9, "wins": 5, "best_position": 96, "correct": 61, "wrong": 18, "questions": 79, "best_streak": 4, "play_seconds": 3010},
        "vale": {"games": 8, "wins": 4, "best_position": 100, "correct": 57, "wrong": 20, "questions": 77, "best_streak": 5, "play_seconds": 2760},
        "mateo": {"games": 6, "wins": 2, "best_position": 83, "correct": 39, "wrong": 19, "questions": 58, "best_streak": 3, "play_seconds": 1990},
    }
    for username, stats in others.items():
        app.db.data["users"][username]["stats"].update(stats)
    app.db.save()
    app.user = app.db.get_user("sofia")


def save(name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    pygame.image.save(SURFACE, str(OUT / name))
    print("  guardado", name)


def capture_auth(app: App) -> None:
    auth = AuthScene(app)
    auth.on_enter()
    auth.update(0.016)
    auth.draw(SURFACE)
    save("auth_login.png")
    auth.set_mode("register")
    auth.avatar_choice = "prisma"
    auth.update(0.016)
    auth.draw(SURFACE)
    save("auth_register.png")


def capture_lobby(app: App) -> None:
    lobby = LobbyScene(app)
    lobby.on_enter()
    lobby.add_guest()
    lobby.add_guest()
    lobby.update(0.016)
    lobby.draw(SURFACE)
    save("lobby.png")
    for overlay, name in (
        ("rules", "lobby_rules.png"),
        ("ranking", "lobby_ranking.png"),
        ("picker", "lobby_picker.png"),
    ):
        lobby.overlay = overlay
        lobby.update(0.016)
        lobby.draw(SURFACE)
        save(name)
    lobby.overlay = None

    # Mesa contra la computadora.
    cpu_lobby = LobbyScene(app)
    cpu_lobby.on_enter()
    cpu_lobby.add_cpu()
    cpu_lobby.update(0.016)
    cpu_lobby.draw(SURFACE)
    save("lobby_cpu.png")


def capture_profile(app: App) -> None:
    profile = ProfileScene(app)
    profile.on_enter() if hasattr(profile, "on_enter") else None
    profile.update(0.016)
    profile.draw(SURFACE)
    save("profile.png")
    profile.open_avatar_overlay()
    profile.avatar_choice = "luma" if "luma" in C.AVATAR_BY_ID else "pulso"
    profile.update(0.016)
    profile.draw(SURFACE)
    save("profile_avatar.png")


def make_game(app: App, four: bool = True):
    doc = app.db.get_user("sofia")
    first = player_from_user(doc)
    players = [first]
    if four:
        players += [
            make_guest(1, "lumen"),
            make_guest(2, "prisma"),
            make_guest(3, "cometa"),
        ]
        players[1].name = "Diego"
        players[2].name = "Valeria"
        players[3].name = "Mateo"
    positions = [47, 62, 28, 74]
    for player, pos in zip(players, positions):
        player.position = pos
        player.correct = 8
        player.wrong = 2
        player.lives = 3 if pos < 70 else 2
        player.streak = 2 if player is players[1] else 1
    game = GameScene(app, players)
    for player, pos in zip(players, positions):
        game.display_positions[player.id] = float(pos)
    game.session.current_index = 0
    game.phase = ROLL
    game.dice_value = 4
    game.dice_display = 4
    game.roll_final = 4
    game.status = "Lanza el dado y resuelve la casilla 47."
    game.update(0.016)
    return game


def capture_game(app: App) -> GameScene:
    game = make_game(app)
    game.draw(SURFACE)
    save("game_roll.png")

    generator = QuestionGenerator(seed=11)
    question = None
    for difficulty in (3, 2, 4, 1):
        for _ in range(80):
            candidate = generator.generate(difficulty)
            if candidate.plot is not None:
                question = candidate
                break
        if question is not None:
            break
    assert question is not None
    game.player.position = 47
    game.question = question
    game.phase = QUESTION
    game.chosen = None
    game.status = "Resuelve la pregunta de la casilla 47."
    game.update(0.016)
    game.draw(SURFACE)
    save("game_question.png")

    wrong = (question.correct_index + 1) % len(question.options)
    game.choose(wrong)
    game.update(0.016)
    game.draw(SURFACE)
    save("game_feedback.png")
    return game


def capture_cpu(app: App) -> None:
    doc = app.db.get_user("sofia")
    human = player_from_user(doc)
    cpu = make_cpu(1, "prisma")
    for player, pos, ok, bad, streak, lives in (
        (human, 47, 8, 2, 1, 3),
        (cpu, 62, 9, 3, 1, 2),
    ):
        player.position = pos
        player.correct = ok
        player.wrong = bad
        player.streak = streak
        player.lives = lives
    game = GameScene(app, [human, cpu])
    for player in game.session.players:
        game.display_positions[player.id] = float(player.position)
    game.session.current_index = 1
    game.session.turn_number = 11
    generator = QuestionGenerator(seed=17)
    question = None
    for _ in range(120):
        candidate = generator.generate(3)
        if candidate.plot is not None:
            question = candidate
            break
    game.question = question or generator.generate(3)
    game.phase = QUESTION
    game.status = f"{cpu.name} está pensando…"
    game.update(0.016)
    game.draw(SURFACE)
    save("game_cpu.png")


def capture_results(app: App) -> None:
    doc = app.db.get_user("sofia")
    players = [
        player_from_user(doc),
        make_guest(1, "lumen"),
        make_guest(2, "prisma"),
        make_guest(3, "cometa"),
    ]
    for name, player in zip(("Sofía", "Diego", "Valeria", "Mateo"), players):
        player.name = name
    players[0].position = 100
    players[1].position = 94
    players[2].position = 78
    players[3].position = 65
    stats = [(13, 2), (10, 4), (8, 5), (7, 6)]
    for player, (ok, bad) in zip(players, stats):
        player.correct = ok
        player.wrong = bad
        player.turns = ok + bad
        player.best_streak = min(6, ok)
        player.lives = 2
    session = GameSession(players, seed=12)
    session.trigger_finish(players[0])
    session.started_at -= 421
    results = ResultsScene(app, session)
    results.on_enter()
    for _ in range(30):
        results.update(0.05)
    results.draw(SURFACE)
    save("results.png")


def main() -> int:
    temp = tempfile.TemporaryDirectory()
    app = App(db_path=Path(temp.name) / "demo_db.json")
    try:
        seed_database(app)
        print("Capturas de documentación:")
        capture_auth(app)
        capture_lobby(app)
        capture_profile(app)
        capture_game(app)
        capture_cpu(app)
        capture_results(app)
    finally:
        app.quit()
        temp.cleanup()
    print("Listo:", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
