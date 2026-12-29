from __future__ import annotations

from collections import defaultdict
from typing import Protocol

from backend.schemas.models import ErrorItem, Mode, Scores


class FeedbackFormatter(Protocol):
    def format(
        self,
        errors: list[ErrorItem],
        scores: Scores,
        mode: Mode,
        native_language: str,
    ) -> str: ...


class WritingFeedbackFormatter:
    LABELS = {
        "fa": {
            "grammar": "دستور زبان",
            "spelling": "املا",
            "vocabulary": "واژگان",
            "structure": "ساختار",
            "coherence": "انسجام",
            "score": "امتیاز",
            "next": "گام‌های بعدی",
            "opening": "آفرین! متن شما بررسی شد و برای بهترشدن چند پیشنهاد مشخص آماده است.",
            "no_errors": "خطای مشخصی پیدا نشد. برای حفظ این کیفیت، همچنان با دقت بنویسید و بازخوانی کنید.",
            "recommend": "هر بخش را اصلاح کنید، متن را دوباره بخوانید و سپس یک پاسخ جدید تحلیل کنید.",
        },
        "en": {
            "grammar": "Grammar",
            "spelling": "Spelling",
            "vocabulary": "Vocabulary",
            "structure": "Structure",
            "coherence": "Coherence",
            "score": "Score",
            "next": "Next steps",
            "opening": "Well done! Your text has been reviewed and each improvement is clearly identified.",
            "no_errors": "No clear errors were found. Keep reviewing your work carefully to maintain this quality.",
            "recommend": "Revise each section, read the text again, and submit the new version for another review.",
        },
    }

    def format(
        self,
        errors: list[ErrorItem],
        scores: Scores,
        mode: Mode,
        native_language: str,
    ) -> str:
        language = native_language if native_language in self.LABELS else "en"
        labels = self.LABELS[language]
        if mode == "teacher":
            return self._teacher_format(errors, scores, labels)
        return self._student_format(errors, scores, labels)

    def _student_format(
        self,
        errors: list[ErrorItem],
        scores: Scores,
        labels: dict[str, str],
    ) -> str:
        lines = [labels["opening"], ""]
        if not errors:
            lines.append(labels["no_errors"])
        else:
            grouped: dict[str, list[ErrorItem]] = defaultdict(list)
            for error in errors:
                grouped[error.error_type].append(error)
            for error_type, group in grouped.items():
                lines.append(f"### {labels[error_type]}")
                for index, error in enumerate(group, 1):
                    lines.append(
                        f"{index}. «{error.original}» → «{error.suggestion}» — {error.explanation}"
                    )
                lines.append("")
        lines.extend(
            [
                f"**{labels['score']}: {scores.overall_score}/100**",
                "",
                f"### {labels['next']}",
                labels["recommend"],
            ]
        )
        return "\n".join(lines).strip()

    def _teacher_format(
        self,
        errors: list[ErrorItem],
        scores: Scores,
        labels: dict[str, str],
    ) -> str:
        lines = [
            "| Metric | Score |",
            "|---|---:|",
            f"| {labels['grammar']} | {scores.grammar_score} |",
            f"| {labels['vocabulary']} | {scores.vocabulary_score} |",
            f"| {labels['structure']} | {scores.structure_score} |",
            f"| {labels['coherence']} | {scores.coherence_score} |",
            f"| Overall | {scores.overall_score} |",
            "",
        ]
        if not errors:
            lines.append(labels["no_errors"])
        else:
            for index, error in enumerate(errors, 1):
                lines.append(
                    f"{index}. [{error.error_type}] «{error.original}» → "
                    f"«{error.suggestion}»: {error.explanation}"
                )
        return "\n".join(lines)

