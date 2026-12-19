"""Text-to-speech with online Edge TTS and a silent/subtitle fallback."""
from __future__ import annotations

import asyncio
import math
import re
import time
import wave
from pathlib import Path
from typing import Any, Callable

from ..models import text_len

SILENT_RATE = 4.45  # visible characters per second used for silent pacing
SILENT_SAMPLE_RATE = 24000


def estimate_audio_seconds(text: str) -> float:
    chars = max(1, text_len(text))
    return round(max(1.8, chars / SILENT_RATE + 0.55), 2)


def write_silent_wav(path: Path, seconds: float) -> float:
    path.parent.mkdir(parents=True, exist_ok=True)
    frames = max(1, int(seconds * SILENT_SAMPLE_RATE))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SILENT_SAMPLE_RATE)
        wf.writeframes(b"\x00\x00" * frames)
    return round(frames / SILENT_SAMPLE_RATE, 2)


def audio_duration(path: Path) -> float:
    suffix = path.suffix.lower()
    if suffix == ".wav":
        with wave.open(str(path), "rb") as wf:
            return round(wf.getnframes() / float(wf.getframerate()), 2)
    try:
        from mutagen.mp3 import MP3

        return round(float(MP3(str(path)).info.length), 2)
    except Exception:
        return 0.0


async def _edge_save(text: str, path: Path, voice: str, rate: str, volume: str, timeout: float = 50.0) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text, voice, rate=rate, volume=volume)
    await asyncio.wait_for(communicate.save(str(path)), timeout=timeout)


def _format_srt_time(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def build_srt(scenes: list[dict[str, Any]], path: Path) -> str:
    lines: list[str] = []
    cursor = 0.0
    for idx, scene in enumerate(scenes, start=1):
        dur = float(scene.get("seconds", 3.0) or 3.0)
        start, end = cursor, cursor + dur
        text = re.sub(r"\s+", " ", str(scene.get("narration", ""))).strip()
        lines.append(f"{idx}\n{_format_srt_time(start)} --> {_format_srt_time(end)}\n{text}\n")
        cursor = end
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
    return str(path)


def synthesize_scenes(
    scenes: list[dict[str, Any]],
    out_dir: Path,
    config: dict[str, Any],
    *,
    rate: str | None = None,
    prefix: str = "scene",
    rel_to: Path | None = None,
    min_seconds: float = 2.5,
    log: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Synthesize one audio clip per scene and fill ``seconds``/``audio_path``.

    Each scene must contain ``scene_id`` and ``narration``. On any Edge TTS
    failure, that scene falls back to a silent WAV paced by character count.
    """
    tts_cfg = config.get("tts", {})
    mode = str(tts_cfg.get("mode", "auto")).lower()
    voice = str(tts_cfg.get("voice", "zh-CN-XiaoxiaoNeural"))
    rate = rate or str(tts_cfg.get("rate", "+8%"))
    volume = str(tts_cfg.get("volume", "+0%"))
    padding = float(tts_cfg.get("scene_padding_seconds", 0.45))
    concurrency = max(1, int(tts_cfg.get("max_concurrency", 3)))
    out_dir.mkdir(parents=True, exist_ok=True)

    results: dict[str, dict[str, Any]] = {}
    edge_enabled = mode != "silent"
    edge_error: str | None = None

    if edge_enabled:
        try:
            import edge_tts  # noqa: F401

            async def _run_all() -> None:
                sem = asyncio.Semaphore(concurrency)

                async def _one(scene: dict[str, Any]) -> None:
                    sid = str(scene["scene_id"])
                    mp3_path = out_dir / f"{prefix}_{sid}.mp3"
                    async with sem:
                        try:
                            await _edge_save(str(scene["narration"]), mp3_path, voice, rate, volume)
                            dur = audio_duration(mp3_path)
                            if dur > 0.5 and mp3_path.exists() and mp3_path.stat().st_size > 800:
                                results[sid] = {"audio_path": mp3_path, "duration": dur, "provider": "edge"}
                                return
                        except Exception as exc:  # noqa: BLE001 - fall back per scene
                            if log:
                                log(f"镜头 {sid} 在线配音失败，改用静音轨：{type(exc).__name__}")
                        try:
                            if mp3_path.exists():
                                mp3_path.unlink()
                        except OSError:
                            pass

                await asyncio.gather(*[_one(s) for s in scenes])

            asyncio.run(_run_all())
        except Exception as exc:  # noqa: BLE001 - whole-provider fallback
            edge_error = f"{type(exc).__name__}: {exc}"
            if log:
                log("在线配音不可用，整片改用静音轨 + 字幕")

    items: list[dict[str, Any]] = []
    for scene in scenes:
        sid = str(scene["scene_id"])
        text = str(scene.get("narration", ""))
        item = results.get(sid)
        if item:
            audio_path: Path = item["audio_path"]
            dur = float(item["duration"])
            provider = "edge"
        else:
            audio_path = out_dir / f"{prefix}_{sid}.wav"
            dur = estimate_audio_seconds(text)
            write_silent_wav(audio_path, dur)
            provider = "silent"
        seconds = round(max(min_seconds, dur + padding), 2)
        scene["seconds"] = seconds
        scene["audio_path"] = str(audio_path.relative_to(rel_to)) if rel_to else str(audio_path)
        scene["tts_provider"] = provider
        items.append(
            {
                "scene_id": sid,
                "audio_path": scene["audio_path"],
                "duration": round(dur, 2),
                "seconds": seconds,
                "provider": provider,
            }
        )

    providers = {i["provider"] for i in items}
    if providers == {"edge"}:
        summary = "edge"
    elif providers == {"silent"}:
        summary = "silent"
    else:
        summary = "mixed"

    return {
        "provider": summary,
        "requested_mode": mode,
        "edge_error": edge_error,
        "items": items,
        "total_seconds": round(sum(float(s["seconds"]) for s in scenes), 2),
    }
