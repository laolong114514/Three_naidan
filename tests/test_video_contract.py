from __future__ import annotations

import json

import pytest

from newmedia.video.renderer import probe_video


@pytest.mark.slow
def test_two_videos_contract(rendered_run):
    run = rendered_run["run"]
    run_dir = rendered_run["run_dir"]
    content_meta = run["videos"]["content"]
    recap_meta = run["videos"]["recap"]
    content = probe_video(run_dir / "content_video_9x16.mp4")
    recap = probe_video(run_dir / "demo_video_16x9.mp4")
    assert content["width"] == 1080 and content["height"] == 1920
    assert recap["width"] == 1920 and recap["height"] == 1080
    assert 40 <= content["duration"] <= 54
    assert 165 <= recap["duration"] <= 175
    assert content["has_audio"] is True and recap["has_audio"] is True
    assert content_meta["scenes"] == 6 and len(run["storyboard"]) == 6
    assert recap_meta["scenes"] == 8
    # Both videos are rendered from the product's own scenes.
    for i in range(1, 7):
        assert (run_dir / "scenes" / f"content_s{i}.png").exists()
    for i in range(1, 9):
        assert (run_dir / "scenes" / f"recap_r{i}.png").exists()
    assert len(run["recap_scenes_meta"] if "recap_scenes_meta" in run else json.loads((run_dir / "recap_scenes.json").read_text(encoding="utf-8"))) == 8
    # Silent fallback was used in tests and is honestly reported.
    assert run["tts"]["content_provider"] == "silent"
    assert run["tts"]["recap_provider"] == "silent"
    assert run["mode"]["tts_label"] == "静音回退 + 字幕"
    assert "模拟" in run["brief"]["disclaimer"] or "演示" in run["brief"]["disclaimer"]
    assert run["validation"]["specs"]["passed_count"] == 11
    # Scene manifests use relative media paths only.
    recap_scenes = json.loads((run_dir / "recap_scenes.json").read_text(encoding="utf-8"))
    video_scene = next(s for s in recap_scenes if s["kind"] == "video")
    assert video_scene["frames"] and all(not f.startswith("/") and ":\\" not in f for f in video_scene["frames"])
    raw = (run_dir / "run.json").read_text(encoding="utf-8")
    assert str(run_dir) not in raw
