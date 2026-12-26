"""Pruebas del almacén documental local y de la autenticación."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from integralia.database import DocumentDB


class DatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "db.json"
        self.db = DocumentDB(self.path)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_create_and_authenticate(self) -> None:
        user, error = self.db.create_user("Ada_L", "secreto123", "nova")
        self.assertIsNone(error)
        self.assertIsNotNone(user)
        self.assertEqual(user["username"], "Ada_L")
        self.assertNotIn("secreto123", self.path.read_text(encoding="utf-8"))

        same, error = self.db.authenticate("ada_l", "secreto123")
        self.assertIsNone(error)
        self.assertIsNotNone(same)
        self.assertEqual(same["username"], "Ada_L")

        bad, error = self.db.authenticate("Ada_L", "incorrecta")
        self.assertIsNone(bad)
        self.assertIn("Contraseña", error or "")

    def test_validation_and_duplicates(self) -> None:
        user, error = self.db.create_user("ab", "secreto123")
        self.assertIsNone(user)
        self.assertIn("3 a 16", error or "")

        user, error = self.db.create_user("valido", "123")
        self.assertIsNone(user)
        self.assertIn("6 caracteres", error or "")

        self.db.create_user("valido", "secreto123")
        user, error = self.db.create_user("VALIDO", "secreto123")
        self.assertIsNone(user)
        self.assertIn("ya está registrado", error or "")

    def test_answers_and_match_history(self) -> None:
        self.db.create_user("jugador", "secreto123", "prisma")
        for index in range(3):
            self.db.record_answer("jugador", index != 1, 12 + index, index)
        user = self.db.get_user("jugador")
        self.assertEqual(user["stats"]["questions"], 3)
        self.assertEqual(user["stats"]["correct"], 2)
        self.assertEqual(user["stats"]["wrong"], 1)
        self.assertEqual(user["stats"]["best_position"], 14)

        self.db.record_match(
            "jugador", result="win", rank=1, position=100, correct=9, wrong=2,
            duration=321.4, players=2,
        )
        user = self.db.get_user("jugador")
        self.assertEqual(user["stats"]["games"], 1)
        self.assertEqual(user["stats"]["wins"], 1)
        self.assertEqual(user["stats"]["best_position"], 100)
        self.assertEqual(user["history"][0]["result"], "win")
        self.assertEqual(user["history"][0]["duration"], 321)

    def test_persistence_and_avatar(self) -> None:
        self.db.create_user("persistente", "secreto123", "nova")
        self.assertTrue(self.db.set_avatar("persistente", "cometa"))
        self.assertFalse(self.db.set_avatar("persistente", "inexistente"))

        reopened = DocumentDB(self.path)
        user = reopened.get_user("persistente")
        self.assertEqual(user["avatar"], "cometa")
        self.assertTrue(reopened.authenticate("persistente", "secreto123")[0])

    def test_leaderboard(self) -> None:
        self.db.create_user("uno", "secreto123")
        self.db.create_user("dos", "secreto123")
        self.db.record_match(
            "uno", result="win", rank=1, position=100, correct=10, wrong=1,
            duration=200, players=2,
        )
        self.db.record_match(
            "dos", result="loss", rank=2, position=60, correct=5, wrong=5,
            duration=200, players=2,
        )
        leaders = self.db.leaderboard(limit=2)
        self.assertEqual(leaders[0]["username"], "uno")


if __name__ == "__main__":
    unittest.main()
