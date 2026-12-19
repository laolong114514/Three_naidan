from __future__ import annotations

import copy

from newmedia.models import normalize_brief
from newmedia.providers import demo_engine
from newmedia.validation.rubric import evaluate_quality


def _run(brief):
    data = demo_engine.generate_all(brief)
    return {"brief": brief, **data, "videos": {"content": {"duration": 45.0, "file": "x.mp4", "width": 1080, "height": 1920, "has_audio": True, "scenes": 6}}}


def test_rubric_weights_sum_to_100(demo_config):
    assert sum(int(v) for v in demo_config["validation"]["weights"].values()) == 100


def test_compliance_forbidden_word_vetoes(demo_brief, demo_config):
    run = _run(demo_brief)
    run["script"]["sections"][1]["text"] += "保证有效，行业第一。"
    run["script"]["full_text"] += "保证有效，行业第一。"
    result = evaluate_quality(run, demo_config)
    comp = next(d for d in result["dimensions"] if d["key"] == "compliance")
    assert comp["score"] == 0
    assert result["vetoed"] is True
    assert result["target_met"] is False
    assert result["compliance_flags"]


def test_missing_section_reduces_structure_score(demo_brief, demo_config):
    run = _run(demo_brief)
    run["script"]["sections"] = [s for s in run["script"]["sections"] if s["key"] != "cta"]
    run["script"]["full_text"] = "".join(s["text"] for s in run["script"]["sections"])
    result = evaluate_quality(run, demo_config)
    structure = next(d for d in result["dimensions"] if d["key"] == "structure")
    assert structure["score"] < 15
    assert result["total"] < 95


def test_quality_is_reproducible(demo_brief, demo_config):
    a = evaluate_quality(_run(demo_brief), demo_config)
    b = evaluate_quality(_run(copy.deepcopy(demo_brief)), demo_config)
    assert a["total"] == b["total"] == 95
