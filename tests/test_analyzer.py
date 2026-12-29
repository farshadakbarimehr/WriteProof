import pytest

from backend.services.analyzer import LLMAnalyzer, LLMResponseError
from backend.services.llm_client import LLMProvider


class StubProvider(LLMProvider):
    def __init__(self, responses: list[str]):
        self.responses = responses
        self.calls = 0

    async def complete(self, system_prompt: str, user_prompt: str) -> str:
        self.calls += 1
        return self.responses[self.calls - 1]


@pytest.mark.asyncio
async def test_analyzer_retries_invalid_json_once() -> None:
    valid = (
        '[{"original":"go","suggestion":"went","error_type":"grammar",'
        '"explanation":"Past tense required"}]'
    )
    provider = StubProvider(["not json", valid])

    errors = await LLMAnalyzer(provider).detect("He go.", "en", "en")

    assert len(errors) == 1
    assert provider.calls == 2


@pytest.mark.asyncio
async def test_analyzer_rejects_extra_output_keys() -> None:
    invalid = (
        '[{"original":"go","suggestion":"went","error_type":"grammar",'
        '"explanation":"Past tense required","secret":"value"}]'
    )
    provider = StubProvider([invalid, invalid])

    with pytest.raises(LLMResponseError):
        await LLMAnalyzer(provider).detect("He go.", "en", "en")

    assert provider.calls == 2
