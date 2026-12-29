from backend.schemas.models import ErrorItem, Scores
from backend.services.formatter import WritingFeedbackFormatter


def scores() -> Scores:
    return Scores(
        grammar_score=90,
        vocabulary_score=100,
        structure_score=96,
        coherence_score=100,
        overall_score=96,
    )


def error(error_type: str = "grammar") -> ErrorItem:
    return ErrorItem(
        original="go",
        suggestion="went",
        error_type=error_type,
        explanation="زمان گذشته لازم است",
    )


def test_student_persian_feedback_groups_errors_and_next_steps() -> None:
    feedback = WritingFeedbackFormatter().format(
        [error("grammar"), error("vocabulary")],
        scores(),
        "student",
        "fa",
    )

    assert "دستور زبان" in feedback
    assert "واژگان" in feedback
    assert "گام‌های بعدی" in feedback
    assert feedback.index("«go»") < feedback.index("96/100")


def test_teacher_english_feedback_includes_score_table_and_order() -> None:
    feedback = WritingFeedbackFormatter().format(
        [error("structure"), error("grammar")],
        scores(),
        "teacher",
        "en",
    )

    assert "| Grammar | 90 |" in feedback
    assert feedback.index("[structure]") < feedback.index("[grammar]")


def test_no_error_feedback_is_encouraging() -> None:
    feedback = WritingFeedbackFormatter().format([], scores(), "student", "fa")

    assert "خطای مشخصی پیدا نشد" in feedback

