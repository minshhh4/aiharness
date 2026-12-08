import argparse
import asyncio
import json
import sys

from aiharness.config import Settings
from aiharness.loader import load_suite_file
from aiharness.providers import build_provider
from aiharness.runner import run_suite, summarize


async def _run(args: argparse.Namespace) -> int:
    settings = Settings()
    suite = load_suite_file(args.suite_file)
    provider = build_provider(args.provider or settings.default_provider, settings, args.model)
    try:
        results = await run_suite(
            suite,
            provider,
            concurrency=args.concurrency or settings.concurrency,
            max_retries=settings.max_retries,
            timeout_s=settings.timeout_s,
        )
    finally:
        await provider.aclose()
    summary = summarize(results)

    print(f"\nSuite: {suite.name}  provider={provider.name}  model={provider.model}\n")
    print(f"{'CASE':<22}{'RESULT':<8}{'MS':>8}  NOTE")
    for r in results:
        note = r.error or (f"retries={r.attempts - 1}" if r.attempts > 1 else "")
        print(f"{r.case_id:<22}{'PASS' if r.passed else 'FAIL':<8}{r.latency_ms:>8.0f}  {note}")
    print(
        f"\n{summary.passed}/{summary.total} passed ({summary.pass_rate:.0%}) "
        f"avg={summary.avg_latency_ms:.0f}ms p95={summary.p95_latency_ms:.0f}ms "
        f"tokens in/out={summary.input_tokens}/{summary.output_tokens}"
    )

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(
                {
                    "suite": suite.name,
                    "summary": summary.model_dump(),
                    "results": [r.model_dump() for r in results],
                },
                fh,
                indent=2,
            )

    if summary.pass_rate < args.min_pass_rate:
        print(f"FAILED quality gate: pass rate {summary.pass_rate:.0%} < {args.min_pass_rate:.0%}")
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="aiharness", description="LLM evaluation harness")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="run a suite file and print a report")
    r.add_argument("suite_file")
    r.add_argument("--provider")
    r.add_argument("--model")
    r.add_argument("--concurrency", type=int)
    r.add_argument(
        "--min-pass-rate",
        type=float,
        default=0.0,
        help="exit 1 below this pass rate (use as a CI quality gate)",
    )
    r.add_argument("--json-out")

    s = sub.add_parser("serve", help="start the REST API")
    s.add_argument("--host", default="0.0.0.0")  # noqa: S104
    s.add_argument("--port", type=int, default=8000)

    args = p.parse_args(argv)
    if args.cmd == "serve":
        import uvicorn

        uvicorn.run("aiharness.api:create_app", factory=True, host=args.host, port=args.port)
        return 0
    return asyncio.run(_run(args))


if __name__ == "__main__":
    sys.exit(main())
