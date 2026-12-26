"""Generador de preguntas de cálculo integral.

Las respuestas numéricas se calculan con aritmética exacta (SymPy/Fraction) y
los distractores se construyen a partir de errores típicos. Cada pregunta
incluye una explicación del procedimiento para reforzar el aprendizaje.
"""
from __future__ import annotations

import math
import random
from collections import deque
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Callable

import sympy as sp

from . import config as C
from .utils import pretty_expr, subscript, superscript

X = sp.Symbol("x")


# ---------------------------------------------------------------------------
# Modelo
# ---------------------------------------------------------------------------
@dataclass
class PlotSpec:
    f: Callable[[float], float]
    a: float
    b: float
    label_f: str
    g: Callable[[float], float] | None = None
    label_g: str | None = None
    fill_under: bool = True
    title: str = "Área bajo la curva"
    x_min: float | None = None
    x_max: float | None = None


@dataclass
class Question:
    prompt: str
    options: list[str]
    correct_index: int
    explanation: str
    topic: str
    kind: str  # multiple | graph | reasoning
    difficulty: int
    tile_kind: str = "normal"
    plot: PlotSpec | None = None
    signature: str = ""
    answer_value: Fraction | None = None

    @property
    def correct_option(self) -> str:
        return self.options[self.correct_index]

    @property
    def kind_label(self) -> str:
        return {
            "multiple": "Selección múltiple",
            "graph": "Interpretación gráfica",
            "reasoning": "Razonamiento matemático",
        }.get(self.kind, "Pregunta")


@dataclass
class _RawQuestion:
    prompt: str
    correct: str
    distractors: list[str]
    explanation: str
    topic: str
    kind: str
    plot: PlotSpec | None = None
    answer_value: Fraction | None = None


# ---------------------------------------------------------------------------
# Formato
# ---------------------------------------------------------------------------
def _coef_str(value: Fraction | int | float) -> str:
    value = Fraction(value).limit_denominator(10_000)
    if value.denominator == 1:
        return str(abs(value.numerator))
    return f"{abs(value.numerator)}/{value.denominator}"


def _num_str(value: Fraction | int | float) -> str:
    value = Fraction(value).limit_denominator(10_000)
    if value.denominator == 1:
        return str(value.numerator)
    sign = "−" if value < 0 else ""
    return f"{sign}{abs(value.numerator)}/{value.denominator}"


def _poly(terms: dict[int, Fraction | int | float]) -> str:
    """Construye un polinomio legible a partir de {exponente: coeficiente}."""
    items = sorted(
        ((exp, Fraction(coef)) for exp, coef in terms.items() if Fraction(coef) != 0),
        key=lambda kv: kv[0],
        reverse=True,
    )
    if not items:
        return "0"
    pieces: list[str] = []
    for i, (exp, coef) in enumerate(items):
        sign = "−" if coef < 0 else (" + " if i > 0 else "")
        mag = abs(coef)
        if exp == 0:
            body = _coef_str(mag)
        else:
            if mag == 1:
                body = ""
            elif mag.denominator == 1:
                body = str(mag.numerator)
            else:
                body = f"({mag.numerator}/{mag.denominator})"
            var = "x" if exp == 1 else f"x{superscript(str(exp))}"
            body += var
        pieces.append(f"{sign}{body}")
    text = "".join(pieces).replace("+ ", "+ ").replace("−", "−")
    return text.strip()


def _bounds(a: int | str, b: int | str) -> str:
    def is_simple(v: int | str) -> bool:
        return isinstance(v, int) or (isinstance(v, str) and v.isdigit())

    if is_simple(a) and is_simple(b):
        return f"{subscript(str(a))}{superscript(str(b))}"
    return f"[{a}, {b}]"


def _integral(expr: str, a: int | str | None = None, b: int | str | None = None) -> str:
    if a is None:
        return f"∫ ({expr}) dx"
    return f"∫{_bounds(a, b)} ({expr}) dx"


def _num_options(value: Fraction, unit: str = "", spread: int = 3) -> list[str]:
    """Distractores numéricos plausibles y distintos del valor correcto."""
    cands: list[Fraction] = [
        -value,
        value + 1,
        value - 1,
        value * 2,
        value / 2 if value != 0 else Fraction(1, 2),
        value + spread,
        value - spread,
        value + Fraction(1, 2),
        value - Fraction(1, 2),
        value + Fraction(2, 3),
        value - Fraction(2, 3),
        value + Fraction(1, 3),
        value * Fraction(3, 2),
        value * Fraction(2, 3),
    ]
    out: list[str] = []
    suffix = f" {unit}" if unit else ""
    for c in cands:
        text = f"{_num_str(c)}{suffix}"
        if c != value and text not in out:
            out.append(text)
        if len(out) >= 3:
            break
    return out


def _ensure_four(correct: str, distractors: list[str]) -> list[str]:
    options = [correct]
    for d in distractors:
        if d and d != correct and d not in options:
            options.append(d)
        if len(options) == 4:
            break
    fallback = ["0", "1", "−1", "2", "1/2", "π", "e", "x + C", "No existe"]
    for f in fallback:
        if len(options) >= 4:
            break
        if f != correct and f not in options:
            options.append(f)
    return options[:4]


