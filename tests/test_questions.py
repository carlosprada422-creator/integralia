"""Pruebas del generador de preguntas y de la exactitud de opciones."""
from __future__ import annotations

import unittest

from integralia.questions import QuestionGenerator, _ensure_four


class QuestionTests(unittest.TestCase):
    def test_generated_questions_are_well_formed(self) -> None:
        generator = QuestionGenerator(seed=1234)
        for difficulty in range(1, 5):
            for _ in range(80):
                question = generator.generate(difficulty)
                self.assertEqual(question.difficulty, difficulty)
                self.assertEqual(len(question.options), 4)
                self.assertEqual(len(set(question.options)), 4)
                self.assertTrue(0 <= question.correct_index < 4)
                self.assertEqual(question.correct_option, question.options[question.correct_index])
                self.assertTrue(question.prompt.strip())
                self.assertTrue(question.explanation.strip())
                self.assertIn(question.kind, {"multiple", "graph", "reasoning"})
                if question.plot is not None:
                    self.assertLess(question.plot.a, question.plot.b)

    def test_challenge_raises_difficulty(self) -> None:
        generator = QuestionGenerator(seed=99)
        for _ in range(40):
            question = generator.generate(2, "challenge")
            self.assertEqual(question.difficulty, 3)
            self.assertEqual(question.tile_kind, "challenge")

    def test_modalities_appear(self) -> None:
        generator = QuestionGenerator(seed=2024)
        kinds = {generator.generate(4).kind for _ in range(300)}
        self.assertEqual(kinds, {"multiple", "graph", "reasoning"})

    def test_taller_workbook_exercises_are_included(self) -> None:
        """16 de los 24 ejercicios del Taller CUN están integrados (> 30 %)."""
        generator = QuestionGenerator(seed=77)
        methods = sorted(
            name for name in dir(generator) if name.startswith("_taller_")
        )
        self.assertGreaterEqual(len(methods), 16)
        topics = set()
        for name in methods:
            raw = getattr(generator, name)()
            self.assertTrue(raw.topic.startswith("Taller CUN"))
            self.assertTrue(raw.correct.strip())
            options = _ensure_four(raw.correct, raw.distractors)
            self.assertEqual(len(options), 4)
            self.assertEqual(len(set(options)), 4)
            self.assertIn(raw.correct, options)
            topics.add(raw.topic)
        self.assertGreaterEqual(len(topics), 12)

        generated = [
            generator.generate(difficulty)
            for difficulty in range(1, 5)
            for _ in range(300)
        ]
        self.assertTrue(
            any(q.topic.startswith("Taller CUN") for q in generated)
        )


if __name__ == "__main__":
    unittest.main()
