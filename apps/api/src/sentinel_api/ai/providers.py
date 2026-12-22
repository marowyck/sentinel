"""One small interface per model vendor, so the rest of Sentinel does not care which is used."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Protocol

import anthropic
import httpx

from ..settings import get_settings

_MAX_OUTPUT_TOKENS = 16_000
_TIMEOUT_SECONDS = 600
# USD per million tokens (input, output), from the public price list. Unknown models show no cost.
_PRICES = {
    "claude-fable-5-2": (8.0, 40.0),
    "claude-opus-5-6": (4.0, 20.0),
    "claude-opus-5-5": (4.0, 20.0),
    "claude-sonnet-5-6": (2.0, 10.0),
    "claude-sonnet-5-5": (2.0, 10.0),
}


class ProviderError(Exception):
    """Message is safe to show to the user."""


@dataclass(slots=True)
class Reply:
    data: dict[str, Any]
    model: str
    input_tokens: int
    output_tokens: int

    @property
    def cost_usd(self) -> float | None:
        prices = _PRICES.get(self.model)
        if prices is None:
            return None
        return round((self.input_tokens * prices[0] + self.output_tokens * prices[1]) / 1e6, 6)


class Provider(Protocol):
    def review(self, system: str, prompt: str, schema: dict[str, Any]) -> Reply: ...


class AnthropicProvider:
    def __init__(self, key: str, model: str) -> None:
        self.model = model
        self.client = anthropic.Anthropic(api_key=key, timeout=_TIMEOUT_SECONDS)

    def review(self, system: str, prompt: str, schema: dict[str, Any]) -> Reply:
        try:
            with self.client.beta.messages.stream(
                model=self.model,
                max_tokens=_MAX_OUTPUT_TOKENS,
                system=system,
                messages=[{"role": "user", "content": prompt}],
                output_config={
                    "effort": "medium",
                    "format": {"type": "json_schema", "schema": schema},
                },
                # Security code can trip a safety classifier; the API then retries elsewhere.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            ) as stream:
                message = stream.get_final_message()
        except anthropic.AuthenticationError as error:
            raise ProviderError("Anthropic rejected the API key. Check it in Settings.") from error
        except anthropic.NotFoundError as error:
            raise ProviderError(f"Anthropic does not know the model {self.model}.") from error
        except anthropic.RateLimitError as error:
            raise ProviderError("Anthropic is limiting requests. Try again in a moment.") from error
        except anthropic.APIStatusError as error:
            raise ProviderError(f"Anthropic answered with error {error.status_code}.") from error
        except anthropic.APIConnectionError as error:
            raise ProviderError("Anthropic could not be reached.") from error
        if message.stop_reason != "end_turn":
            raise ProviderError(_STOPS.get(str(message.stop_reason), "The model stopped early."))
        content = "".join(block.text for block in message.content if block.type == "text")
        usage = message.usage
        return Reply(_parse(content), message.model, usage.input_tokens, usage.output_tokens)


class CompatibleProvider:
    """Any server with an OpenAI-style chat endpoint. The operator chooses the address."""

    def __init__(self, key: str, model: str) -> None:
        self.key, self.model = key, model
        self.url = get_settings().ai_compatible_base_url.rstrip("/") + "/chat/completions"

    def review(self, system: str, prompt: str, schema: dict[str, Any]) -> Reply:
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "review", "strict": True, "schema": schema},
            },
        }
        headers = {"Authorization": f"Bearer {self.key}"}
        try:
            reply = httpx.post(self.url, json=body, headers=headers, timeout=_TIMEOUT_SECONDS)
            reply.raise_for_status()
            data = reply.json()
            content = data["choices"][0]["message"]["content"]
            usage = data.get("usage") or {}
        except httpx.HTTPStatusError as error:
            code = error.response.status_code
            raise ProviderError(f"The AI provider answered with error {code}.") from error
        except httpx.HTTPError as error:
            raise ProviderError("The AI provider could not be reached.") from error
        except (KeyError, IndexError, TypeError, ValueError) as error:
            raise ProviderError("The AI provider sent an unexpected answer.") from error
        return Reply(
            _parse(content), str(data.get("model", self.model)),
            int(usage.get("prompt_tokens", 0)), int(usage.get("completion_tokens", 0)),
        )  # fmt: skip


_STOPS = {
    "refusal": "The model declined to review this code.",
    "max_tokens": "The review was cut off because it was too long.",
    "schema_enforcement_failed": "The model's answer had the wrong format. Try again.",
}
PROVIDERS: dict[str, type[AnthropicProvider] | type[CompatibleProvider]] = {
    "anthropic": AnthropicProvider,
    "openai_compatible": CompatibleProvider,
}


def available() -> list[dict[str, str]]:
    choices = [{"id": "anthropic", "name": "Anthropic", "default_model": "claude-opus-5-6"}]
    if get_settings().ai_compatible_base_url:
        choices.append(
            {"id": "openai_compatible", "name": "OpenAI-compatible server", "default_model": ""}
        )
    return choices


def create(provider: str, key: str, model: str) -> Provider:
    return PROVIDERS[provider](key, model)


def _parse(content: str | None) -> dict[str, Any]:
    try:
        data = json.loads(content or "")
    except json.JSONDecodeError as error:
        raise ProviderError("The model's answer had the wrong format. Try again.") from error
    if not isinstance(data, dict):
        raise ProviderError("The model's answer had the wrong format. Try again.")
    return data
