from __future__ import annotations

import copy
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from newmedia.config import get_preset, load_config  # noqa: E402
from newmedia.pipeline.orchestrator import run_pipeline  # noqa: E402
from newmedia.storage.runs import RunStore  # noqa: E402


@pytest.fixture()
def demo_config():
    cfg = load_config()
    cfg["tts"]["mode"] = "silent"
    cfg["tts"]["max_concurrency"] = 1
    cfg["llm"]["mode"] = "demo"
    cfg["llm"]["api_key"] = ""
    return cfg


@pytest.fixture()
def demo_brief(demo_config):
    return get_preset(cfg=demo_config)


@pytest.fixture(scope="session")
def rendered_run(tmp_path_factory):
    """One real silent-TTS pipeline run shared by slow contract tests."""
    base_tmp = tmp_path_factory.mktemp("newmedia-e2e")
    cfg = load_config()
    cfg["tts"]["mode"] = "silent"
    cfg["llm"]["mode"] = "demo"
    cfg["llm"]["api_key"] = ""
    store = RunStore(cfg)
    out_dir = base_tmp / "run"
    run = run_pipeline(
        get_preset(cfg=cfg),
        store,
        cfg,
        run_id="pytest-run",
        run_dir=out_dir,
        options={"generate_recap": True},
    )
    return {"run": run, "run_dir": out_dir, "config": cfg}


@pytest.fixture()
def example_run():
    path = ROOT / "examples" / "demo_run" / "run.json"
    if not path.exists():
        pytest.skip("examples/demo_run/run.json is not available")
    return json.loads(path.read_text(encoding="utf-8"))
