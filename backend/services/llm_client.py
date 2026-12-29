from __future__ import annotations

import hashlib
import ipaddress
import logging
import socket
import time
from abc import ABC, abstractmethod
from threading import Lock
from typing import Any

import httpx
from urllib.parse import urlsplit


logger = logging.getLogger(__name__)


class LLMProvider(ABC):
    @abstractmethod
    async def complete(self, system_prompt: str, user_prompt: str) -> str:
        raise NotImplementedError


class LLMRateLimitError(Exception):
    def __init__(self, retry_after: int):
        self.retry_after = retry_after
        super().__init__("LLM request limit exceeded")


class LLMProviderError(Exception):
    pass


def validate_llm_base_url(base_url: str) -> str:
    parsed = urlsplit(base_url.strip())
    if parsed.scheme.lower() != "https":
        raise ValueError("LLM base URL must use HTTPS")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("LLM base URL must not contain credentials, query, or fragment")
    if not parsed.hostname:
        raise ValueError("LLM base URL must include a hostname")

    try:
        addresses = socket.getaddrinfo(
            parsed.hostname,
            parsed.port or 443,
            type=socket.SOCK_STREAM,
        )
    except (socket.gaierror, OSError) as exc:
        raise ValueError("LLM base URL hostname could not be resolved") from exc

    for family, _, _, _, address in addresses:
        if family not in (socket.AF_INET, socket.AF_INET6):
            continue
        ip = ipaddress.ip_address(address[0])
        if not ip.is_global:
            raise ValueError("LLM base URL must not resolve to a private or local address")

    if not addresses:
        raise ValueError("LLM base URL hostname could not be resolved")
    return parsed.geturl().rstrip("/")


class TokenBucket:
    def __init__(self, capacity: int = 30, refill_seconds: int = 3600):
        self._capacity = capacity
        self._refill_seconds = refill_seconds
        self._tokens: dict[str, float] = {}
        self._updated_at: dict[str, float] = {}
        self._lock = Lock()

    def consume(self, key: str) -> int | None:
        now = time.monotonic()
        with self._lock:
            tokens = self._tokens.get(key, float(self._capacity))
            updated_at = self._updated_at.get(key, now)
            elapsed = max(0.0, now - updated_at)
            refill = elapsed * self._capacity / self._refill_seconds
            tokens = min(float(self._capacity), tokens + refill)
            if tokens < 1:
                retry_after = max(1, int(((1 - tokens) * self._refill_seconds / self._capacity) + 0.999))
                self._tokens[key] = tokens
                self._updated_at[key] = now
                return retry_after
            self._tokens[key] = tokens - 1
            self._updated_at[key] = now
            return None


class OpenAICompatibleProvider(LLMProvider):
    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str,
        limiter: TokenBucket | None = None,
        timeout: float = 60.0,
    ):
        self._api_key = api_key
        try:
            self._base_url = validate_llm_base_url(base_url)
        except ValueError as exc:
            raise LLMProviderError("The language model base URL is invalid") from exc
        self._model = model
        self._limiter = limiter or TokenBucket()
        self._timeout = timeout
        self._rate_key = hashlib.sha256(api_key.encode("utf-8")).hexdigest()

    async def complete(self, system_prompt: str, user_prompt: str) -> str:
        if not self._api_key:
            raise LLMProviderError("No language model API key is configured")
        retry_after = self._limiter.consume(self._rate_key)
        if retry_after is not None:
            raise LLMRateLimitError(retry_after)

        payload: dict[str, Any] = {
            "model": self._model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            async with httpx.AsyncClient(
                base_url=self._base_url,
                timeout=self._timeout,
                follow_redirects=False,
                headers={"Authorization": f"Bearer {self._api_key}"},
            ) as client:
                response = await client.post("chat/completions", json=payload)
                response.raise_for_status()
                data = response.json()
                content = data["choices"][0]["message"]["content"]
                if not isinstance(content, str):
                    raise TypeError("message content is not a string")
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
            status_code = getattr(getattr(exc, "response", None), "status_code", None)
            logger.warning(
                "LLM request failed status=%s system_prompt_length=%d user_prompt_length=%d",
                status_code,
                len(system_prompt),
                len(user_prompt),
            )
            raise LLMProviderError("The language model request failed") from exc

        logger.info(
            "LLM request completed status=%s response_length=%d",
            response.status_code,
            len(content),
        )
        return content

