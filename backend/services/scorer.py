from __future__ import annotations

from collections import Counter
from math import floor
from typing import Protocol

from backend.schemas.models import ErrorItem, Scores


class ScoreCalculator(Protocol):
    def calculate(self, errors: list[ErrorItem]) -> Scores: ...


class ErrorScoreCalculator:
    def calculate(self, errors: list[ErrorItem]) -> Scores:
        counts = Counter(error.error_type for error in errors)
        grammar = self._clamp(100 - counts["grammar"] * 5)
        vocabulary = self._clamp(100 - counts["vocabulary"] * 3)
        structure = self._clamp(100 - counts["structure"] * 4)
        coherence = self._clamp(100 - counts["coherence"] * 3)
        overall = self._clamp(
            grammar * 0.30
            + vocabulary * 0.25
            + structure * 0.25
            + coherence * 0.20
        )
        return Scores(
            grammar_score=grammar,
            vocabulary_score=vocabulary,
            structure_score=structure,
            coherence_score=coherence,
            overall_score=overall,
        )

    @staticmethod
    def _clamp(value: int | float) -> int:
        return floor(max(0, min(100, value)) + 0.5)

