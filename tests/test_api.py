import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from aiharness.api import create_app
from aiharness.config import Settings

SUITES = str(Path(__file__).parent.parent / "suites")


def make_client(tmp_path, **kw):
    s = Settings(db_path=str(tmp_path / "t.db"), suites_dir=SUITES, **kw)
    return TestClient(create_app(s))


def test_health_ready_metrics(tmp_path):
    with make_client(tmp_path) as c:
        assert c.get("/healthz").json()["status"] == "ok"
        assert c.get("/readyz").status_code == 200
        assert "harness_runs_in_progress" in c.get("/metrics").text


def test_run_lifecycle(tmp_path):
    with make_client(tmp_path) as c:
        assert "basic" in c.get("/v1/suites").json()["suites"]
        r = c.post("/v1/runs", json={"suite": "basic", "provider": "mock"})
        assert r.status_code == 202
        rid = r.json()["id"]
        for _ in range(100):
            run = c.get(f"/v1/runs/{rid}").json()
            if run["status"] in ("completed", "failed"):
                break
            time.sleep(0.05)
        assert run["status"] == "completed"
        assert run["summary"]["total"] == 8
        assert run["summary"]["pass_rate"] >= 0.8


@pytest.mark.parametrize(
    "body,code",
    [
        ({"suite": "../../etc/passwd"}, 400),
        ({"suite": "missing"}, 404),
        ({"suite": "basic", "provider": "nope"}, 400),
        ({"suite": "basic", "provider": "anthropic"}, 400),  # no API key configured
    ],
)
def test_bad_requests(tmp_path, body, code):
    with make_client(tmp_path) as c:
        assert c.post("/v1/runs", json=body).status_code == code


def test_bearer_auth(tmp_path):
    with make_client(tmp_path, api_token="s3cret") as c:
        assert c.get("/v1/suites").status_code == 401
        ok = c.get("/v1/suites", headers={"Authorization": "Bearer s3cret"})
        assert ok.status_code == 200
        assert c.get("/healthz").status_code == 200  # probes stay open
