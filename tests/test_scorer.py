from backend.schemas.models import ErrorItem
from backend.services.scorer import ErrorScoreCalculator


def error(error_type: str) -> ErrorItem:
    return ErrorItem(
        original="wrong",
        suggestion="right",
        error_type=error_type,
        explanation="reason",
    )


def test_perfect_text_scores_100() -> None:
    scores = ErrorScoreCalculator().calculate([])

    assert scores.model_dump() == {
        "grammar_score": 100,
        "vocabulary_score": 100,
        "structure_score": 100,
        "coherence_score": 100,
        "overall_score": 100,
    }


def test_errors_use_required_penalties_and_weights() -> None:
    errors = [
        error("grammar"),
        error("grammar"),
        error("vocabulary"),
        error("structure"),
        error("coherence"),
    ]

    scores = ErrorScoreCalculator().calculate(errors)

    assert scores.grammar_score == 90
    assert scores.vocabulary_score == 97
    assert scores.structure_score == 96
    assert scores.coherence_score == 97
    assert scores.overall_score == 95


def test_scores_are_clamped_to_zero() -> None:
    errors = [error("grammar") for _ in range(30)]

    scores = ErrorScoreCalculator().calculate(errors)

    assert scores.grammar_score == 0
    assert scores.overall_score == 70


def test_spelling_does_not_affect_a_named_component_score() -> None:
    scores = ErrorScoreCalculator().calculate([error("spelling")])

    assert scores.overall_score == 100

