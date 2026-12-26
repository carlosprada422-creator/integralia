"""Pruebas de las reglas de turnos, vidas, rachas y casillas."""
from __future__ import annotations

import unittest

from integralia import config as C
from integralia.game import GameSession, Player, make_cpu
from integralia.questions import Question


def make_question() -> Question:
    return Question(
        prompt="¿Cuánto vale la integral?",
        options=["8", "16", "4", "2"],
        correct_index=0,
        explanation="Se aplica la regla de la potencia.",
        topic="Integral definida",
        kind="multiple",
        difficulty=1,
    )


def make_player(position: int = 1, lives: int = 3) -> Player:
    return Player(
        id="user:test", name="Test", avatar="nova", username="test",
        position=position, lives=lives,
    )


class GameRuleTests(unittest.TestCase):
    def session(self, position: int = 1, lives: int = 3, streak: int = 0) -> GameSession:
        player = make_player(position, lives)
        player.streak = streak
        return GameSession([player], seed=7)

    def test_normal_correct_stays_and_increments_streak(self) -> None:
        game = self.session(position=10)
        result = game.resolve_answer(make_question(), True)
        player = game.current
        self.assertTrue(result.correct)
        self.assertEqual(player.position, 10)
        self.assertEqual(player.streak, 1)
        self.assertEqual(player.lives, 3)
        self.assertFalse(result.extra_roll)

    def test_normal_wrong_loses_life_stays(self) -> None:
        game = self.session(position=10)
        result = game.resolve_answer(make_question(), False)
        player = game.current
        self.assertEqual(player.position, 10)
        self.assertEqual(player.lives, 2)
        self.assertEqual(player.streak, 0)
        self.assertTrue(result.lost_life)

    def test_ladder_correct_climbs_and_wrong_blocks(self) -> None:
        game = self.session(position=4)
        result = game.resolve_answer(make_question(), True)
        self.assertEqual(game.current.position, 16)
        self.assertEqual([m.target for m in result.moves], [16])

        game = self.session(position=12)
        result = game.resolve_answer(make_question(), False)
        self.assertEqual(game.current.position, 12)
        self.assertTrue(result.lost_life)

    def test_slide_wrong_descends_and_correct_grants_extra(self) -> None:
        game = self.session(position=19)
        result = game.resolve_answer(make_question(), False)
        self.assertEqual(game.current.position, 8)
        self.assertTrue(result.moves and result.moves[0].kind == "slide")

        game = self.session(position=31)
        result = game.resolve_answer(make_question(), True)
        self.assertEqual(game.current.position, 31)
        self.assertTrue(result.extra_roll)
        self.assertTrue(game.current.extra_roll)

    def test_challenge_and_reward(self) -> None:
        game = self.session(position=7)
        result = game.resolve_answer(make_question(), True)
        self.assertEqual(game.current.position, 10)
        self.assertEqual(result.moves[0].kind, "challenge")

        game = self.session(position=5)
        result = game.resolve_answer(make_question(), True)
        self.assertEqual(game.current.position, 5)
        self.assertTrue(result.extra_roll)

    def test_dynamic_streak_ladder(self) -> None:
        game = self.session(position=10, streak=2)
        result = game.resolve_answer(make_question(), True)
        self.assertTrue(result.streak_used)
        self.assertEqual(game.current.streak, 0)
        self.assertIn(game.current.position, {13, 14, 15, 16})
        self.assertTrue(any(m.kind == "streak" for m in result.moves))

    def test_empty_lives_dynamic_slide_restores_one(self) -> None:
        game = self.session(position=50, lives=1)
        result = game.resolve_answer(make_question(), False)
        player = game.current
        self.assertTrue(result.lives_restored)
        self.assertEqual(player.lives, 1)
        self.assertTrue(44 <= player.position <= 47)
        self.assertEqual(result.moves[0].kind, "dynamic_slide")

    def test_empty_lives_after_slide_never_moves_forward(self) -> None:
        game = self.session(position=19, lives=1)
        result = game.resolve_answer(make_question(), False)
        player = game.current
        self.assertTrue(result.lives_restored)
        self.assertEqual(player.lives, 1)
        self.assertLessEqual(player.position, 8)
        self.assertGreaterEqual(player.position, 2)
        kinds = [m.kind for m in result.moves]
        self.assertEqual(kinds, ["slide", "dynamic_slide"])

    def test_win_by_dynamic_ladder(self) -> None:
        game = self.session(position=98, streak=2)
        result = game.resolve_answer(make_question(), True)
        self.assertTrue(result.won)
        self.assertTrue(game.finished)
        self.assertEqual(game.winner, game.current)
        self.assertEqual(game.current.position, C.BOARD_TILES)

    def test_cpu_player_flags_and_level(self) -> None:
        cpu = make_cpu(2, "prisma", 0.85)
        self.assertTrue(cpu.is_cpu)
        self.assertFalse(cpu.is_guest)
        self.assertEqual(cpu.username, "")
        self.assertEqual(cpu.avatar, "prisma")
        self.assertEqual(cpu.cpu_level, "Difícil")

    def test_next_turn_skips_finished_player(self) -> None:
        first = make_player(position=100)
        second = Player(id="user:second", name="Dos", avatar="prisma", username="dos")
        game = GameSession([first, second], seed=3)
        first.position = C.BOARD_TILES
        following = game.next_turn()
        self.assertIs(following, second)


if __name__ == "__main__":
    unittest.main()
