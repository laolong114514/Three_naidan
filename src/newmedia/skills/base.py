"""Base contract for reusable Skill modules.

A Skill is a self-contained capability with an explicit input/output schema,
configuration requirements and boundaries.  Skills are called from the
pipeline or API, never directly from the browser, so secrets stay server-side.
"""
from __future__ import annotations

from typing import Any


class SkillError(RuntimeError):
    """Raised inside a skill when its own input/output contract is violated."""


class BaseSkill:
    name: str = ""
    title: str = ""
    version: str = "1.0.0"
    description: str = ""

    def manifest(self, config: dict[str, Any] | None = None) -> dict[str, Any]:
        """Describe the skill for API discovery / UI display (no secrets)."""
        return {
            "name": self.name,
            "title": self.title,
            "version": self.version,
            "description": self.description,
            "input_schema": getattr(self, "input_schema", {}),
            "output_schema": getattr(self, "output_schema", {}),
            "config_requirements": getattr(self, "config_requirements", []),
            "call_boundary": getattr(self, "call_boundary", {}),
            "error_handling": getattr(self, "error_handling", []),
            "result_display": getattr(self, "result_display", {}),
        }

    def run(self, payload: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:  # pragma: no cover - interface
        raise NotImplementedError
