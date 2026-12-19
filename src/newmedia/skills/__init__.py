"""Reusable Skill modules for the NewMedia workbench."""
from .base import BaseSkill, SkillError
from .video_skill import VideoGenerationSkill

__all__ = ["BaseSkill", "SkillError", "VideoGenerationSkill"]
