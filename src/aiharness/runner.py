"""Async evaluation runner: bounded concurrency, per-call timeout, retry w/ jittered backoff."""

import asyncio
import random
import time

from aiharness import metrics
from aiharness.models import Case, CaseResult, RunSummary, Suite
from aiharness.providers.base import Provider, ProviderError
from aiharness.scorers import get_scorer


async def run_case(
    provider: Provider,
    case: Case,
    *,
    max_retries: int = 3,
    timeout_s: float = 30.0,
    base_delay_s: float = 0.2,
) -> CaseResult:
    scorer = get_scorer(case.scorer)
    start = time.perf_counter()
    attempts, completion, error = 0, None, None

    while True:
        attempts += 1
        try:
            completion = await asyncio.wait_for(
                provider.complete(case.prompt, system=case.system), timeout_s
            )
            error = None
            break
        except TimeoutError:
            error, retryable = f"timeout after {timeout_s}s", True
        except ProviderError as exc:
            error, retryable = str(exc), exc.retryable
        if not retryable or attempts > max_retries:
            break
        metrics.RETRIES.labels(provider.name).inc()
        await asyncio.sleep(base_delay_s * 2 ** (attempts - 1) * (0.5 + random.random()))

    latency = time.perf_counter() - start
    metrics.CASE_LATENCY.labels(provider.name).observe(latency)

    if completion is None:
        metrics.CASES.labels(provider.name, "error").inc()
        return CaseResult(
            case_id=case.id,
            passed=False,
            score=0.0,
            latency_ms=latency * 1000,
            attempts=attempts,
            error=error,
        )

    score = scorer(completion.text, case.expected)
    passed = score >= 1.0
    metrics.CASES.labels(provider.name, "pass" if passed else "fail").inc()
    return CaseResult(
        case_id=case.id,
        passed=passed,
        score=score,
        output=completion.text,
        latency_ms=latency * 1000,
        input_tokens=completion.input_tokens,
        output_tokens=completion.output_tokens,
        attempts=attempts,
    )


async def run_suite(
    suite: Suite,
    provider: Provider,
    *,
    concurrency: int = 4,
    max_retries: int = 3,
    timeout_s: float = 30.0,
    base_delay_s: float = 0.2,
) -> list[CaseResult]:
    sem = asyncio.Semaphore(concurrency)

    async def guarded(case: Case) -> CaseResult:
        async with sem:
            return await run_case(
                provider,
                case,
                max_retries=max_retries,
                timeout_s=timeout_s,
                base_delay_s=base_delay_s,
            )

    return list(await asyncio.gather(*(guarded(c) for c in suite.cases)))


def summarize(results: list[CaseResult]) -> RunSummary:
    n = len(results)
    lat = sorted(r.latency_ms for r in results)
    passed = sum(r.passed for r in results)
    return RunSummary(
        total=n,
        passed=passed,
        errors=sum(r.error is not None for r in results),
        pass_rate=round(passed / n, 4) if n else 0.0,
        avg_latency_ms=round(sum(lat) / n, 2) if n else 0.0,
        p95_latency_ms=round(lat[int(0.95 * (n - 1))], 2) if n else 0.0,
        input_tokens=sum(r.input_tokens for r in results),
        output_tokens=sum(r.output_tokens for r in results),
    )
