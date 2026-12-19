#!/usr/bin/env python3
"""Run the built-in demo brief end-to-end (CLI one-click)."""
from __future__ import annotations

import argparse
import shutil
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from newmedia.config import get_preset, load_config  # noqa: E402
from newmedia.pipeline.orchestrator import run_pipeline  # noqa: E402
from newmedia.storage.runs import EXAMPLE_RUN_ID, RunStore  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the 一人成军 demo brief end-to-end.")
    parser.add_argument("--output", default=str(PROJECT_ROOT / "examples" / "demo_run"), help="output directory")
    parser.add_argument("--run-id", default=EXAMPLE_RUN_ID, help="run id written into run.json")
    parser.add_argument("--silent", action="store_true", help="force silent TTS fallback (fast, offline)")
    parser.add_argument("--no-recap", action="store_true", help="skip the 16:9 recap video")
    args = parser.parse_args()

    cfg = load_config()
    if args.silent:
        cfg["tts"]["mode"] = "silent"
    store = RunStore(cfg)
    brief = get_preset(cfg=cfg)
    out_dir = Path(args.output)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    started = time.perf_counter()
    run = run_pipeline(
        brief,
        store,
        cfg,
        run_id=args.run_id,
        run_dir=out_dir,
        options={"generate_recap": not args.no_recap},
        log=lambda msg: print(msg, flush=True),
    )
    elapsed = time.perf_counter() - started
    print("\n" + "=" * 62)
    print(f"status: {run.get('status')}  elapsed: {elapsed:.1f}s")
    if run.get("error"):
        print(f"error: {run.get('error')}")
    validation = run.get("validation") or {}
    if validation:
        print(f"QA: {validation.get('total')}/100 ({validation.get('grade')}) | specs: {validation.get('specs', {}).get('passed_count')}/{validation.get('specs', {}).get('total_count')}")
        print(f"mode: {run.get('mode', {}).get('llm_label')} | {run.get('mode', {}).get('tts_label')}")
        for video_key, meta in run.get("videos", {}).items():
            print(f"{video_key}: {meta.get('file')} {meta.get('width')}x{meta.get('height')} {meta.get('duration')}s")
    print(f"output: {out_dir}")
    return 0 if run.get("status") == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())
