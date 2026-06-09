"""AI provider adapters for action decisions."""

from __future__ import annotations

from abc import ABC, abstractmethod

import httpx

from app.config import Settings, settings


class AIProvider(ABC):
    """Interface for chat/vision models that return action JSON text."""

    @abstractmethod
    async def complete_action(
        self,
        *,
        system_prompt: str,
        user_text: str,
        screenshot_base64: str | None,
    ) -> str:
        """Return the raw model text response."""


class OpenAICompatibleProvider(AIProvider):
    """OpenAI chat-completions compatible provider."""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        model: str,
        max_tokens: int = 4096,
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.max_tokens = max_tokens

    async def complete_action(
        self,
        *,
        system_prompt: str,
        user_text: str,
        screenshot_base64: str | None,
    ) -> str:
        content: list[dict] = [{"type": "text", "text": user_text}]
        if screenshot_base64:
            content.append({
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{screenshot_base64}"},
            })

        payload = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": content},
            ],
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(f"{self.base_url}/chat/completions", json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()

        return data["choices"][0]["message"]["content"]


class AnthropicProvider(AIProvider):
    """Legacy Anthropic adapter kept for compatibility."""

    def __init__(self, *, api_key: str, model: str, max_tokens: int = 4096):
        import anthropic

        self.client = anthropic.AsyncAnthropic(api_key=api_key)
        self.model = model
        self.max_tokens = max_tokens

    async def complete_action(
        self,
        *,
        system_prompt: str,
        user_text: str,
        screenshot_base64: str | None,
    ) -> str:
        content: list[dict] = [{"type": "text", "text": user_text}]
        if screenshot_base64:
            content.append({
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": "image/jpeg",
                    "data": screenshot_base64,
                },
            })

        response = await self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=system_prompt,
            messages=[{"role": "user", "content": content}],
        )
        return response.content[0].text


def create_ai_provider(config: Settings | None = None) -> AIProvider:
    """Build the configured AI provider."""
    config = config or settings
    provider = config.ai_provider.lower()

    if provider == "openai_compatible":
        return OpenAICompatibleProvider(
            api_key=config.ai_api_key,
            base_url=config.ai_base_url,
            model=config.ai_model,
            max_tokens=config.ai_max_tokens,
        )

    if provider == "anthropic":
        return AnthropicProvider(
            api_key=config.anthropic_api_key or config.ai_api_key,
            model=config.anthropic_model or config.ai_model,
            max_tokens=config.anthropic_max_tokens,
        )

    raise ValueError(f"Unsupported AI_PROVIDER: {config.ai_provider}")