# ---------------------------------------------------------------------------
# Plantillas
# ---------------------------------------------------------------------------
class QuestionGenerator:
    def __init__(self, seed: int | None = None) -> None:
        self.rng = random.Random(seed)
        self._recent: deque[str] = deque(maxlen=50)

    # -- API ---------------------------------------------------------------
    def generate(self, difficulty: int, tile_kind: str = "normal") -> Question:
        difficulty = max(1, min(4, int(difficulty)))
        # Una casilla de desafío añade dificultad y suele pedir razonamiento.
        if tile_kind == "challenge":
            difficulty = min(4, difficulty + 1)
        kinds = {
            1: ["multiple"] * 7 + ["graph"] * 1 + ["reasoning"] * 2,
            2: ["multiple"] * 5 + ["graph"] * 3 + ["reasoning"] * 2,
            3: ["multiple"] * 4 + ["graph"] * 4 + ["reasoning"] * 2,
            4: ["multiple"] * 5 + ["graph"] * 3 + ["reasoning"] * 2,
        }[difficulty]
        # El tipo se elige una vez para conservar la mezcla de modalidades.
        kind = self.rng.choice(kinds)
        raw: _RawQuestion | None = None
        for attempt in range(12):
            candidate = self._make(kind, difficulty)
            if candidate is None:
                continue
            signature = f"{candidate.prompt}|{candidate.correct}"
            raw = candidate
            if signature in self._recent and attempt < 9:
                continue
            break
        if raw is None:
            return self._fallback(difficulty, tile_kind)
        signature = f"{raw.prompt}|{raw.correct}"
        options = _ensure_four(raw.correct, raw.distractors)
        if len(options) != 4 or raw.correct not in options:
            return self._fallback(difficulty, tile_kind)
        self.rng.shuffle(options)
        correct_index = options.index(raw.correct)
        question = Question(
            prompt=raw.prompt,
            options=options,
            correct_index=correct_index,
            explanation=raw.explanation,
            topic=raw.topic,
            kind=raw.kind,
            difficulty=difficulty,
            tile_kind=tile_kind,
            plot=raw.plot,
            signature=signature,
            answer_value=raw.answer_value,
        )
        self._recent.append(signature)
        return question
        # Respaldo determinista (no debería ocurrir).
        return self._fallback(difficulty, tile_kind)

    def _make(self, kind: str, difficulty: int) -> _RawQuestion | None:
        rng = self.rng
        if kind == "graph":
            templates = {
                1: [self._graph_linear],
                2: [self._graph_quadratic, self._graph_linear, self._taller_graph_riemann],
                3: [self._graph_quadratic, self._graph_between, self._graph_between_basic],
                4: [self._graph_between_advanced, self._graph_between, self._graph_quadratic],
            }[difficulty]
        elif kind == "reasoning":
            templates = {
                1: [self._reason_concept, self._reason_ftc_simple, self._reason_integral_value],
                2: [self._reason_average, self._reason_concept, self._reason_accumulation,
                    self._reason_integral_value, self._taller_riemann_right, self._taller_motion],
                3: [self._reason_riemann, self._reason_accumulation, self._reason_average,
                    self._reason_ftc, self._taller_riemann_midpoint,
                    self._taller_riemann_limit, self._taller_initial_value],
                4: [self._reason_improper, self._reason_riemann, self._reason_ftc,
                    self._reason_average, self._taller_matlab_constant],
            }[difficulty]
        else:
            templates = {
                1: [self._int_power_def, self._int_power_indef, self._int_constant,
                    self._taller_basic_poly_indef],
                2: [self._int_poly_def, self._int_trig, self._int_linear_sub,
                    self._int_exp_indef, self._taller_algebra_product,
                    self._taller_cancel, self._taller_trig_mix, self._taller_trig_identity],
                3: [self._int_substitution, self._int_ln, self._int_exp_def,
                    self._int_power_indef, self._taller_rational_powers,
                    self._taller_algebra_sqrt, self._taller_exp_log,
                    self._taller_rational_log],
                4: [self._int_parts_exp, self._int_parts_trig, self._int_parts_ln,
                    self._int_definite_parts, self._int_improper],
            }[difficulty]
        return rng.choice(templates)()

    def _fallback(self, difficulty: int, tile_kind: str) -> Question:
        raw = self._int_power_def()
        options = _ensure_four(raw.correct, raw.distractors)
        self.rng.shuffle(options)
        return Question(
            prompt=raw.prompt,
            options=options,
            correct_index=options.index(raw.correct),
            explanation=raw.explanation,
            topic=raw.topic,
            kind="multiple",
            difficulty=difficulty,
            tile_kind=tile_kind,
            signature=raw.prompt,
            answer_value=raw.answer_value,
        )

    # -- Dificultad 1: integrales ------------------------------------------
    def _int_power_def(self) -> _RawQuestion:
        rng = self.rng
        n = rng.randint(1, 4)
        b = rng.randint(2, 4)
        m = rng.randint(1, 3)
        k = m * (n + 1)
        terms = {n: k}
        expr = _poly(terms)
        value = Fraction(m * b ** (n + 1))
        prompt = f"Resuelve la integral definida:\n{_integral(expr, 0, b)} = ?"
        explanation = (
            f"Aplicamos la regla de la potencia: ∫ kxⁿ dx = k·xⁿ⁺¹/(n+1).\n"
            f"Aquí n = {n}, así que la antiderivada es {_poly({n + 1: Fraction(k, n + 1)})}.\n"
            f"Evaluamos en los límites: F({b}) − F(0) = {_num_str(value)}."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=_num_str(value),
            distractors=_num_options(value, spread=2),
            explanation=explanation,
            topic="Regla de la potencia",
            kind="multiple",
            answer_value=value,
        )

    def _int_power_indef(self) -> _RawQuestion:
        rng = self.rng
        n = rng.randint(1, 5)
        m = rng.randint(1, 4)
        k = m * (n + 1)
        expr = _poly({n: k})
        correct = f"{_poly({n + 1: m})} + C"
        prompt = f"Calcula la integral indefinida:\n{_integral(expr)} = ?"
        dist = [
            f"{_poly({n + 1: m})}",
            f"{_poly({n + 1: Fraction(k, n + 1)})} + C",
            f"{_poly({n: m})} + C",
            f"{_poly({n + 1: m * (n + 1)})} + C",
            f"{_poly({n + 2: Fraction(m, n + 2)})} + C",
        ]
        explanation = (
            f"La regla de la potencia indica ∫ xⁿ dx = xⁿ⁺¹/(n+1) + C.\n"
            f"Con n = {n} y coeficiente {k}, dividimos entre {n + 1}: "
            f"{k}/({n + 1}) = {_num_str(Fraction(k, n + 1))}. Por eso el resultado es {correct}."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=dist,
            explanation=explanation,
            topic="Integral indefinida",
            kind="multiple",
        )

    def _int_constant(self) -> _RawQuestion:
        rng = self.rng
        k = rng.randint(2, 12)
        prompt = f"Calcula la integral indefinida:\n∫ {k} dx = ?"
        correct = f"{k}x + C"
        dist = [f"{k}x", f"{k} + C", f"x/{k} + C", f"{k}x² + C", f"{k + 1}x + C"]
        explanation = (
            "La integral de una constante k es kx + C, porque al derivar kx se obtiene k.\n"
            "No olvides la constante de integración C."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=dist,
            explanation=explanation,
            topic="Integral de una constante",
            kind="multiple",
        )

    # -- Dificultad 2 --------------------------------------------------------
    def _int_poly_def(self) -> _RawQuestion:
        rng = self.rng
        a2 = rng.randint(1, 4)
        a1 = rng.randint(-3, 4)
        a0 = rng.randint(-2, 4)
        if a1 == 0 and a0 == 0:
            a0 = 2
        b = rng.randint(2, 4)
        expr = _poly({2: a2, 1: a1, 0: a0})
        expr_sp = a2 * X**2 + a1 * X + a0
        value_sp = sp.integrate(expr_sp, (X, 0, b))
        value = Fraction(int(sp.numer(value_sp)), int(sp.denom(value_sp)))
        prompt = f"Resuelve la integral definida:\n{_integral(expr, 0, b)} = ?"
        # Error clásico: evaluar solo en el límite superior.
        upper = Fraction(a2 * b**3, 3) + Fraction(a1 * b**2, 2) + a0 * b
        dist = _num_options(value, spread=4)
        extra = [
            _num_str(upper),
            _num_str(-value),
            _num_str(value + b),
            _num_str(value - a0),
        ]
        for e in extra:
            if e != _num_str(value) and e not in dist:
                dist.append(e)
        explanation = (
            f"Integramos término a término: ∫ ({expr}) dx = "
            f"{_poly({3: Fraction(a2, 3), 2: Fraction(a1, 2), 1: a0})} + C.\n"
            f"Después evaluamos F({b}) − F(0) = {_num_str(value)}."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=_num_str(value),
            distractors=dist[:3],
            explanation=explanation,
            topic="Integral definida de un polinomio",
            kind="multiple",
            answer_value=value,
        )

    def _int_trig(self) -> _RawQuestion:
        rng = self.rng
        func = rng.choice(["sin", "cos"])
        k = rng.randint(2, 5)
        if func == "sin":
            b = rng.choice(["π/2", "π"])
            value = k * (1 if b == "π/2" else 2)
            expr = f"{k}·sin(x)"
            explanation = (
                "La antiderivada de sin(x) es −cos(x).\n"
                f"Entonces ∫ {k}sin(x) dx = −{k}cos(x). Al evaluar entre 0 y {b} "
                f"se obtiene {value}."
            )
            dist = [_num_str(-value), _num_str(value * 2), "0", _num_str(Fraction(k, 2))]
        else:
            b = rng.choice(["π/2", "π"])
            value = k * (1 if b == "π/2" else 0)
            expr = f"{k}·cos(x)"
            explanation = (
                "La antiderivada de cos(x) es sin(x).\n"
                f"∫ {k}cos(x) dx = {k}sin(x). Al evaluar entre 0 y {b} se obtiene {value}."
            )
            dist = [_num_str(k), _num_str(-k), _num_str(Fraction(k, 2)), _num_str(2 * k)]
        prompt = f"Resuelve la integral definida:\n{_integral(expr, 0, b)} = ?"
        return _RawQuestion(
            prompt=prompt,
            correct=_num_str(value),
            distractors=dist,
            explanation=explanation,
            topic="Integrales trigonométricas",
            kind="multiple",
            answer_value=Fraction(value),
        )

    def _int_linear_sub(self) -> _RawQuestion:
        rng = self.rng
        a = rng.randint(2, 4)
        b = rng.randint(-3, 4)
        n = rng.randint(2, 4)
        inside = _poly({1: a, 0: b})
        expr = f"({inside}){superscript(str(n))}"
        denom = a * (n + 1)
        correct = f"({inside}){superscript(str(n + 1))}/{denom} + C"
        dist = [
            f"({inside}){superscript(str(n + 1))}/{n + 1} + C",
            f"({inside}){superscript(str(n))}/{denom} + C",
            f"{a}·({inside}){superscript(str(n + 1))}/{n + 1} + C",
            f"({inside}){superscript(str(n + 1))}/{denom}",
        ]
        prompt = f"Calcula la integral indefinida:\n{_integral(expr)} = ?"
        explanation = (
            f"Con la sustitución u = {inside}, du = {a} dx, de modo que dx = du/{a}.\n"
            f"Entonces ∫ u{superscript(str(n))}·du/{a} = u{superscript(str(n + 1))}/"
            f"({a}·{n + 1}) + C. Al volver a x se obtiene {correct}."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=dist,
            explanation=explanation,
            topic="Sustitución lineal",
            kind="multiple",
        )

    def _int_exp_indef(self) -> _RawQuestion:
        rng = self.rng
        a = rng.randint(2, 4)
        m = rng.randint(1, 3)
        k = a * m
        correct = f"{m}e{superscript(str(a))}{superscript('x')} + C"
        expr = f"{k}e{superscript(str(a))}{superscript('x')}"
        dist = [
            f"{k}e{superscript(str(a))}{superscript('x')} + C",
            f"{m}e{superscript(str(a))}{superscript('x')}",
            f"{k}a·e{superscript(str(a))}{superscript('x')} + C",
            f"e{superscript(str(a))}{superscript('x')}/{m} + C",
        ]
        prompt = f"Calcula la integral indefinida:\n{_integral(expr)} = ?"
        explanation = (
            f"Como d/dx[e{superscript(str(a))}{superscript('x')}] = {a}e{superscript(str(a))}{superscript('x')}, "
            f"dividimos el coeficiente {k} entre {a}.\n"
            f"El resultado es {m}e{superscript(str(a))}{superscript('x')} + C."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=dist,
            explanation=explanation,
            topic="Integral exponencial",
            kind="multiple",
        )

    # -- Dificultad 3 --------------------------------------------------------
    def _int_substitution(self) -> _RawQuestion:
        rng = self.rng
        n = rng.randint(1, 3)
        b = rng.choice([1, 2])
        # ∫_0^b 2x (x²+1)^n dx
        value = Fraction((b**2 + 1) ** (n + 1) - 1, n + 1)
        expr = f"2x(x² + 1){superscript(str(n))}"
        prompt = f"Resuelve la integral definida:\n{_integral(expr, 0, b)} = ?"
        dist = _num_options(value, spread=3)
        dist += [
            _num_str(Fraction((b**2 + 1) ** (n + 1), n + 1)),
            _num_str(Fraction(b ** (2 * n + 2), n + 1)),
        ]
        explanation = (
            f"Haz u = x² + 1; entonces du = 2x dx. Los límites cambian de 0→1 y "
            f"{b}→{b**2 + 1}.\n"
            f"∫ u{superscript(str(n))} du = u{superscript(str(n + 1))}/{n + 1}. "
            f"Evaluando: (({b**2 + 1}){superscript(str(n + 1))} − 1)/{n + 1} = {_num_str(value)}."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=_num_str(value),
            distractors=dist[:3],
            explanation=explanation,
            topic="Sustitución",
            kind="multiple",
            answer_value=value,
        )

    def _int_ln(self) -> _RawQuestion:
        rng = self.rng
        k = rng.randint(2, 6)
        prompt = f"Calcula la integral indefinida:\n{_integral(f'{k}/x')} = ?"
        correct = f"{k} ln|x| + C"
        dist = [f"{k} ln|x|", f"ln|x|/{k} + C", f"{k}/x² + C", f"{k}x·ln|x| + C", f"−{k}/x² + C"]
        explanation = (
            "La integral de 1/x es ln|x|. Por linealidad, el coeficiente k se conserva.\n"
            f"Por eso ∫ {k}/x dx = {k} ln|x| + C. El valor absoluto evita problemas cuando x < 0."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=dist,
            explanation=explanation,
            topic="Integral de 1/x",
            kind="multiple",
        )

    def _int_exp_def(self) -> _RawQuestion:
        rng = self.rng
        k = rng.randint(1, 5)
        prompt = f"Resuelve la integral definida:\n{_integral(f'{k}e{superscript(str('x'))}', 0, 1)} = ?"
        correct = f"{k}(e − 1)"
        dist = [f"{k}e", f"{k}(e + 1)", f"e − 1", f"{k}/e", f"e{superscript(str(k))} − 1"]
        explanation = (
            f"La antiderivada de {k}eˣ es {k}eˣ.\n"
            f"Evaluamos: {k}e¹ − {k}e⁰ = {k}e − {k} = {k}(e − 1)."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=dist,
            explanation=explanation,
            topic="Integral exponencial definida",
            kind="multiple",
        )

    # -- Dificultad 4 --------------------------------------------------------
    def _int_parts_exp(self) -> _RawQuestion:
        rng = self.rng
        k = rng.randint(1, 5)
        coeff = "" if k == 1 else f"{k}"
        prompt = f"Calcula la integral indefinida:\n∫ {coeff}x·eˣ dx = ?"
        correct = f"{coeff}eˣ(x − 1) + C" if coeff else "eˣ(x − 1) + C"
        dist = [
            f"{coeff}eˣ(x + 1) + C",
            f"{coeff}x·eˣ + C",
            f"{coeff}eˣ(x − 1)",
            f"{coeff}eˣ(1 − x) + C",
            f"{coeff}x²eˣ/2 + C",
        ]
        explanation = (
            "Usamos integración por partes: u = x, dv = eˣ dx.\n"
            "Entonces du = dx y v = eˣ. La fórmula ∫u dv = uv − ∫v du da "
            "x·eˣ − ∫eˣ dx = x·eˣ − eˣ + C = eˣ(x − 1) + C.\n"
            f"El coeficiente {k} se conserva por linealidad."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=dist,
            explanation=explanation,
            topic="Integración por partes",
            kind="multiple",
        )

    def _int_parts_trig(self) -> _RawQuestion:
        rng = self.rng
        k = rng.randint(1, 4)
        coeff = "" if k == 1 else f"{k}"
        prompt = f"Calcula la integral indefinida:\n∫ {coeff}x·cos(x) dx = ?"
        correct = f"{coeff}x·sin(x) + {coeff}cos(x) + C" if coeff else "x·sin(x) + cos(x) + C"
        dist = [
            f"{coeff}x·sin(x) − {coeff}cos(x) + C",
            f"−{coeff}x·cos(x) + {coeff}sin(x) + C",
            f"{coeff}x·cos(x) + {coeff}sin(x) + C",
            f"{coeff}x·sin(x) + {coeff}cos(x)",
        ]
        explanation = (
            "Tomamos u = x y dv = cos(x) dx, así que du = dx y v = sin(x).\n"
            "∫x·cos(x) dx = x·sin(x) − ∫sin(x) dx = x·sin(x) + cos(x) + C.\n"
            f"Al multiplicar por {k}, todos los términos conservan ese factor."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=dist,
            explanation=explanation,
            topic="Integración por partes",
            kind="multiple",
        )

    def _int_parts_ln(self) -> _RawQuestion:
        rng = self.rng
        k = rng.randint(2, 4)
        prompt = f"Calcula la integral indefinida:\n∫ ln({k}x) dx = ?"
        correct = f"x·ln({k}x) − x + C"
        dist = [
            f"x·ln({k}x) + x + C",
            f"1/({k}x) + C",
            f"x·ln({k}x) + C",
            f"ln({k}x) − x + C",
            f"x²ln({k}x)/2 + C",
        ]
        explanation = (
            f"Elegimos u = ln({k}x) y dv = dx; entonces du = dx/x y v = x.\n"
            f"∫ln({k}x) dx = x·ln({k}x) − ∫x·(1/x) dx = x·ln({k}x) − x + C."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=dist,
            explanation=explanation,
            topic="Integración por partes",
            kind="multiple",
        )

    def _int_definite_parts(self) -> _RawQuestion:
        rng = self.rng
        k = rng.randint(1, 5)
        coeff = "" if k == 1 else f"{k}"
        prompt = f"Resuelve la integral definida:\n∫₀¹ {coeff}x·eˣ dx = ?"
        correct = str(k)
        dist = [f"{k}e", f"{k}(e − 1)", str(2 * k), "0"]
        explanation = (
            "Por partes, ∫x·eˣ dx = eˣ(x − 1) + C.\n"
            "Evaluamos: [e¹(1 − 1)] − [e⁰(0 − 1)] = 1.\n"
            f"Al multiplicar por {k}, el resultado es {k}."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=dist,
            explanation=explanation,
            topic="Integral definida por partes",
            kind="multiple",
            answer_value=Fraction(k),
        )

    def _int_improper(self) -> _RawQuestion:
        rng = self.rng
        k = rng.randint(1, 5)
        p = rng.choice([2, 3])
        value = Fraction(k, p - 1)
        coeff = "" if k == 1 else f"{k}"
        prompt = f"Evalúa la integral impropia:\n∫₁^∞ ({coeff}/x{superscript(str(p))}) dx = ?"
        correct = _num_str(value)
        dist = _num_options(value, spread=2) + ["∞", "0", _num_str(k)]
        explanation = (
            f"∫₁^b {coeff}x⁻{p} dx = [{coeff}·x⁻{p-1}/(−{p-1})]₁^b = "
            f"{_num_str(Fraction(k, p-1))}(1 − b⁻{p-1}).\n"
            f"Cuando b → ∞, b⁻{p-1} → 0; por eso el valor límite es {_num_str(value)}."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=dist[:3],
            explanation=explanation,
            topic="Integral impropia",
            kind="multiple",
            answer_value=value,
        )

    # -- Gráficas ------------------------------------------------------------
    def _graph_linear(self) -> _RawQuestion:
        rng = self.rng
        m = rng.randint(1, 3)
        b = rng.randint(1, 3)
        x1 = rng.randint(1, 4)
        value = Fraction(m * x1**2, 2) + b * x1
        expr = _poly({1: m, 0: b})
        prompt = (
            f"Observa la gráfica de f(x) = {expr}.\n"
            f"¿Cuál es el área de la región sombreada entre x = 0 y x = {x1}?"
        )
        plot = PlotSpec(
            f=lambda x, m=m, b=b: m * x + b,
            a=0,
            b=x1,
            label_f=f"f(x) = {expr}",
            title="Área bajo una recta",
            x_max=x1 * 1.18,
        )
        dist = _num_options(value, unit="u²", spread=3)
        dist += [f"{m * x1 + b} u²", f"{Fraction(m * x1**2, 2)} u²"]
        explanation = (
            f"El área es ∫₀^{x1} ({expr}) dx. La antiderivada es "
            f"{_poly({2: Fraction(m, 2), 1: b})}.\n"
            f"Evaluamos: {_num_str(value)} u²."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=f"{_num_str(value)} u²",
            distractors=dist[:3],
            explanation=explanation,
            topic="Área bajo la curva",
            kind="graph",
            plot=plot,
            answer_value=value,
        )

    def _graph_quadratic(self) -> _RawQuestion:
        rng = self.rng
        a = rng.randint(1, 2)
        b = rng.randint(0, 2)
        c = rng.randint(1, 3)
        x1 = rng.randint(1, 3)
        value = Fraction(a * x1**3, 3) + Fraction(b * x1**2, 2) + c * x1
        expr = _poly({2: a, 1: b, 0: c})
        prompt = (
            f"La gráfica muestra f(x) = {expr}.\n"
            f"Calcula el área sombreada entre x = 0 y x = {x1}."
        )
        plot = PlotSpec(
            f=lambda x, a=a, b=b, c=c: a * x * x + b * x + c,
            a=0,
            b=x1,
            label_f=f"f(x) = {expr}",
            title="Área bajo una parábola",
            x_max=x1 * 1.16,
        )
        dist = _num_options(value, unit="u²", spread=2)
        dist += [
            f"{a * x1**2 + b * x1 + c} u²",
            f"{Fraction(a * x1**3, 3)} u²",
        ]
        explanation = (
            f"Integramos f(x): ∫({expr})dx = {_poly({3: Fraction(a, 3), 2: Fraction(b, 2), 1: c})} + C.\n"
            f"Al evaluar de 0 a {x1} obtenemos {_num_str(value)} u²."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=f"{_num_str(value)} u²",
            distractors=dist[:3],
            explanation=explanation,
            topic="Área bajo la curva",
            kind="graph",
            plot=plot,
            answer_value=value,
        )

    def _graph_between_basic(self) -> _RawQuestion:
        rng = self.rng
        k = rng.randint(2, 4)
        value = Fraction(k**3, 6)
        prompt = (
            f"Observa las curvas f(x) = x² y g(x) = {k}x.\n"
            "¿Cuál es el área de la región sombreada entre ambas curvas?"
        )
        plot = PlotSpec(
            f=lambda x: x * x,
            g=lambda x, k=k: k * x,
            a=0,
            b=k,
            label_f="f(x) = x²",
            label_g=f"g(x) = {k}x",
            fill_under=False,
            title="Área entre dos curvas",
            x_max=k * 1.2,
        )
        dist = _num_options(value, unit="u²", spread=3)
        dist += [f"{k}u²", f"{k**2/2} u²"]
        explanation = (
            f"Las curvas se cruzan en x = 0 y x = {k}. En ese intervalo, g(x) ≥ f(x).\n"
            f"Área = ∫₀^{k} ({k}x − x²) dx = [{k}x²/2 − x³/3]₀^{k} = {_num_str(value)} u²."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=f"{_num_str(value)} u²",
            distractors=dist[:3],
            explanation=explanation,
            topic="Área entre curvas",
            kind="graph",
            plot=plot,
            answer_value=value,
        )

    def _graph_between(self) -> _RawQuestion:
        rng = self.rng
        r1, r2 = rng.choice([(-1, 2), (0, 3), (-2, 1), (1, 4), (-3, 1)])
        s = r1 + r2
        k = -r1 * r2
        line = _poly({1: s, 0: k})
        value = Fraction(abs(r2 - r1) ** 3, 6)
        prompt = (
            "La región sombreada está limitada por f(x) = x² y la recta "
            f"g(x) = {line}.\n¿Cuál es su área?"
        )
        plot = PlotSpec(
            f=lambda x: x * x,
            g=lambda x, s=s, k=k: s * x + k,
            a=r1,
            b=r2,
            label_f="f(x) = x²",
            label_g=f"g(x) = {line}",
            fill_under=False,
            title="Área entre curvas",
            x_min=r1 - 0.5,
            x_max=r2 + 0.5,
        )
        dist = _num_options(value, unit="u²", spread=4)
        dist += ["9/2 u²", "6 u²", "3 u²"]
        explanation = (
            f"Las intersecciones son x = {r1} y x = {r2}. La recta queda por encima "
            "de la parábola en ese intervalo.\n"
            f"Área = ∫({r1})^{r2} [({line}) − x²] dx = {_num_str(value)} u²."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=f"{_num_str(value)} u²",
            distractors=dist[:3],
            explanation=explanation,
            topic="Área entre curvas",
            kind="graph",
            plot=plot,
            answer_value=value,
        )

    def _graph_between_advanced(self) -> _RawQuestion:
        rng = self.rng
        r1, r2 = rng.choice([(-2, 3), (-1, 4), (-3, 2), (0, 5), (1, 5)])
        # f(x)=x², g(x) = (r1+r2)x - r1*r2  (recta que pasa por las raíces)
        s = r1 + r2
        k = -(r1 * r2)
        line = _poly({1: s, 0: k})
        value = Fraction(abs(r2 - r1) ** 3, 6)
        prompt = (
            "Calcula el área de la región encerrada por y = x² y la recta "
            f"y = {line}."
        )
        plot = PlotSpec(
            f=lambda x: x * x,
            g=lambda x, s=s, k=k: s * x + k,
            a=r1,
            b=r2,
            label_f="f(x) = x²",
            label_g=f"g(x) = {line}",
            fill_under=False,
            title="Región entre curva y recta",
            x_min=r1 - 0.6,
            x_max=r2 + 0.6,
        )
        dist = _num_options(value, unit="u²", spread=3)
        dist += ["9/2 u²", "6 u²", "15/2 u²", "3 u²"]
        explanation = (
            f"Primero igualamos x² = {line}. Las intersecciones son x = {r1} y x = {r2}.\n"
            "El área se obtiene integrando (recta − parábola) entre esos valores; "
            f"el resultado es {_num_str(value)} u²."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=f"{_num_str(value)} u²",
            distractors=dist[:3],
            explanation=explanation,
            topic="Área entre curvas",
            kind="graph",
            plot=plot,
            answer_value=value,
        )

    # -- Razonamiento --------------------------------------------------------
    def _reason_concept(self) -> _RawQuestion:
        prompt = "¿Qué representa geométricamente una integral definida ∫ₐᵇ f(x) dx cuando f(x) ≥ 0?"
        correct = "El área bajo la curva entre x = a y x = b"
        dist = [
            "La pendiente de la recta tangente en x = a",
            "El valor máximo de f(x) en el intervalo",
            "La longitud de la curva entre a y b",
            "El promedio de los valores de x",
        ]
        explanation = (
            "La integral definida acumula infinitos rectángulos de altura f(x) y ancho dx.\n"
            "Cuando f(x) ≥ 0, esa acumulación coincide con el área bajo la curva en [a, b]."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=dist,
            explanation=explanation,
            topic="Interpretación de la integral",
            kind="reasoning",
        )

    def _reason_ftc_simple(self) -> _RawQuestion:
        prompt = "Si F'(x) = f(x), ¿cuál es el valor de ∫ f(x) dx?"
        correct = "F(x) + C"
        dist = ["f'(x) + C", "F(x) − C", "F(b) − F(a)", "f(x) + C"]
        explanation = (
            "Integrar es la operación inversa de derivar. Todas las antiderivadas "
            "de f difieren en una constante, por eso se escribe F(x) + C."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=dist,
            explanation=explanation,
            topic="Teorema fundamental del cálculo",
            kind="reasoning",
        )

    def _reason_integral_value(self) -> _RawQuestion:
        rng = self.rng
        k = rng.randint(2, 6)
        b = rng.randint(2, 4)
        value = k * b
        prompt = (
            f"Si f(x) = {k} y F(x) = ∫₀ˣ f(t) dt, ¿cuánto vale F({b})?"
        )
        dist = _num_options(Fraction(value), spread=3)
        dist += [str(k), str(b), str(value + k)]
        explanation = (
            f"F({b}) = ∫₀^{b} {k} dt = [{k}t]₀^{b} = {k}·{b} = {value}.\n"
            "La función de acumulación suma el área de un rectángulo de altura k y base b."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=str(value),
            distractors=dist[:3],
            explanation=explanation,
            topic="Integral definida",
            kind="reasoning",
            answer_value=Fraction(value),
        )

    def _reason_average(self) -> _RawQuestion:
        rng = self.rng
        a = rng.randint(1, 3)
        b = rng.randint(a + 1, a + 3)
        m = rng.randint(1, 4)
        c = rng.randint(-2, 3)
        expr = _poly({1: m, 0: c})
        integral = Fraction(m * (b**2 - a**2), 2) + c * (b - a)
        value = integral / (b - a)
        prompt = (
            f"Si f(x) = {expr}, ¿cuál es su valor promedio en el intervalo [{a}, {b}]?"
        )
        dist = _num_options(value, spread=2)
        dist += [_num_str(integral), _num_str(value * (b - a)), _num_str(value + 1)]
        explanation = (
            f"El valor promedio es (1/(b−a))·∫ₐᵇ f(x) dx.\n"
            f"La integral vale {_num_str(integral)} y el intervalo mide {b - a}; "
            f"por tanto, el promedio es {_num_str(value)}."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=_num_str(value),
            distractors=dist[:3],
            explanation=explanation,
            topic="Valor promedio",
            kind="reasoning",
            answer_value=value,
        )

    def _reason_accumulation(self) -> _RawQuestion:
        rng = self.rng
        c = rng.randint(1, 4)
        k = rng.randint(2, 4)
        value = Fraction(k**3, 3) + c * k
        prompt = (
            f"Sea F(x) = ∫₀ˣ (t² + {c}) dt. ¿Cuánto vale F({k})?"
        )
        dist = _num_options(value, spread=3)
        dist += [_num_str(Fraction(k**3, 3)), _num_str(k**2 + c), _num_str(value + c)]
        explanation = (
            f"F(x) = [t³/3 + {c}t]₀ˣ = x³/3 + {c}x.\n"
            f"Al sustituir x = {k}: {k}³/3 + {c}·{k} = {_num_str(value)}."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=_num_str(value),
            distractors=dist[:3],
            explanation=explanation,
            topic="Función de acumulación",
            kind="reasoning",
            answer_value=value,
        )

    def _reason_ftc(self) -> _RawQuestion:
        rng = self.rng
        c = rng.randint(1, 5)
        prompt = (
            f"Si F(x) = ∫₀ˣ (t³ + {c}) dt, ¿cuál es F'(x)?"
        )
        correct = f"x³ + {c}"
        dist = ["3x²", f"x³", f"x⁴/4 + {c}x", f"3x² + {c}"]
        explanation = (
            "Por el teorema fundamental del cálculo, la derivada de una integral "
            "con límite superior variable es el integrando evaluado en x.\n"
            f"Por eso F'(x) = x³ + {c}."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=dist,
            explanation=explanation,
            topic="Teorema fundamental del cálculo",
            kind="reasoning",
        )

    def _reason_riemann(self) -> _RawQuestion:
        rng = self.rng
        c = rng.randint(1, 4)
        # f(x)=x²+c en [0,4], 4 rectángulos por la izquierda.
        heights = [i**2 + c for i in range(4)]
        value = sum(heights)
        prompt = (
            f"Se aproxima ∫₀⁴ (x² + {c}) dx con 4 rectángulos y puntos izquierdos. "
            "¿Qué suma se obtiene?"
        )
        dist = [str(value + 16), str(sum((i + 1) ** 2 + c for i in range(4))), str(value - 4), str(value + 4)]
        explanation = (
            "Los anchos son Δx = (4−0)/4 = 1. Los puntos izquierdos son 0, 1, 2 y 3.\n"
            f"Suma = f(0)+f(1)+f(2)+f(3) = {heights[0]}+{heights[1]}+{heights[2]}+{heights[3]} = {value}."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=str(value),
            distractors=dist,
            explanation=explanation,
            topic="Sumas de Riemann",
            kind="reasoning",
            answer_value=Fraction(value),
        )

    def _reason_improper(self) -> _RawQuestion:
        prompt = "¿Cuál de estas integrales impropias converge a un valor finito?"
        correct = "∫₁^∞ 1/x² dx"
        dist = ["∫₁^∞ 1/x dx", "∫₁^∞ x dx", "∫₀¹ 1/x dx", "∫₁^∞ eˣ dx"]
        explanation = (
            "∫₁^∞ 1/x² dx = 1, porque la primitiva −1/x tiende a 0 en el infinito.\n"
            "En cambio, ∫1/x dx = ln|x| diverge, y las otras opciones crecen sin límite "
            "o tienen una asíntota no integrable."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=dist,
            explanation=explanation,
            topic="Integrales impropias",
            kind="reasoning",
        )

    # -- Ejercicios del Taller CUN (Sumas de Riemann e integrales directas) --
    # Se adaptan 16 de los 24 ejercicios del taller incluido en la carpeta
    # "calculo integral": suficiente para superar el 30 % solicitado.

    def _taller_riemann_right(self) -> _RawQuestion:
        rng = self.rng
        c = rng.randint(1, 3)
        points = [Fraction(1, 2), Fraction(1), Fraction(3, 2), Fraction(2)]
        heights = [p * p + c for p in points]
        value = sum(heights, Fraction(0)) * Fraction(1, 2)
        prompt = (
            f"Del taller: aproxima ∫₀² (x² + {c}) dx con 4 rectángulos y puntos derechos. "
            "¿Qué suma se obtiene?"
        )
        explanation = (
            "Δx = (2−0)/4 = 1/2. Los puntos derechos son 1/2, 1, 3/2 y 2.\n"
            "Alturas: " + ", ".join(_num_str(h) for h in heights) + ".\n"
            f"Suma = ({_num_str(sum(heights, Fraction(0)))})·1/2 = {_num_str(value)}."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=_num_str(value),
            distractors=_num_options(value, spread=2),
            explanation=explanation,
            topic="Taller CUN · Sumas de Riemann",
            kind="reasoning",
            answer_value=value,
        )

    def _taller_riemann_midpoint(self) -> _RawQuestion:
        points = [Fraction(1, 4), Fraction(3, 4), Fraction(5, 4), Fraction(7, 4)]
        heights = [4 - p * p for p in points]
        value = sum(heights, Fraction(0)) * Fraction(1, 2)
        prompt = (
            "Del taller: usa 4 rectángulos con puntos medios para aproximar "
            "∫₀² (4 − x²) dx. ¿Cuál es la suma?"
        )
        explanation = (
            "Δx = 1/2 y los puntos medios son 1/4, 3/4, 5/4 y 7/4.\n"
            "f(1/4)=63/16, f(3/4)=55/16, f(5/4)=39/16, f(7/4)=15/16.\n"
            f"Suma = (43/4)·1/2 = {_num_str(value)}."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=_num_str(value),
            distractors=_num_options(value),
            explanation=explanation,
            topic="Taller CUN · Sumas de Riemann",
            kind="reasoning",
            answer_value=value,
        )

    def _taller_riemann_limit(self) -> _RawQuestion:
        rng = self.rng
        c = rng.randint(1, 4)
        value = Fraction(18) + Fraction(9 * c, 2)
        prompt = (
            f"Del taller: al hacer n→∞, ¿a qué converge la suma de Riemann derecha "
            f"para ∫₀³ (2x² + {c}x) dx?"
        )
        explanation = (
            "El límite de la suma de Riemann es la integral exacta.\n"
            f"∫₀³ (2x² + {c}x) dx = [2x³/3 + ({c}/2)x²]₀³ = 18 + {_num_str(Fraction(9 * c, 2))} = {_num_str(value)}."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=_num_str(value),
            distractors=_num_options(value),
            explanation=explanation,
            topic="Taller CUN · Límite de Riemann",
            kind="reasoning",
            answer_value=value,
        )

    def _taller_graph_riemann(self) -> _RawQuestion:
        rng = self.rng
        k = rng.randint(1, 3)
        points = [Fraction(n, 2) for n in range(1, 7)]
        heights = [p * p + k for p in points]
        value = sum(heights, Fraction(0)) * Fraction(1, 2)
        prompt = (
            f"Del taller: la gráfica muestra g(x) = x² + {k} en [0, 3]. "
            "¿Qué área aproximan 6 rectángulos por la derecha?"
        )
        explanation = (
            "Δx = 3/6 = 1/2. Los puntos derechos son 1/2, 1, 3/2, 2, 5/2 y 3.\n"
            f"Suma de alturas = {_num_str(sum(heights, Fraction(0)))}, por lo que el área aproximada es {_num_str(value)}.\n"
            f"La integral exacta es 9 + 3{k} = {9 + 3 * k}; la suma derecha la sobreestima."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=_num_str(value),
            distractors=_num_options(value),
            explanation=explanation,
            topic="Taller CUN · Áreas y Riemann",
            kind="graph",
            plot=PlotSpec(
                f=lambda x: x * x + k,
                a=0.0,
                b=3.0,
                label_f=f"x² + {k}",
                fill_under=True,
                title="Suma derecha en [0, 3]",
            ),
            answer_value=value,
        )

    def _taller_initial_value(self) -> _RawQuestion:
        rng = self.rng
        b = rng.randint(2, 5)
        c = rng.randint(1, 5)
        correct = _poly({3: 2, 2: -2, 1: b, 0: c})
        prompt = (
            f"Del taller: F'(x) = 6x² − 4x + {b} y F(1) = {b + c}. ¿Cuál es F(x)?"
        )
        dist = [
            _poly({3: 2, 2: -2, 1: b, 0: c + 1}),
            _poly({3: 2, 2: -2, 1: b, 0: c}) + " + C",
            _poly({3: 2, 2: -2, 1: b + 1, 0: c}),
        ]
        explanation = (
            f"Integramos: F(x) = 2x³ − 2x² + {b}x + C.\n"
            f"F(1) = {b} + C = {b + c} ⇒ C = {c}.\n"
            f"Por tanto F(x) = {correct}."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=dist,
            explanation=explanation,
            topic="Taller CUN · Antiderivadas particulares",
            kind="reasoning",
        )

    def _taller_motion(self) -> _RawQuestion:
        rng = self.rng
        v0 = rng.randint(1, 5)
        s0 = rng.randint(2, 5)
        value = 12 + v0
        prompt = (
            f"Del taller: una partícula tiene a(t) = 12t − 6, v(0) = {v0} y s(0) = {s0}. "
            "¿Cuál es v(2)?"
        )
        explanation = (
            f"Integramos la aceleración: v(t) = 6t² − 6t + {v0}.\n"
            f"v(2) = 24 − 12 + {v0} = {value} (s(0) no afecta a la velocidad)."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=str(value),
            distractors=_num_options(Fraction(value), spread=6),
            explanation=explanation,
            topic="Taller CUN · Movimiento",
            kind="reasoning",
            answer_value=Fraction(value),
        )

    def _taller_basic_poly_indef(self) -> _RawQuestion:
        rng = self.rng
        a = rng.randint(2, 5)
        b = rng.randint(2, 6)
        correct = _poly({4: Fraction(a, 4), 3: Fraction(-b, 3), 2: 2, 1: -7}) + " + C"
        prompt = f"Del taller: calcula ∫ ({a}x³ − {b}x² + 4x − 7) dx."
        distractors = [
            _poly({4: a, 3: -b, 2: 4, 1: -7}) + " + C",
            _poly({4: Fraction(a, 4), 3: Fraction(-b, 2), 2: 2, 1: -7}) + " + C",
            _poly({4: Fraction(a, 4), 3: Fraction(-b, 3), 2: 4, 1: -7}) + " + C",
        ]
        explanation = (
            "Aplicamos la regla de la potencia término a término: x³→x⁴/4, "
            "x²→x³/3 y x→x²/2.\n"
            f"El resultado es {correct}."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=distractors,
            explanation=explanation,
            topic="Taller CUN · Integrales directas",
            kind="multiple",
        )

    def _taller_rational_powers(self) -> _RawQuestion:
        correct = "(2/5)t^(5/2) − 3t^(2/3) + 6t + C"
        prompt = "Del taller: calcula ∫ (t^(3/2) − 2t^(−1/3) + 6) dt."
        distractors = [
            "(3/5)t^(5/2) − 3t^(2/3) + 6t + C",
            "(2/5)t^(3/2) − 2t^(2/3) + 6t + C",
            "(2/5)t^(5/2) + 3t^(2/3) + 6t + C",
        ]
        explanation = (
            "Sumamos 1 a cada exponente y dividimos por el nuevo exponente.\n"
            "t^(3/2)→(2/5)t^(5/2); −2t^(−1/3)→−3t^(2/3); 6→6t."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=distractors,
            explanation=explanation,
            topic="Taller CUN · Potencias racionales",
            kind="multiple",
        )

    def _taller_algebra_product(self) -> _RawQuestion:
        correct = _poly({4: Fraction(3, 4), 3: Fraction(10, 3), 2: -4}) + " + C"
        prompt = "Del taller: desarrolla e integra ∫ (3x − 2)(x² + 4x) dx."
        distractors = [
            _poly({4: Fraction(3, 4), 3: Fraction(10, 3), 2: -8}) + " + C",
            _poly({4: 3, 3: 10, 2: -4}) + " + C",
            _poly({4: Fraction(3, 4), 3: 4, 2: -4}) + " + C",
        ]
        explanation = (
            "(3x − 2)(x² + 4x) = 3x³ + 12x² − 2x² − 8x = 3x³ + 10x² − 8x.\n"
            f"Integrando término a término: {correct}."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=distractors,
            explanation=explanation,
            topic="Taller CUN · Simplificación algebraica",
            kind="multiple",
        )

    def _taller_algebra_sqrt(self) -> _RawQuestion:
        correct = "(2/7)x^(7/2) − (6/5)x^(5/2) + (10/3)x^(3/2) + C"
        prompt = "Del taller: calcula ∫ √x (x² − 3x + 5) dx."
        distractors = [
            "(2/7)x^(7/2) − (6/5)x^(5/2) + (10/3)x^(1/2) + C",
            "(2/5)x^(7/2) − (6/5)x^(5/2) + (10/3)x^(3/2) + C",
            "(2/7)x^(7/2) − (6/5)x^(3/2) + (10/3)x^(3/2) + C",
        ]
        explanation = (
            "√x·x² = x^(5/2), √x·(−3x) = −3x^(3/2) y √x·5 = 5x^(1/2).\n"
            "Tras integrar: (2/7)x^(7/2) − (6/5)x^(5/2) + (10/3)x^(3/2) + C."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=distractors,
            explanation=explanation,
            topic="Taller CUN · Simplificación algebraica",
            kind="multiple",
        )

    def _taller_cancel(self) -> _RawQuestion:
        rng = self.rng
        k = rng.randint(2, 5)
        correct = _poly({2: Fraction(1, 2), 1: k}) + " + C"
        prompt = f"Del taller: simplifica y calcula ∫ (x² − {k}²)/(x − {k}) dx (x ≠ {k})."
        distractors = [
            _poly({2: Fraction(1, 2), 1: -k}) + " + C",
            f"ln|x − {k}| + C",
            _poly({1: 1, 0: k}) + " + C",
        ]
        explanation = (
            f"x² − {k}² = (x − {k})(x + {k}), así que el integrando es x + {k}.\n"
            f"Su primitiva es {correct}."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=distractors,
            explanation=explanation,
            topic="Taller CUN · Simplificación algebraica",
            kind="multiple",
        )

    def _taller_trig_mix(self) -> _RawQuestion:
        rng = self.rng
        a = rng.randint(2, 5)
        b = rng.randint(2, 5)
        correct = f"{a}sin x + {b}cos x + 2tan x + C"
        prompt = f"Del taller: calcula ∫ ({a}cos x − {b}sin x + 2sec²x) dx."
        distractors = [
            f"{a}sin x − {b}cos x + 2tan x + C",
            f"−{a}sin x + {b}cos x + 2tan x + C",
            f"{a}sin x + {b}cos x + 2cot x + C",
        ]
        explanation = (
            f"∫{a}cos x dx = {a}sin x; ∫−{b}sin x dx = +{b}cos x; ∫2sec²x dx = 2tan x.\n"
            f"Resultado: {correct}."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=distractors,
            explanation=explanation,
            topic="Taller CUN · Funciones trigonométricas",
            kind="multiple",
        )

    def _taller_trig_identity(self) -> _RawQuestion:
        prompt = "Del taller: calcula ∫ (1 − sin²x)/cos x dx (cos x ≠ 0)."
        correct = "sin x + C"
        distractors = ["cos x + C", "tan x + C", "−sin x + C"]
        explanation = (
            "1 − sin²x = cos²x, luego (1 − sin²x)/cos x = cos x.\n"
            "∫cos x dx = sin x + C."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=distractors,
            explanation=explanation,
            topic="Taller CUN · Identidades trigonométricas",
            kind="multiple",
        )

    def _taller_exp_log(self) -> _RawQuestion:
        rng = self.rng
        a = rng.randint(2, 5)
        b = rng.randint(2, 6)
        correct = f"{a}eˣ − {b}ln|x| + x³ + C"
        prompt = f"Del taller: calcula ∫ ({a}eˣ − {b}/x + 3x²) dx."
        distractors = [
            f"{a}eˣ + {b}ln|x| + x³ + C",
            f"{a}eˣ − {b}ln|x| + x² + C",
            f"{a}e^(−x) − {b}ln|x| + x³ + C",
        ]
        explanation = (
            f"∫{a}eˣ dx = {a}eˣ; ∫−{b}/x dx = −{b}ln|x|; ∫3x² dx = x³.\n"
            f"Resultado: {correct}."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=distractors,
            explanation=explanation,
            topic="Taller CUN · Exponenciales y logaritmos",
            kind="multiple",
        )

    def _taller_rational_log(self) -> _RawQuestion:
        rng = self.rng
        a = rng.randint(2, 4)
        b = rng.randint(1, 4)
        c = rng.randint(2, 5)
        correct = _poly({3: Fraction(a, 3), 1: -b}) + f" + {c}ln|x| + C"
        prompt = f"Del taller: calcula ∫ ({a}x³ − {b}x + {c})/x dx (x ≠ 0)."
        distractors = [
            _poly({3: Fraction(a, 3), 1: -b}) + f" − {c}ln|x| + C",
            _poly({3: a, 1: -b}) + f" + {c}ln|x| + C",
            _poly({3: Fraction(a, 3), 2: -b}) + f" + {c}ln|x| + C",
        ]
        explanation = (
            f"Dividimos cada término por x: {a}x² − {b} + {c}/x.\n"
            f"Integramos: {correct}."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=distractors,
            explanation=explanation,
            topic="Taller CUN · Integrales racionales",
            kind="multiple",
        )

    def _taller_matlab_constant(self) -> _RawQuestion:
        correct = "(4/3)x³ − 3x + 4√x + 8/3"
        prompt = (
            "Del taller (comprobación simbólica): para x > 0, F'(x) = "
            "(4x³ − 3x + 2√x)/x y F(1) = 5. ¿Cuál es F(x)?"
        )
        distractors = [
            "(4/3)x³ − 3x + 4√x + 5/3",
            "(4/3)x³ − 3x + 4√x − 8/3",
            "(4/3)x³ − 3x + 2√x + 8/3",
        ]
        explanation = (
            "Simplificamos: (4x³ − 3x + 2√x)/x = 4x² − 3 + 2x^(−1/2).\n"
            "Integramos: F(x) = (4/3)x³ − 3x + 4√x + C.\n"
            "F(1) = 4/3 − 3 + 4 + C = 7/3 + C = 5 ⇒ C = 8/3."
        )
        return _RawQuestion(
            prompt=prompt,
            correct=correct,
            distractors=distractors,
            explanation=explanation,
            topic="Taller CUN · Comprobación simbólica",
            kind="reasoning",
        )
