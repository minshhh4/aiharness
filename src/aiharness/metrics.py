from prometheus_client import Counter, Gauge, Histogram

CASES = Counter("harness_cases_total", "Evaluated cases", ["provider", "outcome"])
CASE_LATENCY = Histogram(
    "harness_case_latency_seconds",
    "End-to-end case latency incl. retries",
    ["provider"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 30),
)
RETRIES = Counter("harness_retries_total", "Provider call retries", ["provider"])
RUNS = Counter("harness_runs_total", "Finished runs", ["status"])
RUNS_IN_PROGRESS = Gauge("harness_runs_in_progress", "Runs currently executing")
