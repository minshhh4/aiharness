import asyncio
import hmac
import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel

from aiharness import __version__, metrics
from aiharness.config import Settings
from aiharness.loader import list_suites, load_suite
from aiharness.logging_setup import setup_logging
from aiharness.models import Run, utcnow
from aiharness.providers import build_provider
from aiharness.runner import run_suite, summarize
from aiharness.scorers import available as available_scorers
from aiharness.store import RunStore

log = logging.getLogger("aiharness.api")


class RunRequest(BaseModel):
    suite: str
    provider: str | None = None
    model: str | None = None


def require_token(request: Request, authorization: str | None = Header(default=None)) -> None:
    token = request.app.state.settings.api_token
    if token and not (authorization and hmac.compare_digest(authorization, f"Bearer {token}")):
        raise HTTPException(status_code=401, detail="invalid or missing bearer token")


async def _execute(app: FastAPI, run: Run, suite, provider) -> None:
    s: Settings = app.state.settings
    store: RunStore = app.state.store
    metrics.RUNS_IN_PROGRESS.inc()
    run.status = "running"
    store.save(run)
    try:
        run.results = await run_suite(
            suite,
            provider,
            concurrency=s.concurrency,
            max_retries=s.max_retries,
            timeout_s=s.timeout_s,
        )
        run.summary = summarize(run.results)
        run.status = "completed"
    except Exception as exc:  # noqa: BLE001 - record any failure on the run
        log.exception("run failed", extra={"ctx": {"run_id": run.id}})
        run.status, run.error = "failed", str(exc)
    finally:
        await provider.aclose()
        run.finished_at = utcnow()
        store.save(run)
        metrics.RUNS_IN_PROGRESS.dec()
        metrics.RUNS.labels(run.status).inc()
        log.info("run finished", extra={"ctx": {"run_id": run.id, "status": run.status}})


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    setup_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = settings
        app.state.store = RunStore(settings.db_path)
        app.state.tasks = set()
        yield
        # Graceful shutdown: give in-flight runs a few seconds to finish.
        if app.state.tasks:
            await asyncio.wait(app.state.tasks, timeout=10)
        app.state.store.close()

    app = FastAPI(title="aiharness", version=__version__, lifespan=lifespan)

    @app.middleware("http")
    async def access_log(request: Request, call_next):
        rid = request.headers.get("x-request-id", uuid.uuid4().hex[:12])
        start = time.perf_counter()
        response = await call_next(request)
        response.headers["x-request-id"] = rid
        if request.url.path not in ("/healthz", "/readyz", "/metrics"):
            log.info(
                "request",
                extra={
                    "ctx": {
                        "request_id": rid,
                        "method": request.method,
                        "path": request.url.path,
                        "status": response.status_code,
                        "ms": round((time.perf_counter() - start) * 1000, 1),
                    }
                },
            )
        return response

    @app.get("/healthz")
    def healthz():
        return {"status": "ok", "version": __version__}

    @app.get("/readyz")
    def readyz(request: Request):
        try:
            request.app.state.store.ping()
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=503, detail=f"store unavailable: {exc}") from exc
        return {"status": "ready"}

    @app.get("/metrics")
    def prom_metrics():
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    v1 = APIRouter(prefix="/v1", dependencies=[Depends(require_token)])

    @v1.get("/suites")
    def suites(request: Request):
        return {
            "suites": list_suites(request.app.state.settings.suites_dir),
            "scorers": available_scorers(),
        }

    @v1.post("/runs", status_code=202)
    async def create_run(body: RunRequest, request: Request):
        s: Settings = request.app.state.settings
        try:
            suite = load_suite(s.suites_dir, body.suite)
        except FileNotFoundError:
            raise HTTPException(404, f"suite {body.suite!r} not found") from None
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None
        try:
            provider = build_provider(body.provider or s.default_provider, s, body.model)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None

        run = Run(
            id=uuid.uuid4().hex, suite=suite.name, provider=provider.name, model=provider.model
        )
        request.app.state.store.save(run)
        task = asyncio.create_task(_execute(request.app, run, suite, provider))
        request.app.state.tasks.add(task)
        task.add_done_callback(request.app.state.tasks.discard)
        return run

    @v1.get("/runs")
    def list_runs(request: Request, limit: int = 50):
        return request.app.state.store.list(min(max(limit, 1), 200))

    @v1.get("/runs/{run_id}")
    def get_run(run_id: str, request: Request):
        run = request.app.state.store.get(run_id)
        if run is None:
            raise HTTPException(404, "run not found")
        return run

    app.include_router(v1)
    return app
