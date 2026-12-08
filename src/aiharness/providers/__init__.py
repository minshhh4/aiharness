from aiharness.config import Settings
from aiharness.providers.anthropic import AnthropicProvider
from aiharness.providers.base import Provider, ProviderError
from aiharness.providers.mock import MockProvider

__all__ = ["Provider", "ProviderError", "build_provider"]


def build_provider(name: str, settings: Settings, model: str | None = None) -> Provider:
    model = model or settings.default_model
    if name == "mock":
        return MockProvider()
    if name == "anthropic":
        if not settings.anthropic_api_key:
            raise ValueError("ANTHROPIC_API_KEY is not set")
        return AnthropicProvider(settings.anthropic_api_key, model, timeout_s=settings.timeout_s)
    raise ValueError(f"unknown provider: {name!r} (available: mock, anthropic)")
