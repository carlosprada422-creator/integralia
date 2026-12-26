#!/usr/bin/env python3
"""Simulación end-to-end de Integralia, sin ventana real.

Recorre el ciclo completo: dado -> avance -> pregunta -> feedback -> resolución
-> cambio de turno / victoria -> resultados. También fuerza todas las casillas
especiales (escalera, tobogán, desafío, recompensa, racha y tobogán dinámico),
juega partidas completas de 1 a 4 jugadores y una partida contra la CPU.

Uso:
    SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python3 tools/e2e_sim.py
"""
from __future__ import annotations

import os
import random
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

from integralia.app import App  # noqa: E402
from integralia.achievements import sync as sync_achievements  # noqa: E402
from integralia.game import make_cpu, make_guest, player_from_user  # noqa: E402
from integralia.scenes.game_scene import (  # noqa: E402
    FEEDBACK, QUESTION, ROLL, WON, GameScene,
)
from integralia.scenes.results import ResultsScene  # noqa: E402


def new_game(app: App, count: int, cpu: bool = False) -> GameScene:
    doc = app.db.get_user("sim")
    assert doc is not None
    players = [player_from_user(doc)]
    for index in range(1, count):
        players.append(make_cpu(index) if cpu else make_guest(index))
    return GameScene(app, players)


def play_game(
    app: App,
    count: int,
    rng: random.Random,
    surface: pygame.Surface,
    max_steps: int = 60_000,
    cpu: bool = False,
) -> dict:
    game = new_game(app, count, cpu)
    steps = 0
    answers = 0
    max_seen = 1
    game.draw(surface)
    while not game.session.finished and steps < max_steps:
        steps += 1
        if game.phase == ROLL and not game.player.is_cpu:
            game.roll()
        elif game.phase == QUESTION and not game.player.is_cpu:
            assert game.question is not None
            pick_correct = rng.random() < 0.72
            index = game.question.correct_index
            if not pick_correct:
                index = (index + rng.randint(1, 3)) % len(game.question.options)
            game.choose(index)
            answers += 1
        elif game.phase == FEEDBACK and not game.player.is_cpu:
            game.continue_feedback()
        game.update(0.05)
        if steps % 40 == 0:
            game.draw(surface)
        max_seen = max(max_seen, max(p.position for p in game.session.players))
        for player in game.session.players:
            assert 1 <= player.position <= 100, f"posición fuera de rango: {player.position}"
            assert player.lives >= 0, f"vidas negativas: {player.lives}"
            assert 0 <= player.streak <= 3, f"racha fuera de rango: {player.streak}"
    assert game.session.finished, f"la partida no terminó en {max_steps} pasos (fase {game.phase})"
    assert game.session.winner is not None

    for _ in range(200):
        game.update(0.05)
        if game._leaving:
            break
    assert game._leaving, "no se abrió la pantalla de resultados"

    game._record_match()
    game.draw(surface)
    results = ResultsScene(app, game.session)
    results.on_enter()
    results.update(0.016)
    results.draw(surface)

    results.rematch()
    assert app._pending is not None, "la revancha no inició la transición"
    app.update(0.5)
    assert isinstance(app.scene, GameScene), f"escena inesperada: {type(app.scene)}"
    if cpu:
        assert any(p.is_cpu for p in app.scene.session.players), "la revancha perdió la CPU"
    app.scene.on_close()

    for player in game.session.players:
        if player.username:
            sync_achievements(app.db, player.username)

    return {
        "steps": steps,
        "answers": answers,
        "max_seen": max_seen,
        "winner": game.session.winner.name,
        "winner_pos": game.session.winner.position,
    }


def force_specials(app: App, surface: pygame.Surface) -> None:
    """Fuerza casillas especiales y comprueba que la animación termina."""
    game = new_game(app, 1)
    game.session.rng.seed(3)
    player = game.session.current

    def settle(targets: set[str], limit: int = 600) -> None:
        for _ in range(limit):
            if game.phase in targets:
                return
            game.update(0.05)
        raise AssertionError(f"fase no alcanzada; actual {game.phase}")

    def answer_at(
        position: int,
        correct: bool,
        lives: int | None = None,
        streak: int | None = None,
    ) -> None:
        player.position = position
        game.display_positions[player.id] = float(position)
        if lives is not None:
            player.lives = lives
        if streak is not None:
            player.streak = streak
        game.session.move_player(player, position)
        game._ask_question()
        question = game.question
        assert question is not None
        index = question.correct_index
        if not correct:
            index = (index + 1) % len(question.options)
        game.choose(index)
        assert game.phase == FEEDBACK
        game.continue_feedback()
        settle({ROLL, WON})
        game.draw(surface)

    answer_at(4, True, lives=3)                    # escalera
    assert player.position == 16, player.position
    answer_at(12, False, lives=3)                  # escalera fallada
    assert player.position == 12, player.position
    answer_at(19, False, lives=3)                  # tobogán
    assert player.position == 8, player.position
    answer_at(31, True, lives=3)                   # tobogán acertado
    assert player.extra_roll, "no se concedió tirada extra"
    answer_at(7, True, lives=3)                    # desafío
    assert player.position == 10, player.position
    answer_at(15, False, lives=3)                  # desafío fallado
    assert player.position == 15, player.position
    answer_at(5, True, lives=3)                    # recompensa
    assert player.extra_roll
    answer_at(98, False, lives=1)                  # tobogán dinámico
    assert player.position < 89, player.position
    assert player.lives == 1
    player.streak = 2
    answer_at(60, True, lives=2)                   # escalera por racha
    assert player.position >= 63, player.position
    answer_at(97, True)                            # meta
    assert game.session.finished and game.session.winner is player
    game._record_match()
    game.draw(surface)
    game.on_close()
    print("  especiales OK · posición final", player.position)


def main() -> int:
    temp = tempfile.TemporaryDirectory()
    app = App(db_path=Path(temp.name) / "sim_db.json")
    try:
        user, error = app.db.create_user("sim", "clave123", "pulso")
        assert user is not None, error
        app.user = app.db.get_user("sim")
        surface = pygame.Surface((1280, 800))

        print("Forzando casillas especiales…")
        force_specials(app, surface)

        rng = random.Random(2024)
        results = []
        for count in (1, 2, 3, 4):
            summary = play_game(app, count, rng, surface)
            results.append((count, summary))
            print(f"  {count} jugador(es): {summary}")

        cpu_summary = play_game(app, 2, rng, surface, cpu=True)
        results.append(("cpu", cpu_summary))
        print(f"  humano vs CPU: {cpu_summary}")
    finally:
        app.quit()
        temp.cleanup()
    print("E2E OK ·", len(results), "partidas completas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
