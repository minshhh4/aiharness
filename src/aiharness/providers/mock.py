"""Deterministic offline provider: lets the whole stack run in CI/demo with no API key."""

import asyncio
import random

from aiharness.models import Completion
from aiharness.providers.base import Provider, ProviderError

_KNOWLEDGE = {
    "capital of france": "The capital of France is Paris.",
    "2 + 2": "4",
    "17 * 3": "17 * 3 = 51",
    "largest planet": "Jupiter is the largest planet in the Solar System.",
    "chemical symbol for gold": "Au",
    "not found": "404",
    "json object": '{"name": "Ada", "age": 36}',
    "kubernetes": "Kubernetes is a container orchestration platform.",
}


class MockProvider(Provider):
    name = "mock"

    def __init__(
        self, model: str = "mock-1", fail_rate: float = 0.0, latency_s: float = 0.02, seed: int = 7
    ):
        self.model = model
        self.fail_rate = fail_rate
        self.latency_s = latency_s
        self._rng = random.Random(seed)

    async def complete(self, prompt: str, system: str | None = None) -> Completion:
        await asyncio.sleep(self.latency_s * (0.5 + self._rng.random()))
        if self._rng.random() < self.fail_rate:
            raise ProviderError("simulated transient failure", retryable=True)
        low = prompt.lower()
        text = next((v for k, v in _KNOWLEDGE.items() if k in low), "I don't know.")
        return Completion(
            text=text, input_tokens=len(prompt.split()), output_tokens=len(text.split())
        )
