import pytest
from zipfile import ZipFile
from io import BytesIO

from backend.services.analyzer import LLMResponseError
from backend.services.corrector import LLMTextCorrector
from backend.services.exporter import build_docx, build_pdf
from backend.services.llm_client import LLMProvider


class StubProvider(LLMProvider):
    def __init__(self, responses: list[str]):
        self.responses = responses
        self.calls = 0

    async def complete(self, system_prompt: str, user_prompt: str) -> str:
        response = self.responses[self.calls]
        self.calls += 1
        return response


@pytest.mark.asyncio
async def test_corrector_returns_complete_corrected_text() -> None:
    provider = StubProvider(
        ['{"corrected_text":"He went to school yesterday."}']
    )

    result = await LLMTextCorrector(provider).correct(
        "He go to school yesterday.",
        "en",
    )

    assert result == "He went to school yesterday."
    assert provider.calls == 1


@pytest.mark.asyncio
async def test_corrector_retries_invalid_schema_once() -> None:
    provider = StubProvider(
        ['{"text":"wrong schema"}', '{"corrected_text":"متن صحیح است."}']
    )

    result = await LLMTextCorrector(provider).correct("متن خطادار", "fa")

    assert result == "متن صحیح است."
    assert provider.calls == 2


@pytest.mark.asyncio
async def test_corrector_rejects_second_invalid_response() -> None:
    provider = StubProvider(["not json", '{"extra":"value"}'])

    with pytest.raises(LLMResponseError):
        await LLMTextCorrector(provider).correct("bad text", "en")


def test_build_docx_returns_real_zip_package() -> None:
    content = build_docx("این متن تصحیح‌شده است.")

    assert content.startswith(b"PK")
    assert b"[Content_Types].xml" in content


def test_docx_applies_rtl_only_to_persian_text() -> None:
    persian = build_docx("این یک متن فارسی است.")
    english = build_docx("This is an English document.")

    with ZipFile(BytesIO(persian)) as archive:
        persian_xml = archive.read("word/document.xml")
    with ZipFile(BytesIO(english)) as archive:
        english_xml = archive.read("word/document.xml")

    assert b"<w:bidi" in persian_xml
    assert b"<w:jc w:val=\"right\"" in persian_xml
    assert b"<w:bidi" not in english_xml


def test_build_pdf_returns_real_pdf_with_mixed_text() -> None:
    content = build_pdf("این متن has mixed English words داخل جمله فارسی است.")

    assert content.startswith(b"%PDF-")
    assert len(content) > 1000
