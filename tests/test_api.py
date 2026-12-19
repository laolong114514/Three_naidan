from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from newmedia.storage.runs import RunStore
from newmedia.web import create_app


@pytest.fixture()
def client(tmp_path, demo_config):
    cfg = demo_config
    cfg["paths"]["data_dir"] = str(tmp_path / "runs")
    store = RunStore(cfg)
    app = create_app(cfg, store=store)
    app.config.update(TESTING=True)
    return app.test_client()


def test_health_presets_and_example(client):
    health = client.get("/api/health").get_json()
    assert health["status"] == "ok"
    assert health["example_available"] is True
    presets = client.get("/api/presets").get_json()
    assert presets["presets"] and presets["demo_preset_id"] == "tianyi-partner-services"
    runs = client.get("/api/runs").get_json()
    assert any(r["is_example"] for r in runs["runs"])
    run = client.get("/api/runs/demo-example").get_json()
    assert run["status"] == "done"
    assert run["validation"]["total"] >= 90


def test_files_and_security(client):
    ok = client.get("/files/demo-example/content_poster.png")
    assert ok.status_code == 200
    assert ok.mimetype == "image/png"
    assert client.get("/files/demo-example/../run.json").status_code in (400, 404)
    assert client.get("/files/demo-example/..%2F..%2Fconfig%2Fconfig.yaml").status_code in (400, 404)
    assert client.get("/files/demo-example/runner.exe").status_code in (400, 404)
    assert client.delete("/api/runs/demo-example").status_code == 400


def test_invalid_brief_returns_400(client):
    res = client.post("/api/runs", json={"brief": {"brand": "", "audience": "", "goal": "", "selling_points": [], "cta": ""}})
    assert res.status_code == 400
    assert "error" in res.get_json()


@pytest.mark.slow
def test_create_run_and_poll(client, demo_config):
    # Content-only run keeps the API test fast; the full two-video contract is covered by test_pipeline.
    res = client.post("/api/runs", json={"preset_id": "tianyi-partner-services", "options": {"generate_recap": False}})
    assert res.status_code == 202
    run_id = res.get_json()["run_id"]
    deadline = time.time() + 100
    run = None
    while time.time() < deadline:
        poll = client.get(f"/api/runs/{run_id}")
        assert poll.status_code == 200
        run = poll.get_json()
        if run.get("status") in {"done", "failed"}:
            break
        time.sleep(0.8)
    assert run is not None and run["status"] == "done", run.get("error") if run else "no run"
    assert (Path(demo_config["paths"]["data_dir"]) / run_id / "content_video_9x16.mp4").exists()
    assert run["videos"]["content"]["scenes"] == 6
    # Cleanup endpoint works for local runs
    deleted = client.delete(f"/api/runs/{run_id}")
    assert deleted.status_code == 200
    assert client.get(f"/api/runs/{run_id}").status_code == 404
