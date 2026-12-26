"""Prueba de humo: construye y dibuja todas las escenas sin ventana real."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

from integralia.app import App  # noqa: E402
from integralia.game import Player, make_cpu, make_guest  # noqa: E402
from integralia.questions import QuestionGenerator  # noqa: E402
from integralia.scenes.auth import AuthScene  # noqa: E402
from integralia.scenes.game_scene import FEEDBACK, QUESTION, ROLL, WON, GameScene  # noqa: E402
from integralia.scenes.lobby import LobbyScene  # noqa: E402
from integralia.scenes.profile import ProfileScene  # noqa: E402
from integralia.scenes.results import ResultsScene  # noqa: E402


class SmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        cls.app = App(db_path=Path(cls.temp.name) / "db.json")
        user, error = cls.app.db.create_user("smoke", "secreto123", "nova")
        assert user is not None, error
        cls.app.user = cls.app.db.get_user("smoke")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.app.quit()
        cls.temp.cleanup()

    def surface(self) -> pygame.Surface:
        return pygame.Surface((1280, 800))

    def test_auth_and_lobby_render(self) -> None:
        auth = AuthScene(self.app)
        auth.set_mode("register")
        auth.update(0.016)
        auth.draw(self.surface())

        lobby = LobbyScene(self.app)
        lobby.on_enter()
        lobby.update(0.016)
        lobby.draw(self.surface())
        lobby.overlay = "rules"
        lobby.draw(self.surface())
        lobby.overlay = "ranking"
        lobby.draw(self.surface())
        lobby.overlay = "picker"
        lobby.draw(self.surface())
        lobby.add_cpu()
        self.assertTrue(any(p["kind"] == "cpu" for p in lobby.players))
        lobby.update(0.016)
        lobby.draw(self.surface())

    def test_window_scaling_keeps_clicks_aligned(self) -> None:
        """La ventana cabe en pantalla y los clicks se convierten al lienzo."""
        width, height = App._fit_window_size()
        self.assertLessEqual(width, 1280)
        self.assertLessEqual(height, 800)
        self.assertGreaterEqual(width, 640)
        self.assertGreaterEqual(height, 400)
        self.assertEqual(
            App._to_logical_pos((518, 324), (1036, 648)), (640, 400)
        )

        win_w, win_h = self.app.screen.get_size()
        event = pygame.event.Event(
            pygame.MOUSEBUTTONDOWN, pos=(win_w // 2, win_h // 2), button=1
        )
        expected = App._to_logical_pos(event.pos, (win_w, win_h))
        self.assertEqual(self.app._scaled_event(event).pos, expected)

    def test_cpu_turn_autoplays(self) -> None:
        user = self.app.user or {}
        human = Player(
            id="user:smoke", name=user.get("display_name", "Smoke"),
            avatar=user.get("avatar", "nova"), username="smoke",
        )
        cpu = make_cpu(1, "prisma")
        game = GameScene(self.app, [human, cpu])
        game.session.current_index = 1
        game.phase = ROLL
        game.update(0.016)
        game.draw(self.surface())

        for _ in range(400):
            game.update(0.05)
            if game.phase == QUESTION:
                break
        self.assertEqual(game.phase, QUESTION)
        self.assertIsNotNone(game.question)

        for _ in range(400):
            game.update(0.05)
            if game.phase == FEEDBACK:
                break
        self.assertEqual(game.phase, FEEDBACK)
        self.assertIsNotNone(game.chosen)
        game.draw(self.surface())

        for _ in range(700):
            game.update(0.05)
            if game.phase in {ROLL, WON}:
                break
        self.assertIn(game.phase, {ROLL, WON})
        game.draw(self.surface())

    def test_profile_render(self) -> None:
        profile = ProfileScene(self.app)
        profile.update(0.016)
        profile.draw(self.surface())
        profile.open_avatar_overlay()
        profile.update(0.016)
        profile.draw(self.surface())

    def test_game_flow_and_question_modal(self) -> None:
        user = self.app.user or {}
        first = Player(
            id="user:smoke", name=user.get("display_name", "Smoke"),
            avatar=user.get("avatar", "nova"), username="smoke",
        )
        guest = make_guest(1, "prisma")
        game = GameScene(self.app, [first, guest])
        game.update(0.016)
        game.draw(self.surface())

        # Pregunta forzada, incluida una variante gráfica.
        generator = QuestionGenerator(seed=5)
        question = generator.generate(2)
        for _ in range(60):
            if question.plot is not None:
                break
            question = generator.generate(3)
        game.session.current.position = 27
        game.question = question
        game.phase = QUESTION
        game.draw(self.surface())
        game.choose(question.correct_index)
        self.assertEqual(game.phase, FEEDBACK)
        game.update(0.016)
        game.draw(self.surface())
        game.continue_feedback()

        # Deja correr la resolución y el cambio de turno.
        for _ in range(600):
            game.update(0.05)
            if game.phase in {ROLL, WON}:
                break
        self.assertIn(game.phase, {ROLL, WON})
        game.draw(self.surface())
        self.assertGreaterEqual((self.app.db.get_user("smoke") or {}).get("stats", {}).get("questions", 0), 1)

        game.paused = True
        game.draw(self.surface())
        game.paused = False

        # Sesión terminada para la pantalla de resultados.
        game.session.trigger_finish(first)
        game._record_match()
        results = ResultsScene(self.app, game.session)
        results.on_enter()
        results.update(0.016)
        results.draw(self.surface())
        results.rematch  # método disponible para la revancha


if __name__ == "__main__":
    unittest.main()
