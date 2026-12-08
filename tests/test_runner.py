import asyncio

from aiharness.models import Case, Completion, Suite
from aiharness.providers.base import Provider, ProviderError
from aiharness.providers.mock import MockProvider
from aiharness.runner import run_case, run_suite, summarize


class Flaky(Provider):
    name, model = "flaky", "f"

    def __init__(self, failures: int, retryable: bool = True):
        self.failures, self.retryable, self.calls = failures, retryable, 0

    async def complete(self, prompt, system=None):
        self.calls += 1
        if self.calls <= self.failures:
            raise ProviderError("boom", retryable=self.retryable)
        return Completion(text="ok")


class Slow(Provider):
    name, model = "slow", "s"

    async def complete(self, prompt, system=None):
        await asyncio.sleep(5)


CASE = Case(id="c", prompt="p", scorer="exact_match", expected="ok")


def test_retries_then_succeeds():
    p = Flaky(failures=2)
    r = asyncio.run(run_case(p, CASE, max_retries=3, base_delay_s=0))
    assert r.passed and r.attempts == 3 and p.calls == 3


def test_gives_up_after_max_retries():
    r = asyncio.run(run_case(Flaky(failures=99), CASE, max_retries=2, base_delay_s=0))
    assert not r.passed and r.error == "boom" and r.attempts == 3


def test_non_retryable_fails_fast():
    p = Flaky(failures=99, retryable=False)
    r = asyncio.run(run_case(p, CASE, max_retries=5, base_delay_s=0))
    assert not r.passed and p.calls == 1


def test_timeout_is_reported():
    r = asyncio.run(run_case(Slow(), CASE, max_retries=0, timeout_s=0.05))
    assert not r.passed and "timeout" in r.error


def test_suite_and_summary():
    suite = Suite(
        name="s",
        cases=[
            Case(id="a", prompt="capital of France?", scorer="contains", expected="Paris"),
            Case(id="b", prompt="unknown", scorer="contains", expected="zzz"),
        ],
    )
    results = asyncio.run(run_suite(suite, MockProvider(latency_s=0), concurrency=2))
    s = summarize(results)
    assert (s.total, s.passed, s.pass_rate) == (2, 1, 0.5)
