"""Base classes for video understanding providers — v0.4.0.

Unified interface for all vision/report providers.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import time


@dataclass
class ProviderResult:
    ok: bool
    provider: str
    model: str
    input_mode: str
    raw_response: str | None = None
    parsed_json: dict | None = None
    error: str | None = None
    usage: dict | None = None
    latency_ms: int | None = None

    @classmethod
    def success(cls, *, provider: str, model: str, input_mode: str,
                raw_response: str, parsed_json: dict | None = None,
                usage: dict | None = None, latency_ms: int = 0) -> ProviderResult:
        return cls(
            ok=True, provider=provider, model=model, input_mode=input_mode,
            raw_response=raw_response, parsed_json=parsed_json,
            usage=usage, latency_ms=latency_ms,
        )

    @classmethod
    def failure(cls, *, provider: str, model: str, input_mode: str,
                error: str) -> ProviderResult:
        return cls(
            ok=False, provider=provider, model=model, input_mode=input_mode,
            error=error,
        )


class VisionUnderstandingProvider(ABC):
    """Unified interface for visual understanding providers (MiMo, etc.)."""

    @abstractmethod
    async def analyze_video_url(
        self, video_url: str, prompt: str, options: dict | None = None
    ) -> ProviderResult: ...

    @abstractmethod
    async def analyze_keyframes(
        self, frames: list[str], prompt: str, cover_url: str | None = None,
        options: dict | None = None,
    ) -> ProviderResult: ...

    @abstractmethod
    async def analyze_video_file(
        self, file_path: str, prompt: str, options: dict | None = None
    ) -> ProviderResult: ...
