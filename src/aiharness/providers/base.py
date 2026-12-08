from abc import ABC, abstractmethod

from aiharness.models import Completion


class ProviderError(Exception):
    """Raised by providers. `retryable` tells the runner whether to back off and retry."""

    def __init__(self, message: str, retryable: bool = False):
        super().__init__(message)
        self.retryable = retryable


class Provider(ABC):
    name: str
    model: str

    @abstractmethod
    async def complete(self, prompt: str, system: str | None = None) -> Completion: ...

    async def aclose(self) -> None:  # optional cleanup hook
        return None
