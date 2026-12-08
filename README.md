# aiharness

[![ci](https://github.com/YOUR_GH_USER/aiharness/actions/workflows/ci.yml/badge.svg)](https://github.com/YOUR_GH_USER/aiharness/actions)

A **cloud-native LLM evaluation harness**. Define test suites in YAML, run them against any model
provider with bounded concurrency, retries and timeouts, score the outputs, and track results
through a REST API with Prometheus metrics. Runs as a CLI (great as a CI quality gate) or as a
containerised service on Kubernetes.

## Architecture

```mermaid
flowchart LR
    CLI[aiharness CLI] --> R
    Client[HTTP client] -->|POST /v1/runs| API[FastAPI service]
    API -->|async task| R[Runner<br/>semaphore · timeout · retry+jitter]
    R --> P{Provider}
    P --> M[Mock<br/>offline/deterministic]
    P --> A[Anthropic Messages API]
    R --> S[Scorers<br/>exact · contains · regex<br/>numeric · json_valid]
    API --> DB[(Run store<br/>SQLite)]
    API -->|/metrics| Prom[Prometheus]
```

## Features

- **Async runner**: bounded concurrency, per-call timeouts, exponential backoff with jitter on
  retryable errors only (429/5xx/transport), fail-fast on 4xx.
- **Pluggable providers and scorers**: add a provider by subclassing `Provider`, a scorer with
  `@scorer("name")`.
- **REST API**: async runs (202 + polling), bearer-token auth, strict suite-name validation
  (no path traversal), request IDs, structured JSON logs.
- **Observability**: Prometheus counters/histograms (`harness_cases_total`,
  `harness_case_latency_seconds`, `harness_retries_total`, `harness_runs_in_progress`).
- **Kubernetes-ready**: liveness/readiness probes, graceful shutdown, non-root, read-only root FS,
  dropped capabilities, PodDisruptionBudget, kustomize, opt-in HPA.
- **CI/CD**: GitHub Actions (lint, tests on 3.11/3.12, eval quality gate, multi-stage Docker build
  pushed to GHCR).
- **Runs offline**: the mock provider makes the whole stack testable with no API key.

## Quickstart

```bash
pip install -e ".[dev]"
make test                       # unit + API tests
aiharness run suites/basic.yaml # run the demo suite with the mock provider
aiharness serve                 # API on :8000, docs at /docs
```

Use a real model:

```bash
export ANTHROPIC_API_KEY=sk-ant-...
aiharness run suites/basic.yaml --provider anthropic --model claude-sonnet-4-5
```

As a quality gate, `--min-pass-rate 0.8` exits non-zero if the pass rate falls below 80%.

## API

```bash
curl -X POST localhost:8000/v1/runs -H 'content-type: application/json' \
     -d '{"suite":"basic","provider":"mock"}'     # -> 202 {"id": "...", "status": "queued"}
curl localhost:8000/v1/runs/<id>                  # status, summary, per-case results
curl localhost:8000/v1/suites                     # available suites + scorers
curl localhost:8000/metrics                       # Prometheus
```

If `HARNESS_API_TOKEN` is set, send `Authorization: Bearer <token>` on `/v1/*`
(`/healthz`, `/readyz`, `/metrics` stay open for probes and scrapers).

## Writing a suite

```yaml
name: my-suite
cases:
  - id: capital
    prompt: What is the capital of France?
    scorer: contains        # exact_match | contains | regex | numeric | json_valid
    expected: Paris
```

## Deploy

**Docker Compose** (service + Prometheus):

```bash
docker compose up --build        # API :8000, Prometheus :9090
```

**Kubernetes**:

```bash
# 1. set your image in k8s/deployment.yaml (ghcr.io/<you>/aiharness)
kubectl apply -f k8s/namespace.yaml
kubectl -n aiharness create secret generic aiharness-secrets \
  --from-literal=ANTHROPIC_API_KEY=sk-ant-... \
  --from-literal=HARNESS_API_TOKEN=$(openssl rand -hex 24)
kubectl apply -k k8s/
kubectl -n aiharness port-forward svc/aiharness 8000:80
```

## Design decisions and trade-offs

| Decision | Why |
|---|---|
| Config via env vars only | 12-factor; works identically in Compose, K8s ConfigMap/Secret, CI |
| Retry only retryable errors | Retrying a 400 wastes budget and hides bugs |
| Jittered backoff | Avoids thundering-herd retries against a rate-limited API |
| Store behind a small interface | SQLite keeps the demo zero-dependency; swap for Postgres to scale out |
| `replicas: 1`, HPA opt-in | SQLite is per-pod, so multiple replicas would each see different runs. Add a shared store first |
| Runs as in-process asyncio tasks | Simple and fast for this scale. A queue (SQS/Redis + workers) is the next step for durability |

## Roadmap

- [ ] Postgres store plus a worker queue, so the API and runners scale independently
- [ ] LLM-as-judge scorer
- [ ] OpenTelemetry tracing
- [ ] Run-to-run regression comparison (`aiharness compare run_a run_b`)
- [ ] Helm chart and Terraform module

## Project layout

```
src/aiharness/   api.py · runner.py · scorers.py · providers/ · store.py · metrics.py · cli.py
suites/          YAML eval suites
tests/           scorers, runner (retry/timeout), API (lifecycle/auth/validation)
k8s/             kustomize manifests
.github/         CI + image publishing
```

## License

MIT
